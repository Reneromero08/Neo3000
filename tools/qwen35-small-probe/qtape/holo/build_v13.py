"""Build a pinned stock AGS registry, strictly separate from NEO's V12 plugin."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v11"))
import build

REV = "8ee223d56aae04ed17cf8090ffe8e970945a7e2b"
V14 = "995221a4c25636573ae2f4958de1d84bd6b95d94"
ABI = "holo_v11_abi.h"
LEGACY = "../holo_qemu_unified_4pillar_vm_v10.c"
UNITS = ["v11_legacy_ops", "plugin_wall1_turbo_512x", "v11_core_registry",
         "plugin_hdc_tape_memory", "plugin_catalytic_ir_router", "plugin_kuramoto_substrate_lab",
         "plugin_ai_steer_bridge", "plugin_wall1_4reg_expander", "plugin_wall4_p140_strike"]


def compile_stock(registry, target, v14=False):
    rev = V14 if v14 else REV
    units = UNITS + (["plugin_resonator_cleanup", "plugin_torus_fft_cavity_sieve",
                      "plugin_hdc_16k_sequence", "plugin_codebook_head2head"] if v14 else [])
    out = build.disk_directory(target)
    env = dict(os.environ, TMPDIR=str(out), TEMP=str(out), TMP=str(out))
    hashes = {}
    objects = []

    def source(name):
        raw = subprocess.check_output(["git", "show", rev+":./"+name], cwd=registry)
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return raw

    def cc(name, raw, lang="c"):
        dest = out/(name+".o")
        subprocess.run(build.CC + ["-x", lang, "-c", "-", "-o", dest], input=raw,
                       check=True, env=env)
        objects.append(dest)

    asm = (build.BASE/"entry.S").read_bytes().replace(b"call neo_main", b"call kmain")
    cc("entry", asm.replace(b".skip 32768", b".skip 262144"), "assembler-with-cpp")
    v10, abi = source(LEGACY), source(ABI)
    for name in units:
        raw = source(name+".c").replace(f'#include "{LEGACY}"'.encode(), v10)
        cc(name, raw.replace(f'#include "{ABI}"'.encode(), abi))
    elf = out/"stock.elf"
    subprocess.run(["gcc", "-m32", "-no-pie", "-nostdlib", "-Wl,--build-id=none,--gc-sections",
                    "-T", build.BASE/"guest.ld", *objects, "-o", elf], check=True, env=env)
    rows = subprocess.check_output(["size","-A",elf],text=True).splitlines()
    if max(int(r[1])+int(r[2]) for line in rows if (r:=line.split()) and r[0]==".bss") > 0x04000000:
        raise ValueError("BSS overlaps tape")
    compiler = source("catalytic_ir_compiler.py")
    print(json.dumps(dict(guest=hashlib.sha256(elf.read_bytes()).hexdigest(),
                          compiler=hashlib.sha256(compiler).hexdigest(), revision=rev)))
    (out/"stock.json").write_text(json.dumps(hashes, indent=2)+"\n")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ["--v14"]):
        raise SystemExit("build_v13.py REGISTRY DISK_OUTPUT [--v14]")
    compile_stock(Path(sys.argv[1]), Path(sys.argv[2]), v14=len(sys.argv) == 4)
