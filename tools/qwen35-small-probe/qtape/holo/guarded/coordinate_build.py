"""New opt-in capture worker. Reuse the frozen chain builder and static libraries."""
from pathlib import Path
import hashlib
import json
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import worker_build as parent


def specialize():
    graph,worker = parent.specialize()
    once = parent.once
    # The allocator can release the underlying matrix of a reshape even
    # when the shape-only view was marked as an output.
    worker = once(worker, "    for(auto t:values) if(t) ggml_set_output(t);",
                  """    for(auto t:values) {
        for (auto base=t; base; base=base->view_src) ggml_set_output(base);
    }""")
    graph = once(graph, "extern bool neq_supply;", """extern bool neq_supply;
extern struct ggml_tensor *neq_window;""")
    graph = once(graph, "if (il==0) neq_record(cur,qkv_mixed,conv_output_proper,conv_output_silu);",
                 """if (il==0) {
        neq_record(cur,qkv_mixed,conv_output_proper,conv_output_silu);
        neq_window=conv_input;
        if (neq_window) ggml_set_output(neq_window);
    }""")
    worker = once(worker, "bool neq_supply=false;", """bool neq_supply=false;
ggml_tensor *neq_window=nullptr;
static float prior[3][6144];""")
    worker = once(worker, "        batch.embd=x.data();", """        batch.embd=x.data();
        const auto t=static_cast<llama_pos>(step);
        llama_pos coordinates[4]={t,t,t,0};
        require(llama_model_rope_type(model.get())==LLAMA_ROPE_TYPE_IMROPE,"IMRoPE");
        batch.pos=coordinates;""")
    worker = once(worker,'        require(calls==unsigned(neq_supply),"path");',
                  """        require(calls==unsigned(neq_supply),"path");
        if (neq_supply) require(!neq_window,"native history on injected arm");
        else {
            require(neq_window && neq_window->type==GGML_TYPE_F32 &&
                    neq_window->ne[0]==4 && neq_window->ne[1]==6144 &&
                    ggml_is_contiguous(neq_window),"convolution layout");
            if (!step) memset(prior,0,sizeof prior);
            const float *window=static_cast<const float *>(neq_window->data);
            auto *qkv=values[1];
            require(qkv && qkv->data && qkv->type==GGML_TYPE_F32 &&
                    ggml_nelements(qkv)==6144 && ggml_is_contiguous(qkv),"qkv tap");
            for (int j=0;j<6144;++j) {
                for (int k=0;k<3;++k)
                    require(window[4*j+k]==prior[k][j],"native prior row");
                require(!memcmp(window+4*j+3,static_cast<const float*>(qkv->data)+j,4),
                        "qkv capture alias");
            }
            memmove(prior[0],prior[1],2*sizeof prior[0]);
            memcpy(prior[2],qkv->data,sizeof prior[2]);
        }""")
    return graph,worker


def build(dest):
    digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    if digest(parent.__file__)!="8293279065e2950c103b1b907e6a6aa8b6b9313232166cd3ae57b840adfb1c8e":
        raise ValueError("parent builder drift")
    inputs=specialize()
    with patch.object(parent,"specialize",return_value=inputs):
        meta=parent.build(dest)
    return dict(meta,coordinate_builder=digest(__file__))


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
