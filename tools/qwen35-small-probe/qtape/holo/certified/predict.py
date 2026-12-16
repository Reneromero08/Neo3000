"""Mix numerical outputs without a fit and predict without observations or trace."""
from hashlib import sha256
from pathlib import Path
import runpy
import secrets
import sys
from types import SimpleNamespace
import numpy as np

RIG="f602f69afd611738450d26254d24da93c85773053be676af6d950a304c03804c"
LIVE="07117346c6af9133f610b23286952e1f4ae0f18373b2eef657a5664ac7994812"
REF="f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"
COUNT=3073


def masks(p,role):
    base=["models","bin/g-certdraw-"+p.DRAW[:14],"relay/neo-guarded-j-20261215-parameters.npz"]
    if role=="mix":
        return base+["relay/neo-janchors-20261215-fit.npz","relay/"+p.ID+"-trace.npz"]
    p.check(role=="decode","role")
    return base+["relay/"+p.ID+"-"+k for k in ("order.npz","trace.npz","chain.json","taps.npz")]


def main(role,controller,pin):
    f=Path("bin")/("g-certrig-"+RIG[:14])
    if f.is_symlink() or sha256(f.read_bytes()).hexdigest()!=RIG:
        raise ValueError("binding")
    s=SimpleNamespace(**runpy.run_path(str(f))).context()
    p=s.p
    p.check(s.api.pin("g-certread",controller).resolve()==Path(__file__).resolve(),"entry")
    deny=masks(p,role)
    s.a.masked(deny)
    if role=="mix":
        r=s.load("chain",pin)
        p.check(r["controller"]==LIVE and r["transport"]==RIG and r["source"]==p.DRAW,"source")
        z=s.arrays("taps",r["taps"])
        x=z["terminal"]
        p.check(x.shape==(384,8,32) and np.isfinite(x).all() and
                not x[z["status"][2::3]!=0].any(),"terminal")
        x=np.vstack((x.reshape(-1,32),np.zeros((1,32))))
        att=s.api.Attempt(s.rig,p.ID+"-mix",controller)
        shuffle=np.random.default_rng(secrets.randbits(256)).permutation(COUNT).astype("<i8")
        att.finish(chain=pin,masked=deny,rows=COUNT,order=s.save("order",order=shuffle),
                   wire=s.save("wire",j=x[shuffle]))
        return
    mixed=s.load("mix",pin)
    p.check(mixed["controller"]==controller and mixed["rows"]==COUNT,"mix")
    weights,fit=s.driver.frozen(s.a,s.tr,s.t,s.e)
    s.driver.check_frozen(s.a,s.t,s.e,weights,fit)
    other=s.api.load("g-witness",REF)
    bank=s.arrays("wire",mixed["wire"])
    x=bank["j"]
    p.check(set(bank)=={"j"} and x.shape==(COUNT,32) and np.isfinite(x).all(),"wire")
    x.setflags(write=False)
    att=s.api.Attempt(s.rig,p.ID+"-decode",controller)
    z=s.d.predict(x,weights)
    rev=s.d.predict(x[::-1],weights)
    witness=other.reference(x,weights)
    out={}
    errors={}
    for k in ("residual","linear"):
        v=z[k]
        errors[k]=float(abs(v-witness[k]).max())
        p.check(v.shape==(COUNT,16) and np.isfinite(v).all() and errors[k]<1.e-11 and
                s.c.digest(v)==s.c.digest(rev[k][::-1]),"decoded")
        out[k]=v
    s.driver.check_frozen(s.a,s.t,s.e,weights,fit)
    att.finish(mix=pin,masked=deny,wire=mixed["wire"],fit=s.a.FIT,package=s.a.PACKAGE,
               count=fit["count"],arrays=s.a.hashes(weights),decoder=s.a.DECODER,reference=REF,
               errors=errors,reverse=True,rows=COUNT,outputs=s.save("outputs",**out),
               hashes={k:s.c.digest(v) for k,v in out.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
