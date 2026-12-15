"""Build the standalone NEO guest or a combined AGS + NEO kernel."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bridge

BASE = HERE.parent
TARGET = runpy.run_path(str(BASE / "run.py"))
CC = ["gcc", "-m32", "-std=c11", "-ffreestanding", "-O2", "-fno-builtin",
      "-fno-pie", "-fno-strict-aliasing", "-fno-stack-protector",
      "-fno-asynchronous-unwind-tables", "-mno-mmx", "-mno-sse", "-mno-sse2",
      "-mno-80387", "-ffunction-sections", "-fdata-sections", "-Wall", "-Wextra",
      "-Werror", "-Wno-unused-function", "-I", str(HERE)]
DEFAULT = [HERE / "modules" / (name + ".c") for name in ("lex", "rows", "tiles")]


def parse_leaf(value):
    number, sep, filename = value.partition("=")
    if not sep or not filename:
        raise argparse.ArgumentTypeError("use ID=path/to/file.c")
    return int(number), Path(filename).resolve(strict=True)


def disk_directory(out):
    out = Path(out).resolve()
    existing = next(p for p in (out, *out.parents) if p.exists())
    if subprocess.check_output(["stat", "-f", "-c", "%T", existing]).strip() in (b"tmpfs", b"ramfs"):
        raise ValueError("disk output required")
    out.mkdir(parents=True, exist_ok=True)
    return out


def build(out, modules, src=None, pin=None, disable=(), add=(), replace=(), original=False):
    out = disk_directory(out)
    env = dict(os.environ, TMPDIR=str(out), TMP=str(out), TEMP=str(out))
    objects, table = [], {}
    source = None
    if src:
        raw = src.read_bytes()
        pin = pin or bridge.FROZEN["SHA"]
        changed, table = bridge.adapt(raw, pin, disable, [k for k, _ in add], [k for k, _ in replace])
        source = raw if original else changed
    elif original or disable or add or replace or pin:
        raise ValueError("Lab source required")
    if original and (disable or add or replace):
        raise ValueError("reference build is immutable")

    def compile_object(name, data, *args, lang="c"):
        dest = out / (name + ".o")
        subprocess.run(CC + list(args) + ["-x", lang, "-", "-c", "-o", dest],
                       input=data, check=True, env=env)
        objects.append(dest)

    start = (BASE / "entry.S").read_bytes()
    if src:
        start = start.replace(b"call neo_main", b"call kmain").replace(b".skip 32768", b".skip 262144")
    compile_object("entry", start, lang="assembler-with-cpp")
    if not original:
        model = ",".join(map(str, bytes.fromhex(TARGET["GGUF"])))
        compile_object("runtime", (HERE / "runtime.c").read_bytes(),
                       "-DNEO_MODEL_BYTES=" + model, "-Dmemcpy=neo_copy", "-Dmemset=neo_fill")
        for i, p in enumerate(modules):
            compile_object("module%d" % i, p.read_bytes(), "-iquote", str(p.parent))
    if src:
        compile_object("ags", source, "-iquote", str(src.parent))
        for n, p in [*add, *replace]:
            compile_object("leaf%d" % n, p.read_bytes(), "-DNEO_LEAF=neo_leaf_%d" % n,
                           "-DNEO_LEAF_ID=%dU" % n,
                           "-iquote", str(p.parent))
    elf = out / "kernel.elf"
    subprocess.run(["gcc", "-m32", "-no-pie", "-nostdlib", "-Wl,--build-id=none,--gc-sections",
                    "-T", BASE / "guest.ld", *objects, "-o", elf], check=True, env=env)
    sections = subprocess.check_output(["size", "-A", elf], text=True)
    for line in sections.splitlines():
        if line.startswith(".bss "):
            _, length, address = line.split()
            bridge.check(int(address) + int(length) <= 0x04000000, "kernel overlaps tape")
    record = dict(ags_sha=pin, original=original, leaves=table,
                  modules=[] if original else [p.name for p in modules],
                  objects={o.name: TARGET["sha"](o) for o in objects}, elf=TARGET["sha"](elf))
    (out / "build.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--modules", type=Path, nargs="+", default=DEFAULT,
                    help="trusted C modules to link, defaults to lex, rows, tiles")
    ap.add_argument("--ags", type=Path, help="reviewed frontier C file")
    ap.add_argument("--reviewed-sha", help="explicit pin for a reviewed successor")
    ap.add_argument("--disable", action="append", type=int, default=[])
    ap.add_argument("--add", action="append", type=parse_leaf, default=[])
    ap.add_argument("--replace", action="append", type=parse_leaf, default=[])
    ap.add_argument("--original", action="store_true", help="unmodified Lab reference")
    a = ap.parse_args()
    r = build(a.out, a.modules, a.ags, a.reviewed_sha, a.disable, a.add, a.replace, a.original)
    print(r["elf"], len(r["leaves"]), "Lab leaves", r["modules"])
