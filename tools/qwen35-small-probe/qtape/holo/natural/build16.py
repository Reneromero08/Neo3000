"""Reproduce V16.0 standard, then register one NEO operation. No guest execution."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
RELEASE="cb3d64488b774ff0472284797b6d71871aae4afd407dcf08aefbe6c4d4ab81ce"
BASE="1a457de58060a2ede72ba190d6a72b4a7459377a198e34ef0df51d8b67b31062"


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def hashfile(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def build(bridge,out,base_only):
    v=bridge/"v16"
    check(hashfile(v/"v16_release.json")==RELEASE and not out.exists(),"pin or target")
    sys.path.insert(0,str(v))
    import v16_verify as verify
    verify.verify()
    import v16_build as b
    s=importlib.util.spec_from_file_location("neo_pinned",HERE.parent/"guarded/build.py")
    check(hashfile(Path(s.origin))=="1cee0ef22b8f08f257068851f567a104a4b59a65ef3eec5539bbeb08a48298a9","builder")
    guarded=importlib.util.module_from_spec(s)
    s.loader.exec_module(guarded)
    h,stock,_=guarded.compile_images(bridge,out)
    sub=out/"v16"
    sub.mkdir()
    units=b.sources("standard","snapshot")
    expected=verify.read("v16_release.json")["builds"]["standard"]
    check({n:b.digest(data.encode()) for n,data in units.items()}==expected["inputs"],"units")
    for name,text in units.items():
        b.build.compile_unit(text,sub/(name+".o"))
    subprocess.run(["ld","-m","elf_i386","-r","-o",sub/"v11_legacy_ops.o",
                    *(sub/(n+".o") for n in ("legacy","op60","op62"))],check=True)
    stock16=b.live.link(out,stock["source_sha256"],sub/"v11_core_registry.o",sub/"standard.elf",overrides=sub)
    check(hashfile(stock16)==BASE==expected["images"]["native"]["sha256"],"V16 base")
    print("Stock V16 identical",BASE,flush=True)
    if base_only:
        return
    # The release registry's existing OP60/61/62 calls remain intact.
    target="    v16_register_62();"
    source=units["v11_core_registry"]
    check(source.count(target)==1,"registry seam")
    text="void neo164_register(void);\n"+source.replace(target,target+"\n    neo164_register();")
    b.build.compile_unit(text,sub/"registry.o")
    obj=sub/"natural.o"
    subprocess.run(["gcc",*h.CFLAGS_V151,"-I",bridge/"v11_modular_core","-fstack-usage","-c",
                    HERE/"natural.c","-o",obj],check=True)
    objs=[sub/"registry.o"]
    for src in [k for k in stock["source_sha256"] if k.endswith(".c")][1:]:
        name=Path(src).with_suffix(".o")
        objs.append((sub if (sub/name).exists() else out)/name)
    elf=sub/"natural.elf"
    subprocess.run(["gcc",*h.CFLAGS_V151,"-T",out/"link_v151.ld",out/"multiboot_v151.o",
                    *objs,obj,"-o",elf],check=True)
    h.audit_instructions(elf)
    check(not subprocess.check_output(["nm","-u",elf]).strip(),"unresolved")
    sizes=b.wide.live.bounds(elf)
    check(sizes["to_tape"]>32<<20,"packet space")
    verify.verify()
    pins={p.name:hashfile(p) for p in [HERE/"natural.c",HERE/"build16.py",stock16,elf,obj,sub/"registry.o"]}
    pins.update(release=RELEASE,source_count=len(verify.source_pins()),load_end=sizes["load_end"])
    with (out/"pins.json").open("x") as f:
        json.dump(pins,f,sort_keys=True,indent=2)
        f.write("\n")
    print("OP164",pins)


if __name__=="__main__":
    build(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]),sys.argv[3:]==["--base"])
