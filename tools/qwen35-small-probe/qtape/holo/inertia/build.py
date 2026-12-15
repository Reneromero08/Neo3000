"""Build the stateful four-block tap against the archived CatCAS CPU libraries."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"guarded"))
import coordinate_build as coords
from build_taps import ROOT, once, read, sha


def sources():
    for name, digest in (
        ("guarded/coordinate_build.py","460371ed1dd5204a0274791033f12375a8d83da5b9d4bc8d8c5f734c961d2de6"),
        ("guarded/worker_build.py","8293279065e2950c103b1b907e6a6aa8b6b9313232166cd3ae57b840adfb1c8e"),
        ("jspace/build_taps.py","cde238a1e545744428cb2463238d6379af6a1759af59649ac5a7695db9ef945b")):
        read(HERE.parent/name,digest)
    graph, worker = coords.specialize()
    graph = "extern struct ggml_tensor *q38_state;\n"+graph
    hook = '        cb(cur, "l_out", il);'
    graph = once(graph,hook,hook+"""
        if (il == 3 && neo_end_at_hidden()) {
            if (inp_out_ids) cur = ggml_get_rows(ctx0, cur, inp_out_ids);
            res->t_h_nextn = cur;
            res->t_logits = nullptr;
            ggml_set_output(cur);
            ggml_build_forward_expand(gf, cur);
            return;
        }""")
    # One sequence, one state row. Read the live state after the graph has synchronized.
    hook = 'ggml_tensor * ssm_states_all  = mctx_cur->get_s_l(il);'
    graph = once(graph,hook,hook+"""
    if (il==0) {
        GGML_ASSERT(mctx_cur->get_size()==1 && mctx_cur->get_head()==0);
        q38_state=ssm_states_all;
    }""")
    worker = once(worker, "bool neq_supply=false;", "ggml_tensor *q38_state=nullptr;\nbool neq_supply=false;")
    worker = once(once(worker,"i<=2048","i<=16384"),"i<2048","i<16384")
    hook = '        require(fwrite(h,4,width,stdout)==width && !fflush(stdout),"reply");'
    worker = once(worker,hook,"""
        auto *s=q38_state;
        require(s && s->data && s->type==GGML_TYPE_F32 && ggml_is_contiguous(s) &&
                s->ne[1]==1 && ggml_nelements(s)>0 && ggml_nelements(s)<=1048576,"ssm tap");
        uint32_t cells=ggml_nelements(s);
        require(fwrite(&cells,4,1,stdout)==1 && fwrite(s->data,4,cells,stdout)==cells,"state");
"""+hook)
    return graph,worker


def build(out):
    if (out.parent != Path(os.environ["TMPDIR"]).resolve(strict=True) or
            "Scratch" not in out.parts or out.parent.name != "payload" or
            subprocess.check_output(["stat","-f","-c","%T",out.parent]).strip() in (b"tmpfs",b"ramfs")):
        raise ValueError("managed disk scratch required")
    out.mkdir()
    flags = ["g++","-std=c++17","-O2","-DNDEBUG","-DGGML_USE_CPU","-march=amdfam10",
             "-Isrc","-Isrc/models","-Iinclude","-Iggml/include","-Ivendor"]
    objs = []
    graph,worker = sources()
    for name,data in (("graph",graph),("worker",worker)):
        obj=out/(name+".o")
        subprocess.run(flags+["-x","c++","-c","-","-o",obj],input=data.encode(),check=True,
                       cwd=ROOT,env=dict(os.environ,TMPDIR=str(out)))
        objs.append(obj)
    base=ROOT/"build/catcas-cpu/neo"
    libs=[base/"src/libllama.a",*(base/"ggml/src"/("lib"+name+".a") for name in
                                 ("ggml","ggml-cpu","ggml-base"))]
    pins=json.loads((HERE.parent/"receiver/cut_build.json").read_bytes())["artifacts"]
    if any(sha(p.read_bytes())!=pins[p.name] for p in libs):
        raise ValueError("library drift")
    exe=out/"motion"
    subprocess.run(flags+["-static-libstdc++","-static-libgcc","-Wl,--wrap=sqrtf",*objs,*libs,
                          "-ldl","-pthread","-lm","-o",exe],cwd=ROOT,check=True)
    subprocess.run([exe,"--check"],check=True)
    return dict(builder=sha(Path(__file__).read_bytes()),graph=sha(graph.encode()),
                input=sha(worker.encode()),artifacts={p.name:sha(p.read_bytes()) for p in (*objs,*libs,exe)})


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
