"""Private CPU specialization. Reuse the pinned model and worker without source edits."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
LAYERS = (1, 4, 8, 12, 18)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(p,h):
    raw = p.read_bytes()
    if sha(raw) != h:
        raise ValueError(str(p))
    return raw.decode()


def once(text, pivot, addition):
    if text.count(pivot) != 1:
        raise ValueError(pivot)
    return text.replace(pivot, addition)


def build(out):
    if subprocess.check_output(["stat","-f","-c","%T",out.parent]).strip() in (b"tmpfs",b"ramfs"):
        raise ValueError("disk required")
    out.mkdir(exist_ok=False)
    graph = read(ROOT/"src/models/qwen35.cpp","78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02")
    worker = read(HERE.parent/"latent.cpp","00e8691b0aa1f9a6f92591a0e4570fd6621953aa5d2003b4fe24d7cf5ca3db2e")
    hook = '        cb(cur, "l_out", il);'
    graph = 'extern "C" bool neo_end_at_hidden();\nvoid js_capture(int,struct ggml_tensor *);\n'+once(
        graph,hook,hook+'\n        js_capture(il+1,cur);')
    head = "    cur = build_lora_mm(model.output, cur, model.output_s);"
    graph = once(graph,head,"""    if (neo_end_at_hidden()) {
        res->t_logits = nullptr;
        ggml_build_forward_expand(gf, cur);
        return;
    }
"""+head)
    graft = r"""
static ggml_tensor * taps[5]={};
constexpr int levels[]={1,4,8,12,18};
void js_capture(int block,ggml_tensor * x) {
    for(int k=0;k<5;++k) if(levels[k]==block){
        ggml_set_output(x);
        taps[k]=x;
    }
}
"""
    if "{"+",".join(map(str,LAYERS))+"}" not in graft:
        raise ValueError("layers")
    worker = once(worker,"int main(int argc,",graft+"\nint main(int argc,")
    output = '        require(fwrite(h,4,width,stdout)==width && !fflush(stdout),"reply");'
    worker = once(worker,output,r"""        for(auto *t:taps){
            require(t && t->type==GGML_TYPE_F32 && ggml_is_contiguous(t) &&
                    ggml_nelements(t)==width && t->data,"capture geometry");
            const float *data=ggml_get_data_f32(t);
            require(finite(data) && fwrite(data,4,width,stdout)==width,"tap");
        }
"""+output)
    flags = ["g++","-std=c++17","-O2","-DNDEBUG","-DGGML_USE_CPU","-march=amdfam10",
             "-Isrc","-Isrc/models","-Iinclude","-Iggml/include","-Ivendor"]
    objects = []
    for name,data in (("graph",graph),("worker",worker)):
        obj = out/(name+".o")
        subprocess.run(flags+["-x","c++","-c","-","-o",obj],input=data.encode(),check=True,
                       cwd=ROOT,env=dict(os.environ,TMPDIR=str(out)))
        objects.append(obj)
    base = ROOT/"build/catcas-cpu/neo"
    libs = [base/"src/libllama.a",*(base/"ggml/src"/("lib"+name+".a") for name in
                                  ("ggml","ggml-cpu","ggml-base"))]
    exe = out/"capture"
    subprocess.run(flags+["-static-libstdc++","-static-libgcc","-Wl,--wrap=sqrtf",*objects,*libs,
                          "-ldl","-pthread","-lm","-o",exe],cwd=ROOT,check=True)
    return {p.name:sha(p.read_bytes()) for p in (*objects,*libs,exe)}


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
