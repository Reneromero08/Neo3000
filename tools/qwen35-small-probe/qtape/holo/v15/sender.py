from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

SESSION="9ad8da91539f05fa109aeb3a7cdec75d2e7ad4e808f237339e49dd4c5f7ed20b"
src=Path("bin")/("v15-session-"+SESSION[:14])
if src.is_symlink() or hashlib.sha256(src.read_bytes()).hexdigest()!=SESSION:
    raise ValueError("session")
s=type(sys)("session")
SourceFileLoader("session",str(src)).exec_module(s)
c,w,f,br,nn=s.c,s.w,s.f,s.br,s.nn
INPUT="0c9b914a0ed2c5ef9c2d9d24198dc0493dbfa35a49612c14e7633a9e30d8c3d1"


def main(role,controller):
    p,rig,_,_=c.host(controller,"v15-sender",__file__)
    c.need(role=="sender","role")
    start=time.monotonic()
    link=w.Link(c,rig)
    x,cams,views,maps,fa,k=s.calibration(p,rig)
    prior=s.pr.record("entry-receiver","173650196c3ebfa3ce4f88fb45d2e237d83d0048bd45b1a3427c3d5139010de1")
    hashes=[c.digest(m) for m in maps]
    c.need(hashes==prior["maps"],"map drift")
    g=np.asarray(json.loads(c.pin("v15-source",INPUT).read_bytes()))
    c.need(g.shape==(128,16) and np.isfinite(g).all(),"subjects")
    probes=s.pr.record("cal",s.pr.CAL)["capture"]["probes"]
    rig.worker=str(c.pin("j-taps",c.TAP))
    ticket=s.claim(rig,role)
    rig.open_archive()
    y,capture=c.extract(rig,g,probes,None)
    centered=(y[:,k].astype(float)-fa.center).astype("<f4")
    first,second=fa.basis[:32].T,maps[0]/fa.radius(32)
    out=s.batches(link,centered,first,second)
    print("A emitted",c.digest(out))
    again=s.batches(link,centered,first,second,0xDEADBEEF)
    off=s.batches(link,centered,first,second,17,True)
    oracle=fa.project(y[:,k])[:,:32]/fa.radius(32)@maps[0]
    diag=s.errors(out,oracle)
    c.need(not off.any() and np.array_equal(out,again) and diag["max"]<2e-5
           and len(np.unique(out,axis=0))==128,"J emission")
    stats=rig.close()
    stats.pop("guest")
    c.need(not stats.pop("boots"),"foreign boots")
    s.finish(rig,ticket,role,start,controller=controller,source=INPUT,maps=hashes,
             capture=capture,centered=c.digest(centered),dense=c.digest(oracle),error=diag,
             shared=out.tolist(),off=off.tolist(),repeat=c.digest(again),
             **link.seal(rig,s.ID,role),**stats)


if __name__=="__main__":
    main(*sys.argv[1:])
