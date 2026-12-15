"""Compile the native Lab V11 control and joint image without writing in AGS."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build
import bridge
import lab

ABI = "holo_v11_abi.h"
CORE = "v11_core_registry.c"
LEGACY = "v11_legacy_ops.c"
TURBO = "plugin_wall1_turbo_512x.c"
V10 = "../" + bridge.FROZEN["SOURCE"].name
DRAFT = "f2c65bece18c94cc29ad3e5317c8eba17dbbc0cbd38f523ced0a60bb3d45d9bf"
RELEASE = "4f7c39166ed3c6dfd9eb29d93fe060fab34e913c0b5cc21e02aedd526f634446"
PINS = {
    ABI: "3ed5fc6c881b0f88311602ea5ddeb93e37bae5eca09e43dc98a69e28dfcd5d63",
    CORE: DRAFT,
    LEGACY: "5c3e75bb1dc152ddc614860344c0a2793167990233acf840db4f5f2a44e0e5e9",
    TURBO: "77c23e48e4db56078712a9ba3ae11d196b02ce19f684c0653c72ad64a6a7d978",
    V10: bridge.FROZEN["SHA"],
}
WIRE = """
_Static_assert(sizeof(v11_pkt_hdr_t) == 64 &&
    offsetof(v11_pkt_hdr_t, flags) == 16 &&
    offsetof(v11_pkt_hdr_t, payload_bytes) == 20 &&
    offsetof(v11_pkt_hdr_t, holo_json_sha) == 24 &&
    offsetof(v11_pkt_hdr_t, tape_seed) == 56, "HOLO140 ABI");
extern int neo_install(void);
extern int neo_route_ok(uint32_t, const uint8_t *, uint32_t);
extern void neo_refuse(void) __attribute__((noreturn));
extern void neo_main(uint32_t, const v11_mb_info_t *);
"""
HOOK = """
    if (hdr.opcode == 0x4e454f0bU) {
        neo_main(mb_magic, mbi);
        return;
    }
    if (hdr.payload_bytes != pkt_len - 64U || !neo_install() ||
        !neo_route_ok(hdr.opcode, pkt + 64U, hdr.payload_bytes)) neo_refuse();
"""


def once(src, old, new):
    lab.need(src.count(old) == 1, "review changed V11 anchor: " + old)
    return src.replace(old, new)


def joint(core):
    src = core.decode()
    if lab.digest(core).hex() == DRAFT:
        # This draft put payload length over the flags field. Only this
        # exact source hash is eligible for the temporary compatibility fix.
        src = once(src, """    uint32_t payload_bytes;
    uint32_t tape_seed;
    uint8_t  holo_json_sha[32];
    uint32_t reserved[2];""", """    uint32_t flags;
    uint32_t payload_bytes;
    uint8_t  holo_json_sha[32];
    uint32_t tape_seed;
    uint32_t reserved;""")
    decl = "} v11_pkt_hdr_t;"
    seed = "    uint32_t s = hdr.tape_seed;"
    src = once(src, decl, decl + WIRE)
    src = once(src, seed, HOOK + seed)
    restored = "if (v11_sha_eq(sha_work_before, sha_work_mid)) stages_restored++;"
    src = once(src, restored, restored + " else neo_refuse();")
    return src.encode()


CURRENT = {**PINS, CORE: RELEASE,
           ABI: "d18dae343473b4816781df406a90afe7de01467b7fcd363517141a649df4ebeb"}


AGS_RELEASE = "2a3e5a4c6ddf2f590a9695688ea968c027e9bd6f"


def link(directory, out, pins, *, frozen=False, inputs=False):
    released = pins[CORE] == RELEASE
    lab.need(set(pins) == set(PINS) and pins[V10] == PINS[V10], "expected V11 sources and frozen V10")
    lab.need(not inputs or (pins == CURRENT and frozen), "input path requires pinned V11")
    def source(name):
        if frozen:
            return subprocess.check_output(["git","show",AGS_RELEASE+":./"+name],cwd=directory)
        return (directory/name).read_bytes()
    raw = {name: source(name) for name in PINS}
    for name, data in raw.items():
        lab.need(lab.digest(data).hex() == pins[name], "review Lab source " + name)
    out = build.disk_directory(out)
    env = dict(os.environ, TMPDIR=str(out), TMP=str(out), TEMP=str(out))

    def compile_unit(name, data, lang="c", flags=()):
        dest = out/(name+".o")
        # Feed the already verified bytes to GCC. Upstream may be edited
        # concurrently and must not change the inputs after verification.
        data = data.replace(f'#include "{V10}"'.encode(), raw[V10])
        data = data.replace(f'#include "{ABI}"'.encode(), raw[ABI])
        subprocess.run(build.CC + [*flags, "-iquote", HERE, "-x", lang, "-c", "-", "-o", dest],
                       input=data, check=True, env=env)
        return dest

    entry = (build.BASE/"entry.S").read_bytes().replace(b"call neo_main", b"call kmain")
    entry = entry.replace(b".skip 32768", b".skip 262144")
    fixed = [compile_unit("entry", entry, "assembler-with-cpp"),
             compile_unit("legacy", raw[LEGACY]), compile_unit("turbo", raw[TURBO])]
    control = compile_unit("control", raw[CORE])
    plugin = compile_unit("projection", (HERE/"projection.c").read_bytes())
    if released:
        # Link against the exact same upstream object as the stock control.
        boot = compile_unit("boot", entry.replace(b"call kmain", b"call neo_boot"),
                            "assembler-with-cpp")
        decode = HERE.parent/"decode"
        model = ",".join(map(str, bytes.fromhex(lab.GGUF)))
        extra = []
        if inputs:
            from input.categories import tables
            extra = ["-DNEO_FIRST_LAYER", "-include", tables(out)]
        hook = compile_unit("hooks", (decode/"guest.c").read_bytes(),
                            flags=["-iquote", decode, "-DNEO_MODEL_BYTES="+model,
                                   "-Dmemcpy=hook_copy", "-Dmemset=hook_fill", *extra])
        combined = control
    else:
        combined = compile_unit("registry", joint(raw[CORE]))
    dirty = compile_unit("dirty", (HERE.parent/"tests/dirty.c").read_bytes())
    engine = out/"engine"
    neo = build.build(engine, build.DEFAULT)
    linked = [engine/name for name in neo["objects"] if name != "entry.o"]
    tile_index = build.DEFAULT.index(HERE.parent/"modules/tiles.c")
    pruned = [obj for obj in linked if obj.name != f"module{tile_index}.o"]
    variants = {
        "control": [control],
        "joint": [combined, plugin, *linked],
        "rows": [combined, plugin, *pruned],
        "fault": [combined, plugin, *linked, dirty, "-Wl,--wrap=neo_install"],
    }
    images = {}
    for name, components in variants.items():
        elf = out/(name+".elf")
        common = [boot, hook, *fixed[1:]] if released and name != "control" else fixed
        subprocess.run(["gcc", "-m32", "-no-pie", "-nostdlib", "-Wl,--build-id=none,--gc-sections",
                        "-T", build.BASE/"guest.ld", *common, *components, "-o", elf], check=True, env=env)
        end = max(int(cols[1])+int(cols[2]) for line in
                  subprocess.check_output(["size", "-A", elf], text=True).splitlines()
                  if (cols := line.split()) and cols[0] == ".bss")
        lab.need(end <= 0x04000000, "Lab image overlaps tape")
        images[name] = lab.sha(elf)
    record = {"sources": pins, "header_fix": pins[CORE] == DRAFT,
              "objects": {p.name: lab.sha(p) for p in [*fixed, control, combined, plugin, dirty, *linked]},
              "images": images}
    if released:
        record["objects"].update({p.name: lab.sha(p) for p in (boot, hook)})
    (out/"link.json").write_text(json.dumps(record, indent=2)+"\n")
    return record


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("registry", type=Path, help="AGS v11_modular_core directory")
    cli.add_argument("out", type=Path, help="managed disk scratch")
    cli.add_argument("--reviewed-sources", type=Path, help="reviewed filename to SHA-256 JSON map")
    cli.add_argument("--frozen", action="store_true", help="read release blobs directly from AGS Git")
    cli.add_argument("--input", action="store_true", help="include tokenizer and first projection")
    a = cli.parse_args()
    pins = json.loads(a.reviewed_sources.read_text()) if a.reviewed_sources else CURRENT
    print(json.dumps(link(a.registry, a.out, pins, frozen=a.frozen, inputs=a.input)["images"]))
