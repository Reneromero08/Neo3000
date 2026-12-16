"""Build only. Use the exact release and OP164 compilation inputs."""
import json
import subprocess
import sys
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"natural"
sys.path.insert(0,str(OLD))
from build16 import hashfile, check, RELEASE, BASE


def build(root,out):
    v=root/"v16"
    old=json.loads((OLD/"guest.json").read_bytes())
    check(hashfile(v/"v16_release.json")==RELEASE and hashfile(OLD/"natural.c")==old["natural.c"],"release")
    sys.path.insert(0,str(v))
    import v16_verify as verify
    verify.verify()
    import v16_build as b
    spec=spec_from_file_location("guarded",HERE.parent/"guarded/build.py")
    check(hashfile(Path(spec.origin))=="1cee0ef22b8f08f257068851f567a104a4b59a65ef3eec5539bbeb08a48298a9","builder")
    guarded=module_from_spec(spec)
    spec.loader.exec_module(guarded)
    h,stock,_=guarded.compile_images(root,out)
    d=out/"v16"
    d.mkdir()
    units=b.sources("standard","snapshot")
    expected=verify.read("v16_release.json")["builds"]["standard"]
    check({n:b.digest(data.encode()) for n,data in units.items()}==expected["inputs"],"source")
    for n,body in units.items():
        b.build.compile_unit(body,d/(n+".o"))
    subprocess.run(["ld","-m","elf_i386","-r","-o",d/"v11_legacy_ops.o",
                    *(d/(n+".o") for n in ("legacy","op60","op62"))],check=True)
    link=lambda obj,elf:b.live.link(out,stock["source_sha256"],d/obj,d/elf,overrides=d)
    base=link("v11_core_registry.o","standard.elf")
    check(hashfile(base)==BASE==expected["images"]["native"]["sha256"],"baseline")
    seam="    v16_register_62();"
    registry=units["v11_core_registry"]
    check(registry.count(seam)==1,"seam")
    body="void neo164_register(void);\nvoid neo165_register(void);\n"
    b.build.compile_unit(body+registry.replace(seam,seam+"\n    neo164_register();\n    neo165_register();"),
                         d/"registry.o")
    subprocess.run(["gcc",*h.CFLAGS_V151,"-I",root/"v11_modular_core","-fstack-usage","-c",
                    HERE/"chain.c","-o",d/"chain.o"],check=True)
    subprocess.run(["ld","-m","elf_i386","-r","-o",d/"merged.o",d/"registry.o",d/"chain.o"],check=True)
    elf=link("merged.o","chain.elf")
    sizes=b.wide.live.bounds(elf)
    check(sizes["to_tape"]>32<<20,"packet space")
    verify.verify()
    pins={p.name:hashfile(p) for p in [OLD/"natural.c",HERE/"chain.c",HERE/"build.py",
                                      base,elf,d/"registry.o",d/"chain.o"]}
    pins.update(release=RELEASE,load_end=sizes["load_end"])
    with (out/"pins.json").open("x") as f:
        json.dump(pins,f,sort_keys=True,indent=2)
        f.write("\n")
    print(pins)


if __name__=="__main__":
    build(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]))
