"""CPU-only, continuous input to Qwen block four. Build solely in managed scratch."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"jspace"))
from build_taps import ROOT, once, read, sha


def build(dest):
    temp = Path(os.environ["TMPDIR"]).resolve(strict=True)
    if (dest.parent != temp or temp.name != "payload" or "Scratch" not in temp.parts or
            subprocess.check_output(["stat","-f","-c","%T",temp]).strip() in (b"tmpfs",b"ramfs")):
        raise ValueError("managed disk scratch required")
    dest.mkdir(exist_ok=False)
    graph = read(ROOT/"src/models/qwen35.cpp","78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02")
    worker = read(HERE.parent/"latent.cpp","00e8691b0aa1f9a6f92591a0e4570fd6621953aa5d2003b4fe24d7cf5ca3db2e")
    hook = '        cb(cur, "l_out", il);'
    graph = 'extern "C" bool neo_end_at_hidden();\n' + once(graph, hook, hook+"""
        if (il == 3 && neo_end_at_hidden()) {
            if (inp_out_ids) {
                cur = ggml_get_rows(ctx0, cur, inp_out_ids);
            }
            res->t_h_nextn = cur;
            res->t_logits = nullptr;
            ggml_set_output(cur);
            ggml_build_forward_expand(gf, cur);
            return;
        }""")
    worker = once(worker, 'packed || (argc==2 && !strcmp(argv[1],"dense"))', 'packed')
    worker = once(once(worker,"i<=2048","i<=16384"),"i<2048","i<16384")
    worker = once(worker,"        batch.embd=x.data();","""        batch.embd=x.data();
        require(llama_model_rope_type(model.get())==LLAMA_ROPE_TYPE_IMROPE,"IMRoPE");
        llama_pos coordinates[4]={0,0,0,0};
        batch.pos=coordinates;""")
    flags = ["g++","-std=c++17","-O2","-DNDEBUG","-DGGML_USE_CPU","-march=amdfam10",
             "-Isrc","-Isrc/models","-Iinclude","-Iggml/include","-Ivendor"]
    objects = []
    for name,data in (("graph",graph),("worker",worker)):
        obj = dest/(name+".o")
        subprocess.run(flags+["-x","c++","-c","-","-o",obj],input=data.encode(),check=True,
                       cwd=ROOT,env=dict(os.environ,TMPDIR=str(dest)))
        objects.append(obj)
    base = ROOT/"build/catcas-cpu/neo"
    libs = [base/"src/libllama.a",*(base/"ggml/src"/("lib"+name+".a") for name in
                                  ("ggml","ggml-cpu","ggml-base"))]
    prior = json.loads((HERE.parent/"guarded/position_taps_build.json").read_bytes())["artifacts"]
    if any(sha(p.read_bytes()) != prior[p.name] for p in libs):
        raise ValueError("changed libraries")
    exe = dest/"capture"
    subprocess.run(flags+["-static-libstdc++","-static-libgcc","-Wl,--wrap=sqrtf",*objects,*libs,
                          "-ldl","-pthread","-lm","-o",exe],cwd=ROOT,check=True)
    return dict(builder=sha(Path(__file__).read_bytes()),
                artifacts={p.name:sha(p.read_bytes()) for p in (*objects,*libs,exe)})


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
