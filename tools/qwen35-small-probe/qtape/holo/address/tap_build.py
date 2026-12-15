"""Opt-in synchronized output of Qwen's actual first GDN, before gating."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"inertia"))
import build


def specialize():
    graph,worker=build.sources()
    pins=json.loads((HERE.parent/"inertia/build.json").read_bytes())
    if build.sha(graph.encode())!=pins["graph"] or build.sha(worker.encode())!=pins["input"]:
        raise ValueError("base source")
    graph="extern struct ggml_tensor *address_read[3];\n"+graph
    hook="ggml_tensor * output = build_recurrent_attn(inp, ssm_states_all, q_conv, k_conv, v_conv, gate, beta, state, il);"
    graph=build.once(graph,hook,hook+"""
    if (il==0 && neq_supply) {
        address_read[0]=output;
        address_read[1]=gate;
        address_read[2]=beta;
        for (auto t:address_read)
            for (;t;t=t->view_src) ggml_set_output(t);
    }""")
    worker=build.once(worker,"bool neq_supply=false;",
                      "ggml_tensor *address_read[3]{};\nbool neq_supply=false;")
    hook='        require(fwrite(h,4,width,stdout)==width && !fflush(stdout),"reply");'
    # The fourth-block vector is still checked but cannot serve as a side channel.
    worker=build.once(worker,hook,"""
        for (int j=0; j<3; ++j) {
            auto t=address_read[j];
            const size_t n=j ? 16 : 2048;
            require(neq_supply && t && t->data && t->type==GGML_TYPE_F32 &&
                    ggml_is_contiguous(t) && size_t(ggml_nelements(t))==n,"read tap");
            require(fwrite(t->data,4,n,stdout)==n,"write tap");
        }
        require(!fflush(stdout),"flush");""")
    return graph,worker


def compile_probe(out):
    with patch.object(build,"sources",return_value=specialize()):
        meta=build.build(out)
    return dict(meta,tap_builder=build.sha(Path(__file__).read_bytes()))


if __name__=="__main__":
    print(json.dumps(compile_probe(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
