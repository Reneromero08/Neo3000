"""Isolated trace readout, followed by a separately masked replay process."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

CAPTURE="59126955b19a58d5965f9fdf1f019dc426c3cc021e9947236326b47db71c5908"
WITNESS="d65e58bd1a93188dfa9d73e354d56d905884750327789d4c4a5cde5cbeb6713b"


def load(name,seal):
    path=Path("bin")/("g-"+name+"-"+seal[:14])
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=seal:
        raise ValueError("source")
    return SimpleNamespace(**runpy.run_path(str(path)))


def main(role,controller,*pins):
    tc=load("tracecontact",CAPTURE)
    rx=tc.receiver()
    u=rx.contact()
    b=u.engine()
    c=b.capture()
    api,rig,driver,a,tr,t,e,d=c.boot()
    c.need(api.pin("g-traceread",controller).resolve()==Path(__file__).resolve(),"entry")
    name=tc.NAME
    source="bin/g-tracex-"+tc.SOURCE[:14]

    def bank(k,h):
        return t.arrays(e,name+"-"+k,h)

    def rec(k,h):
        return json.loads(t.read(e,Path("relay")/(name+"-"+k+".json"),h))

    if role=="decode":
        wire,=pins
        deny=rx.masks(name,tc.SOURCE,b.WORKER)
        deny[-2]=source
        a.masked(deny)
        p,fit=driver.frozen(a,tr,t,e)
        driver.check_frozen(a,t,e,p,fit)
        ref=api.load("g-witness",rx.REFERENCE)
        att=api.Attempt(rig,name+"-decode",controller)
        msgs=bank("wire",wire)
        c.need(set(msgs)=={"j","dense"},"messages")
        out={}; errors={}; parity={}
        for k,x in msgs.items():
            c.need(x.shape==(1728,32) and np.isfinite(x).all(),"rows")
            rig.room()
            x.setflags(write=False)
            y=d.predict(x,p)
            alternative=ref.reference(x,p)
            other=d.predict(x[::-1],p)
            for head in ("residual","linear"):
                tag=k+"_"+head
                errors[tag]=float(abs(y[head]-alternative[head]).max())
                parity[tag]=c.digest(y[head])==c.digest(other[head][::-1])
                c.need(errors[tag]<1e-11 and parity[tag],"frozen")
                out[tag]=y[head]
        driver.check_frozen(a,t,e,p,fit)
        att.finish(wire=wire,package=a.PACKAGE,fit=a.FIT,count=fit["count"],arrays=a.hashes(p),
                   decoder=a.DECODER,reference=rx.REFERENCE,errors=errors,parity=parity,masked=deny,
                   rows=1728,predictions=u.store(api,rig,name+"-outputs",**out),
                   hashes={k:c.digest(v) for k,v in out.items()})
        return

    c.need(role=="audit","role")
    native,decoder=pins
    a.masked(["models",a.MASK[0],source])
    w=load("recallaudit",WITNESS)
    n,r=rec("native",native),rec("decode",decoder)
    c.need(r["controller"]==controller and n["controller"]==CAPTURE and r["package"]==a.PACKAGE
           and r["wire"]==n["wire"],"provenance")
    att=api.Attempt(rig,name+"-audit",controller)
    y=bank("hidden",n["hidden"])["y"]
    order=bank("order",n["order"])["order"]
    wire=bank("wire",n["wire"])
    c.need(y.shape==(1728,1024) and np.array_equal(np.sort(order),np.arange(1728)),"shape")
    for values,entry in zip(y.reshape(192,3,3,1024),n["history"],strict=True):
        for actual,saved in zip(values,entry["terminal"],strict=True):
            c.need([c.digest(v) for v in actual]==[s[1] for s in saved],"cache")
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    c.need(info["parameters"]==n["frame"],"J")
    rig.room()
    j,dense=w.replay(y[order],p)
    c.need(c.digest(j)==n["j"]==c.digest(wire["j"]) and
           c.digest(dense)==n["dense"]==c.digest(wire["dense"]),"replay")
    att.finish(native=native,decoder=decoder,terminals=1728,coordinates=j.size,
               exact_macs=len(y)*(1024*32+32*32),j=c.digest(j),dense=c.digest(dense))


if __name__=="__main__":
    main(*sys.argv[1:])
