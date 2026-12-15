from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

PROTOCOL = "0d92c18755f1aa7f4986cf854aece9c5c5ed38c5848a8412ef6fda114f95c631"
path = Path("bin")/("j-protocol-"+PROTOCOL[:14])
if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=PROTOCOL:
    raise ValueError("protocol")
pr = type(sys)("protocol")
SourceFileLoader("protocol",str(path)).exec_module(pr)
c,f,nn = pr.c,pr.f,pr.nn
w=c.load("v15-wire","dcf1a7a6855e5516330786391f646df8c03d83717bb61d1fb0c0d6a34245124f")
br=c.load("j-bridge","6919bcf1db9f1ba7c07b969df2459c38956a2da2e09d0cc59d22637ad76824cc")
ID="neo-v15-j-20261215"
SELECT="4086385bc0a8c4b5c074b7b08192483d92c2835a3fe90cdde1056fd2e43220f7"


def claim(rig,role):
    path=c.HOME/(ID+"-"+role+".json")
    ticket=(ID+" "+role).encode()
    c.need(not path.exists() and not path.is_symlink(),"consumed")
    rig.svc["durable_write"](path,ticket)
    return path,ticket


def finish(rig,pair,role,start,**d):
    path,ticket=pair
    d.update(id=ID,role=role,seconds=time.monotonic()-start)
    raw=json.dumps(d,separators=(",",":"),allow_nan=False).encode()+b"\n"
    print("sealed",path,rig.svc["publish"](path,raw,ticket),flush=True)


def main(role,controller):
    p,rig,_,_=c.host(controller,"v15-controls",__file__)
    c.need(role=="controls","role")
    start=time.monotonic()
    link=w.Link(c,rig)
    print("registry",link.registry)
    rng=np.random.default_rng(72053)
    x=rng.normal(size=(4,33))
    a=rng.normal(size=(33,16))
    b=rng.normal(size=(16,384))
    y=link.multiply(x,a,b)
    duplicate=link.multiply(x,a,b,0xDEADBEEF)
    off=link.multiply(x,a,b,off=True)
    err=float(abs(y-x@a@b).max())
    c.need(err<1e-4 and np.array_equal(y,duplicate) and not off.any(),"OP57")
    extremes=np.array([[1.,-1.],[1.,1.],[0.,0.]])
    z=link.multiply(extremes,extremes.T,np.eye(3))
    c.need(np.array_equal(z,extremes@extremes.T),"cancellation")
    for raw in [w.header(1,1,1,1),w.header(1,1,1,1)+np.array([1,2,w.BOUND+1],w.U).tobytes()]:
        link.run(57,raw,11,0)
    print("vectors",err)
    base=y.astype(w.F)
    draft=base.copy()
    for j,k in enumerate([0,192,383]):
        draft[j,k]*=-1
    picked,rolled=link.guard(base,draft)
    c.need(np.array_equal(picked,base) and list(rolled)==[True]*3+[False],"rollback")
    v=np.array([[1.,2.,3.],[-3.,-1.,-2.],[1.,-1.,1.],[1.,0.,1.]])
    c.need(link.vote(v).tolist()==[1,-1,0,0],"agreement")
    for mode in ["dup","stale","invalid"]:
        c.need(not link.vote(v,mode).any(),"rejection")
    finish(rig,claim(rig,role),role,start,controller=controller,seed_equal=True,err=err,
           **link.seal(rig,ID,role),**p.accounting(rig))


if __name__=="__main__":
    main(*sys.argv[1:])
