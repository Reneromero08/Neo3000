"""Separate the unknown evaluation permutation and the frozen predictor."""
from hashlib import sha256
from pathlib import Path
import runpy
import secrets
import sys
from types import SimpleNamespace
import numpy as np

CHAIN="57e18ba7e7a258f7f8d178316e1f1694f2ec088383a0e5f79f1bacec1632ff17"
REF="f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"
ROWS=1537


def masks(p,role):
    base=["models","bin/g-ndraw-"+p.DRAW[:14],"relay/neo-guarded-j-20261215-parameters.npz"]
    if role=="mix":
        return base+["relay/neo-janchors-20261215-fit.npz"]
    if role!="decode":
        raise ValueError(role)
    return base+["relay/"+p.ID+"-"+k for k in ("order.npz","trace.npz","chain.json")]


def endpoints(trace):
    j=trace["j"][trace["back"]].reshape(32,224,32)
    answers=j[:,32:].reshape(32,6,4,8,32)[:,:,3]
    return np.concatenate((answers.reshape(-1,32),np.zeros((1,32))))


def main(role,controller,pin):
    f=Path("bin")/("g-nchain-"+CHAIN[:14])
    if f.is_symlink() or sha256(f.read_bytes()).hexdigest()!=CHAIN:
        raise ValueError("worker")
    chain=SimpleNamespace(**runpy.run_path(str(f)))
    r=chain.remote()
    g,src,w,p,c,env,save,receipt,load=r.setup()
    api,rig,driver,a,tr,t,e,d=env
    c.need(api.pin("g-nread",controller).resolve()==Path(__file__).resolve(),"entry")
    deny=masks(p,role)
    a.masked(deny)
    if role=="mix":
        record=receipt("chain",pin)
        c.need(record["controller"]==CHAIN and record["transport"]==chain.REMOTE and
               record["commission"]==chain.PILOT and record["source"]==p.DRAW,"source")
        rows=endpoints(load("trace",record["trace"]))
        c.need(rows.shape==(ROWS,32) and np.isfinite(rows).all(),"rows")
        att=api.Attempt(rig,p.ID+"-mix",controller)
        order=np.random.default_rng(secrets.randbits(256)).permutation(ROWS).astype("<i8")
        att.finish(chain=pin,masked=deny,rows=ROWS,order=save("order",order=order),
                   wire=save("wire",j=rows[order]))
        return
    mixed=receipt("mix",pin)
    c.need(mixed["controller"]==controller and mixed["rows"]==ROWS,"mix")
    weights,fit=driver.frozen(a,tr,t,e)
    driver.check_frozen(a,t,e,weights,fit)
    witness=api.load("g-witness",REF)
    bank=load("wire",mixed["wire"])
    x=bank["j"]
    c.need(set(bank)=={"j"} and x.shape==(ROWS,32) and np.isfinite(x).all(),"anonymous J")
    x.setflags(write=False)
    att=api.Attempt(rig,p.ID+"-decode",controller)
    direct=d.predict(x,weights)
    reverse=d.predict(x[::-1],weights)
    reference=witness.reference(x,weights)
    outputs={}
    errors={}
    for k in ("residual","linear"):
        v=direct[k]
        errors[k]=float(abs(v-reference[k]).max())
        c.need(v.shape==(ROWS,16) and np.isfinite(v).all() and errors[k]<1.e-11 and
               c.digest(v)==c.digest(reverse[k][::-1]),"independent vote")
        outputs[k]=v
    driver.check_frozen(a,t,e,weights,fit)
    att.finish(mix=pin,masked=deny,wire=mixed["wire"],package=a.PACKAGE,fit=a.FIT,
               count=fit["count"],arrays=a.hashes(weights),decoder=a.DECODER,reference=REF,
               errors=errors,reverse=True,rows=ROWS,outputs=save("outputs",**outputs),
               hashes={k:c.digest(v) for k,v in outputs.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
