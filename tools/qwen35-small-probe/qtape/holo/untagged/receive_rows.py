"""No receiver in the shuffle service. No labels, source material or layout in the receiver."""
from hashlib import sha256
from pathlib import Path
import runpy
import secrets
import sys
from types import SimpleNamespace
import numpy as np

MEM="153bd60c8961732e7bfc75296e53941c88d84ae741c6050c729d830ebb7b9c2d"
REF="f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"
LAYOUT={"single":(128,8),"first":(128,2,4,5,2),"second":(128,2,4,5,2),
        "tail":(4,2,6,5,2),"native":(8,2,4,2),"off":(1,)}
ROWS=sum(int(np.prod(v)) for v in LAYOUT.values())


def masks(name,source,schedule,role):
    blocked=["models","bin/g-uimage-"+source[:14],"bin/g-usched-"+schedule[:14],
             "relay/neo-guarded-j-20261215-parameters.npz","relay/"+name+"-vectors.npz"]
    if role=="mix":
        blocked+=["relay/neo-janchors-20261215-fit.npz"]
    elif role=="decode":
        blocked+=["relay/"+name+"-"+f+".npz" for f in ("taps","values","order","parity")]
        blocked+=["relay/"+name+"-"+r+".json" for r in ("tape","encode","native")]
    else:
        raise ValueError("role")
    return blocked


def arrange(s,values,taps,parity):
    allrows=dict(single=values,native=parity,off=np.zeros((1,32)))
    for k in ("first","second","tail"):
        allrows[k]=s.decode(taps[k])
    if any(allrows[k].shape!=shape+(32,) for k,shape in LAYOUT.items()):
        raise ValueError("shape")
    return np.concatenate([allrows[k].reshape(-1,32) for k in LAYOUT])


def main(role,controller,*pins):
    path=Path("bin")/("g-umem-"+MEM[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=MEM:
        raise ValueError("parent")
    src=runpy.run_path(str(path))["inputs"]()
    u,n,c,env,s,save,receipt=src.setup()
    api,rig,driver,a,tr,t,e,d=env
    c.need(api.pin("g-uread",controller).resolve()==Path(__file__).resolve(),"role")
    blocked=masks(n.NAME,src.X,src.SCHEDULE,role)
    a.masked(blocked)
    def bank(k,h):
        return t.arrays(e,n.NAME+"-"+k,h)
    if role=="mix":
        encoded,measured,observed=pins
        z=receipt("encode",encoded)
        g=receipt("tape",measured)
        h=receipt("native",observed)
        c.need(g["controller"]==h["controller"]==MEM and g["encode"]==h["encode"]==encoded and
               g["module"]==u.GUEST and h["worker"]==n.WORKER,"lineage")
        att=api.Attempt(rig,n.NAME+"-mix",controller)
        data=arrange(s,bank("values",z["values"])["j"],bank("taps",g["taps"]),bank("parity",h["parity"])["out"])
        c.need(data.shape==(ROWS,32) and np.isfinite(data).all(),"rows")
        order=np.random.default_rng(secrets.randbits(256)).permutation(ROWS).astype("<i8")
        att.finish(masked=blocked,encode=encoded,tape=measured,native=observed,
                   order=save("order",order=order),wire=save("wire",j=data[order]))
        return
    mixed,=pins
    msg=receipt("mix",mixed)
    c.need(msg["controller"]==controller,"mix")
    p,fit=driver.frozen(a,tr,t,e)
    driver.check_frozen(a,t,e,p,fit)
    ref=api.load("g-witness",REF)
    att=api.Attempt(rig,n.NAME+"-decode",controller)
    z=bank("wire",msg["wire"])
    x=z["j"]
    c.need(set(z)=={"j"} and x.shape==(ROWS,32) and np.isfinite(x).all(),"wire")
    x.setflags(write=False)
    alt=ref.reference(x,p)
    y=d.predict(x,p)
    reverse=d.predict(x[::-1],p)
    out={}
    errors={}
    for head in ("linear","residual"):
        v=y[head]
        errors[head]=float(abs(v-alt[head]).max())
        c.need(v.shape==(ROWS,16) and np.isfinite(v).all() and errors[head]<1e-11 and
               c.digest(v)==c.digest(reverse[head][::-1]),"readout")
        out[head]=v
    driver.check_frozen(a,t,e,p,fit)
    att.finish(masked=blocked,mix=mixed,wire=msg["wire"],package=a.PACKAGE,fit=a.FIT,
               count=fit["count"],arrays=a.hashes(p),decoder=a.DECODER,reference=REF,
               errors=errors,reverse=True,rows=len(x),outputs=save("outputs",**out),
               hashes={k:c.digest(v) for k,v in out.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
