"""Extend the verified V16 standard registry in managed disk scratch. No boots."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PRE=HERE.parent/"chain165"
sys.path.insert(0,str(PRE))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root,out):
    if (sha(PRE/"build.py")!="ff2f44c1e8c4905f6c17e6ed0bb06e97f5ece57efeabdf857e05ea219826db67"
        or sha(PRE/"guard.h")!="6f93920b83b894575665d0f2cee32468351af11c17ae1c3596c1ce60c83ac6ec"
        or sha(PRE/"guest.json")!="9d6088c011263403d3c090a1cbb7d3bca222dda728a9a272b0e956fff8d40737"):
        raise ValueError("dependencies")
    import build as old
    old.build(root,out)
    old.check((out/"pins.json").read_bytes()==(PRE/"guest.json").read_bytes(),"predecessor")
    import v16_verify as verify
    import v16_build as b
    d=out/"v16"
    tree=ast.parse((root/"unite_4pillars_grand_v15_1.py").read_bytes())
    fn,=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="compile_vm_v151"]
    files,=[ast.literal_eval(x.value) for x in fn.body if isinstance(x,ast.Assign)
            and isinstance(x.targets[0],ast.Name) and x.targets[0].id=="c_files"]
    def link(obj,name):
        return b.live.link(out,files,d/obj,d/name,overrides=d)
    old.check(sha(link("merged.o","checked.elf"))==sha(d/"chain.elf"),"link order")
    reg=b.sources("standard","snapshot")["v11_core_registry"]
    seam="    v16_register_62();"
    old.check(reg.count(seam)==1,"registry")
    decl="".join(f"void neo{i}_register(void);\n" for i in (164,165,166))
    calls="".join(f"\n    neo{i}_register();" for i in (164,165,166))
    b.build.compile_unit(decl+reg.replace(seam,seam+calls),d/"extended.o")
    subprocess.run(["gcc",*b.h.CFLAGS_V151,"-I",root/"v11_modular_core","-fstack-usage","-c",
                    HERE/"certified.c","-o",d/"certified.o"],check=True)
    subprocess.run(["ld","-m","elf_i386","-r","-o",d/"plug.o",d/"extended.o",d/"certified.o"],check=True)
    elf=link("plug.o","certified.elf")
    sizes=b.wide.live.bounds(elf)
    old.check(sizes["to_tape"]>32<<20,"space")
    verify.verify()
    pins={p.name:sha(p) for p in [elf,d/"chain.elf",d/"standard.elf",d/"certified.o",
                                  PRE/"guard.h",PRE/"guest.json",HERE/"assemble.py",HERE/"certified.c"]}
    pins.update(release=old.RELEASE,load_end=sizes["load_end"])
    with (out/"certified.json").open("x") as f:
        json.dump(pins,f,sort_keys=True,indent=2)
        f.write("\n")
    print(pins)


if __name__=="__main__":
    build(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]))
