"""Capture native stages or omit the entire layer-zero chain in an isolated CPU probe."""
from pathlib import Path
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"jspace"))
from build_taps import ROOT, read, once, sha

CALLBACK = r"""
bool neq_supply=false;
static ggml_tensor *values[4];
static float supplied[6144];
static unsigned calls=0;
void neq_record(ggml_tensor *x,ggml_tensor *q,ggml_tensor *c,ggml_tensor *a) {
    values[0]=x; values[1]=q; values[2]=c; values[3]=a;
    for(auto t:values) if(t) ggml_set_output(t);
}
void neq_activation(ggml_tensor *dst,int ith,int nth,void*) {
    if (ith) return;
    GGML_ASSERT(neq_supply && !calls && nth>0 && dst->type==GGML_TYPE_F32 &&
                ggml_nelements(dst)==6144 && ggml_is_contiguous(dst));
    memcpy(dst->data,supplied,sizeof supplied);
    ++calls;
}
"""


def specialize():
    graph = read(ROOT/"src/models/qwen35.cpp",
                 "78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02")
    worker = read(HERE.parent/"latent.cpp",
                  "00e8691b0aa1f9a6f92591a0e4570fd6621953aa5d2003b4fe24d7cf5ca3db2e")
    graph = """extern "C" bool neo_end_at_hidden();
extern bool neq_supply;
void neq_record(struct ggml_tensor *,struct ggml_tensor *,struct ggml_tensor *,struct ggml_tensor *);
void neq_activation(struct ggml_tensor *,int,int,void *);
"""+graph
    head = "    cur = build_lora_mm(model.output, cur, model.output_s);"
    graph = once(graph, head, """    if (neo_end_at_hidden()) {
        res->t_logits = nullptr;
        ggml_build_forward_expand(gf, cur);
        return;
    }
"""+head)
    graph = once(graph, "auto qkvz = build_qkvz(cur, il);", """bool external = il==0 && neq_supply;
    auto qkvz = external ? std::make_pair((ggml_tensor*)nullptr,
        build_lora_mm(model.layers[il].wqkv_gate, cur, model.layers[il].wqkv_gate_s))
        : build_qkvz(cur, il);""")
    graph = once(graph, "conv_input = build_conv_state(inp, conv_states_all,",
                 "conv_input = external ? nullptr : build_conv_state(inp, conv_states_all,")
    graph = once(graph, "conv_output_proper = ggml_ssm_conv(ctx0, conv_input, conv_kernel);",
                 "conv_output_proper = external ? nullptr : ggml_ssm_conv(ctx0, conv_input, conv_kernel);")
    graph = once(graph, 'cb(conv_output_proper, "conv_output_raw", il);',
                 'if (!external) cb(conv_output_proper, "conv_output_raw", il);')
    graph = once(graph, "conv_output_silu = ggml_silu(ctx0, conv_output_proper);",
                 """conv_output_silu = external ?
        ggml_custom_4d(ctx0,GGML_TYPE_F32,conv_channels,n_seq_tokens,n_seqs,1,
                       &cur,1,neq_activation,1,nullptr) : ggml_silu(ctx0, conv_output_proper);
    if (il==0) neq_record(cur,qkv_mixed,conv_output_proper,conv_output_silu);""")
    worker = once(worker, "int main(int argc,", CALLBACK+"\nint main(int argc,")
    worker = once(worker, 'const bool packed = argc==2 && !strcmp(argv[1],"holo");',
                  'neq_supply=argc==2 && !strcmp(argv[1],"inject");\n'
                  '    const bool packed = neq_supply || (argc==2 && !strcmp(argv[1],"holo"));')
    worker = once(worker, 'require(packed || (argc==2 && !strcmp(argv[1],"dense")), "mode");',
                  'require(packed, "mode");')
    worker = once(worker, "        require(command==width &&", """        const unsigned step=command>>16;
        command&=65535;
        require(step<8 && command==width &&""")
    worker = once(worker, "        llama_memory_clear(llama_get_memory(ctx.get()),true);",
                  """        calls=0;
        if(neq_supply) {
            require(fread(supplied,4,6144,stdin)==6144,"terminal");
            for(float v:supplied) require(std::isfinite(v),"supply");
        }
        if(!step) llama_memory_clear(llama_get_memory(ctx.get()),true);
        else require(llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0)==int(step)-1,"position");
""")
    worker = once(worker, "llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0)==0,",
                  "llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0)==int(step),")
    out = '        require(fwrite(h,4,width,stdout)==width && !fflush(stdout),"reply");'
    worker = once(worker, out, """        require(calls==unsigned(neq_supply),"path");
        for(unsigned j=0;j<4;j++) {
            auto t=values[j];
            if(neq_supply && (j==1 || j==2)) { require(!t,"duplicate"); continue; }
            int n=j ? 6144 : 1024;
            require(t && t->data && t->type==GGML_TYPE_F32 && ggml_is_contiguous(t)
                    && ggml_nelements(t)==n,"capture");
            if(neq_supply && j==3) require(!memcmp(t->data,supplied,sizeof supplied),"injection");
            require(fwrite(t->data,4,n,stdout)==unsigned(n),"write tensor");
        }
"""+out)
    return graph, worker


def build(out):
    if out.parent != Path(os.environ["TMPDIR"]).resolve(strict=True) or "Scratch" not in out.parts:
        raise ValueError("use a fresh managed disk allocation")
    if subprocess.check_output(["stat","-f","-c","%T",out.parent]).strip() in (b"tmpfs", b"ramfs"):
        raise ValueError("disk required")
    out.mkdir()
    flags = ["g++", "-std=c++17", "-O2", "-DNDEBUG", "-DGGML_USE_CPU", "-march=amdfam10",
             "-Isrc", "-Isrc/models", "-Iinclude", "-Iggml/include", "-Ivendor"]
    graph, worker = specialize()
    objects = []
    for name, data in (("graph",graph), ("worker",worker)):
        obj = out/(name+".o")
        subprocess.run(flags+["-x","c++","-c","-","-o",obj],input=data.encode(),check=True,
                       cwd=ROOT,env=dict(os.environ,TMPDIR=str(out)))
        objects.append(obj)
    base = ROOT/"build/catcas-cpu/neo"
    libs = [base/"src/libllama.a", *(base/"ggml/src"/("lib"+name+".a") for name in
                                   ("ggml","ggml-cpu","ggml-base"))]
    hashes = json.loads((HERE.parent/"v15/beta_build.json").read_text())["artifacts"]
    if any(sha(p.read_bytes()) != hashes[p.name] for p in libs):
        raise ValueError("base libraries changed")
    exe = out/"worker"
    subprocess.run(flags+["-static-libstdc++","-static-libgcc","-Wl,--wrap=sqrtf",*objects,*libs,
                          "-ldl","-pthread","-lm","-o",exe],cwd=ROOT,check=True)
    return dict(builder=sha(Path(__file__).read_bytes()),graph=sha(graph.encode()),input=sha(worker.encode()),
                artifacts={p.name:sha(p.read_bytes()) for p in (*objects,*libs,exe)})


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]).resolve()), sort_keys=True, indent=2))
