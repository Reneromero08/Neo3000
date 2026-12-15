"""Attach one independently testable motion to the certified mixed kernel."""
import json
import os
from pathlib import Path
import subprocess
import sys
import hashlib
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"guarded"))
import build


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def motion(bridge, dest):
    h, stock, mixed = build.compile_images(bridge, dest)
    core = bridge/"v11_modular_core"
    neo, obj, elf = [dest/name for name in ("neo_renamed.o", "motion.o", "motion.elf")]
    subprocess.run(["objcopy", "--redefine-sym", "v11_register_external_modules=ne15_register",
                    dest/"neo_external.o", neo], check=True)
    cc = ["gcc", *h.CFLAGS_V151]
    subprocess.run([*cc, "-I", core, "-c", HERE/"motion.c", "-o", obj], check=True)
    objs = [dest/Path(name).with_suffix(".o") for name in stock["source_sha256"] if name.endswith(".c")]
    subprocess.run([*cc, "-T", dest/"link_v151.ld", dest/"multiboot_v151.o", *objs, neo, obj,
                    "-o", elf], check=True)
    build.require(not subprocess.check_output(["nm", "-u", elf]).strip(), "undefined symbols")
    h.audit_instructions(elf)
    build.require(sha(mixed["elf_path"]) == mixed["elf_sha256"], "mutated base")
    print(json.dumps({p.name:sha(p) for p in (elf, obj, neo, mixed["elf_path"], HERE/"motion.c",
                                               HERE/"motion_build.py")}, sort_keys=True))


if __name__ == "__main__":
    motion(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
