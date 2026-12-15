"""The receiver service never gets the permutation, queries or native bank."""
import hashlib
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

CONTACT="0d1b0a8fdcc16dd5afdcb260667d6e869d85e707cde1df4e5d00df2e8eb8e606"
REFERENCE="f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"


def contact():
    p=Path("bin")/("g-recallcontact-"+CONTACT[:14])
    if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=CONTACT:
        raise ValueError("contact")
    return SimpleNamespace(**runpy.run_path(str(p)))


def masks(name,source,worker):
    return ["models","relay/neo-guarded-j-20261215-parameters.npz","relay/"+name+"-native.json",
            "relay/"+name+"-hidden.npz","relay/"+name+"-order.npz","bin/g-recallx-"+source[:14],
            "bin/g-recover-"+worker[:14]]


def main(mode,controller,wire):
    u=contact()
    b=u.engine()
    c=b.capture()
    api,rig,driver,a,tr,t,e,d=c.boot()
    c.need(mode=="decode" and api.pin("g-recallrx",controller).resolve()==Path(__file__).resolve(),"entry")
    hidden=masks(b.NAME,u.INPUTS,b.WORKER)
    a.masked(hidden)
    p,fit=driver.frozen(a,tr,t,e)
    driver.check_frozen(a,t,e,p,fit)
    ref=api.load("g-witness",REFERENCE)
    att=api.Attempt(rig,b.NAME+"-decode",controller)
    messages=t.arrays(e,b.NAME+"-wire",wire)
    c.need(set(messages)=={"j","dense"},"wire")
    out={}; errors={}; parity={}
    for k,x in messages.items():
        c.need(x.shape==(4608,32) and np.isfinite(x).all(),"dimensions")
        rig.room()
        x.setflags(write=False)
        y=d.predict(x,p)
        second=ref.reference(x,p)
        # No order, mixing or history dependence across messages.
        other=d.predict(x[::-1],p)
        for head in ("linear","residual"):
            key=k+"_"+head
            errors[key]=float(abs(y[head]-second[head]).max())
            parity[key]=c.digest(y[head])==c.digest(other[head][::-1])
            c.need(errors[key]<1e-11 and parity[key],"readout")
            out[key]=y[head]
    driver.check_frozen(a,t,e,p,fit)
    att.finish(wire=wire,package=a.PACKAGE,fit=a.FIT,count=fit["count"],arrays=a.hashes(p),
               decoder=a.DECODER,reference=REFERENCE,errors=errors,parity=parity,masked=hidden,
               rows=4608,predictions=u.store(api,rig,b.NAME+"-outputs",**out),
               hashes={k:c.digest(v) for k,v in out.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
