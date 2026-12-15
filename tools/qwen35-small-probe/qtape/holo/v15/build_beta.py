"""Specialize just two translation units in memory. No change to the production graph."""
from pathlib import Path
import json
import os
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"jspace"))
from build_taps import ROOT,read,once,sha


def specialize():
    graph=read(ROOT/"src/models/qwen35.cpp","78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02")
    worker=read(HERE.parent/"latent.cpp","00e8691b0aa1f9a6f92591a0e4570fd6621953aa5d2003b4fe24d7cf5ca3db2e")
    graph=r"""extern "C" bool neo_end_at_hidden();
extern bool neo_inject;
void neo_capture(struct ggml_tensor *,struct ggml_tensor *);
void neo_supply(struct ggml_tensor *,int,int,void *);
"""+graph
    head="    cur = build_lora_mm(model.output, cur, model.output_s);"
    graph=once(graph,head,"""    if (neo_end_at_hidden()) {
        res->t_logits = nullptr;
        ggml_build_forward_expand(gf, cur);
        return;
    }
"""+head)
    original="build_lora_mm(model.layers[il].ssm_beta, cur, model.layers[il].ssm_beta_s)"
    graph=once(graph,"ggml_tensor * beta = "+original+";", """ggml_tensor * beta;
    if (il==0 && neo_inject) {
        beta=ggml_custom_4d(ctx0,GGML_TYPE_F32,num_v_heads,n_seq_tokens*n_seqs,1,1,
                            &cur,1,neo_supply,1,nullptr);
    } else {
        beta="""+original+""";
    }
    if (il==0) neo_capture(cur,beta);""")
    graft=r"""
bool neo_inject=false;
static ggml_tensor * pre=nullptr,* gate=nullptr;
static float supplied[16];
static int calls=0;
static bool suitable(ggml_tensor *t,int n) {
    return t && t->data && t->type==GGML_TYPE_F32 && ggml_is_contiguous(t) && ggml_nelements(t)==n;
}
void neo_capture(ggml_tensor * a,ggml_tensor * b) {
    pre=a; gate=b;
    ggml_set_output(a);
    ggml_set_output(b);
}
void neo_supply(ggml_tensor *dst,int ith,int nth,void*) {
    if (ith!=0) return;
    GGML_ASSERT(nth>0 && neo_inject && !calls &&
                suitable(dst->src[0],1024) && suitable(dst,16));
    memcpy(dst->data,supplied,sizeof supplied);
    ++calls;
}
"""
    worker=once(worker,"int main(int argc,",graft+"\nint main(int argc,")
    worker=once(worker,'const bool packed = argc==2 && !strcmp(argv[1],"holo");',
        'neo_inject=argc==2 && !strcmp(argv[1],"inject");\n    const bool packed = neo_inject || (argc==2 && !strcmp(argv[1],"holo"));')
    worker=once(worker,'require(packed || (argc==2 && !strcmp(argv[1],"dense")), "mode");',
                'require(packed, "mode");')
    insert="        llama_memory_clear(llama_get_memory(ctx.get()),true);"
    worker=once(worker,insert,r"""        calls=0;
        if (neo_inject) {
            require(fread(supplied,4,16,stdin)==16,"external gate");
            for (float value:supplied) require(std::isfinite(value),"nonfinite");
        }
"""+insert)
    out='        require(fwrite(h,4,width,stdout)==width && !fflush(stdout),"reply");'
    worker=once(worker,out,r"""        require(calls==int(neo_inject) && suitable(pre,width) && suitable(gate,16),"capture");
        require(!neo_inject || !memcmp(gate->data,supplied,sizeof supplied),"gate drift");
        require(fwrite(pre->data,4,width,stdout)==width && fwrite(gate->data,4,16,stdout)==16,"taps");
"""+out)
    return graph,worker


def build(out):
    if subprocess.check_output(["stat","-f","-c","%T",out.parent]).strip() in (b"tmpfs",b"ramfs"):
        raise ValueError("disk required")
    out.mkdir(exist_ok=False)
    flags=["g++","-std=c++17","-O2","-DNDEBUG","-DGGML_USE_CPU","-march=amdfam10",
           "-Isrc","-Isrc/models","-Iinclude","-Iggml/include","-Ivendor"]
    graph,worker=specialize()
    objects=[]
    for name,data in (("graph",graph),("worker",worker)):
        obj=out/(name+".o")
        subprocess.run(flags+["-x","c++","-c","-","-o",obj],input=data.encode(),check=True,
                       cwd=ROOT,env=dict(os.environ,TMPDIR=str(out)))
        objects.append(obj)
    base=ROOT/"build/catcas-cpu/neo"
    libs=[base/"src/libllama.a",*(base/"ggml/src"/("lib"+name+".a") for name in
                               ("ggml","ggml-cpu","ggml-base"))]
    exe=out/"worker"
    subprocess.run(flags+["-static-libstdc++","-static-libgcc","-Wl,--wrap=sqrtf",*objects,*libs,
                          "-ldl","-pthread","-lm","-o",exe],cwd=ROOT,check=True)
    return dict(builder=sha(Path(__file__).read_bytes()),graph=sha(graph.encode()),input=sha(worker.encode()),
                artifacts={p.name:sha(p.read_bytes()) for p in (*objects,*libs,exe)})


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
