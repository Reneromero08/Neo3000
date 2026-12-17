"""Compile two disjoint Qwen graphs from the frozen CatCAS sources."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'guarded'))
import worker_build as cpu
from worker_build import read, ROOT, once


def graph_pair(start):
    assert start in (0, 1)
    graph = read(ROOT/"src/models/qwen35.cpp",
                 "78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02")
    worker = read(HERE.parent/"latent.cpp",
                  "00e8691b0aa1f9a6f92591a0e4570fd6621953aa5d2003b4fe24d7cf5ca3db2e")
    graph = 'extern "C" bool neo_end_at_hidden();\nextern struct ggml_tensor *boundary;\n' + graph
    loop = "for (int il = 0; il < n_layer; ++il) {"
    graph = once(graph, loop, loop.replace("il = 0", f"il = {start}"))
    head = "    cur = build_lora_mm(model.output, cur, model.output_s);"
    graph = once(graph, head, """    if (neo_end_at_hidden()) {
        res->t_logits = nullptr;
        ggml_build_forward_expand(gf, cur);
        return;
    }
""" + head)
    if not start:
        tap = 'cb(cur, "l_out", il);'
        graph = once(graph, tap, tap+' if (!il) { boundary=cur; ggml_set_output(cur); }')
    worker = once(worker, "int main(int argc,", "ggml_tensor *boundary=nullptr;\nint main(int argc,")
    worker = once(worker, 'require(packed || (argc==2 && !strcmp(argv[1],"dense")), "mode");',
                  'require(argc==2 && !strcmp(argv[1],"dense"), "mode");')
    worker = once(worker, "        require(command==width &&", """        unsigned step=command>>16;
        command&=65535;
        require(step<8 && command==width &&""")
    worker = once(worker, "        llama_memory_clear(llama_get_memory(ctx.get()),true);",
                  """        if(!step) llama_memory_clear(llama_get_memory(ctx.get()),true);
        else require(llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0)==int(step)-1,"position");""")
    worker = once(worker, "llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0)==0,",
                  "llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0)==int(step),")
    # Embeddings have no token-triggered broadcast. Supply all four M-RoPE
    # components explicitly, including the unused fourth coordinate.
    worker = once(worker, "batch.embd=x.data();", """batch.embd=x.data();
        llama_pos s=static_cast<llama_pos>(step);
        llama_pos axes[4]={s,s,s,0};
        batch.pos=axes;""")
    out = '        require(fwrite(h,4,width,stdout)==width && !fflush(stdout),"reply");'
    check = '        require(!boundary,"unexpected layer 0");\n' if start else """
        require(boundary && boundary->data && ggml_is_contiguous(boundary)
                && boundary->type==GGML_TYPE_F32 && ggml_nelements(boundary)==width
                && fwrite(boundary->data,4,width,stdout)==width,"layer 0");
"""
    return graph, once(worker, out, check + out)


if __name__ == "__main__":
    for i, name in enumerate(("native", "tail")):
        cpu.specialize = lambda: graph_pair(i)
        print(json.dumps({name: cpu.build(Path(sys.argv[1]+name).resolve())}, sort_keys=True))
