"""Diagnostic only. Use stored hidden states to isolate joint quantization drift."""
import hashlib
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import sys
import numpy as np

CAP="162771c84938cce90f8e0b445310322d489a03cb50846c1c7f9b6defb2ba91b2"
Q="aeddfa51c425a7f26b3d6d8345684bb7fef1f43a119338b6c34f145e805e7a2b"
DEC="7a14aacbf994872ad19936944577f33a3d252413586ecbf9d695cc8ad6e8311a"


def independent_rows(w,z,p):
    a,ea=w.fixed(p["basis"].T)
    b,eb=w.fixed(p["emit"].T)
    out=[]
    for row in z:
        u,ex=w.fixed(row)
        hidden,s=w.collapse(u,a)
        y,t=w.collapse(hidden,b)
        out.append(np.ldexp(y.astype(float),ex+ea+eb+s+t))
    return np.stack(out)


def main(role,controller):
    f=Path("bin")/("g-motioncap-"+CAP[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=CAP:
        raise ValueError("capture")
    c=SimpleNamespace(**runpy.run_path(str(f)))
    api,rig,run,a,tr,t,e,d=c.boot()
    c.need(role=="row" and api.pin("g-motionrow",controller).resolve()==Path(__file__).resolve(),"entry")
    a.masked(["models","bin/g-motionx-"+c.SOURCE[:14],"bin/g-mpnet-"+a.MP[:14]])
    att=api.Attempt(rig,c.ID+"-row",controller)
    q=json.loads(t.read(e,c.ROOT/(c.ID+"-qwen.json"),Q))
    dec=json.loads(t.read(e,c.ROOT/(c.ID+"-decode.json"),DEC))
    h=t.arrays(e,c.ID+"-native",q["native"])["hidden"]
    old=t.arrays(e,c.ID+"-predictions",dec["predictions"])
    rig.room()
    for u in h:
        c.compact(u)
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    c.need(info["parameters"]==q["frame"],"calibration")
    weights,r=run.frozen(a,tr,t,e)
    z=e.center(h.reshape(-1,1024),p)
    w=rig.session.w
    batch=e.project(w,z,p)
    c.need(c.digest(batch)==q["wire_bytes"]==c.digest(old["q_j"]),"original wire")
    exponents=np.array([w.fixed(block)[1] for block in z.reshape(-1,8,1024)]).reshape(120,5)
    rows=np.flatnonzero((exponents!=exponents[:,:1]).any(1)).tolist()
    j=independent_rows(w,z,p)
    dense=z.astype(float)@p["basis"]@p["emit"]
    y=d.predict(j,weights)
    bank={k:v.reshape(120,5,8,-1) for k,v in
          (("q_j",j),("q_residual",y["residual"]),("q_linear",y["linear"]))}
    for v in bank.values():
        for u in v:
            c.compact(u)
    run.check_frozen(a,t,e,weights,r)
    att.finish(capture=Q,decode=DEC,package=a.PACKAGE,arrays=a.hashes(weights),
               histories=rows,exponents=exponents[rows].tolist(),wire=c.digest(batch),
               predictions=c.store(api,rig,"rowwise",**bank),
               errors={k:float(abs(old[k]-v).max()) for k,v in bank.items()},
               dense=rig.session.errors(j,dense))


if __name__=="__main__":
    main(*sys.argv[1:])
