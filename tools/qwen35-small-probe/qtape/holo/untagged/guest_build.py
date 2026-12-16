"""Build the audited V15.1 guarded mixed image plus one independent NEO leaf."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"guarded"))
import build


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def compile_guest(bridge,dest):
    build.require(sha(Path(build.__file__))=="1cee0ef22b8f08f257068851f567a104a4b59a65ef3eec5539bbeb08a48298a9","linker")
    h,stock,mixed=build.compile_images(bridge,dest)
    neo,obj,elf=[dest/name for name in ("neo_renamed.o","stream.o","stream.elf")]
    subprocess.run(["objcopy","--redefine-sym","v11_register_external_modules=ne15_register",
                    dest/"neo_external.o",neo],check=True)
    cc=["gcc",*h.CFLAGS_V151]
    subprocess.run([*cc,"-I",bridge/"v11_modular_core","-fstack-usage","-c",HERE/"stream.c","-o",obj],check=True)
    objs=[dest/Path(name).with_suffix(".o") for name in stock["source_sha256"] if name.endswith(".c")]
    subprocess.run([*cc,"-T",dest/"link_v151.ld",dest/"multiboot_v151.o",*objs,neo,obj,"-o",elf],check=True)
    build.require(not subprocess.check_output(["nm","-u",elf]).strip(),"undefined symbols")
    h.audit_instructions(elf)
    build.require(sha(mixed["elf_path"])==mixed["elf_sha256"],"base")
    meta={p.name:sha(p) for p in (elf,obj,neo,mixed["elf_path"],HERE/"stream.c",HERE/"guest_build.py")}
    with (dest/"pins.json").open("x") as f:
        json.dump(meta,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    compile_guest(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]))
