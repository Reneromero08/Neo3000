"""Replay all message products on CPU using independently scaled integer arrays."""
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys
import numpy as np

RX="97367067e47064f40fc8432cb79444be3d15e0f309f582aa30f4993686d478dc"


def cast(x,rowwise):
    x=x.astype(float)
    peak=np.max(abs(x),axis=1) if rowwise else [np.max(abs(x))]
    shifts=np.asarray([math.frexp(float(p))[1]-26 for p in peak],dtype=np.int64)[:,None]
    z=np.rint(x/np.exp2(shifts)).astype(np.int64)
    if abs(z).max()>2**26:
        raise ValueError("scaling")
    return z,shifts


def product(x,w):
    if x.shape[1]>1024 or max(abs(x).max(),abs(w).max())>2**26:
        raise ValueError("int64 budget")
    v=x@w
    ex=np.array([max(0,(int(m)-1).bit_length()-26) for m in abs(v).max(1)])[:,None]
    step=2**ex
    q,r=np.divmod(abs(v),step)
    return np.sign(v)*(q+(2*r>=step)),ex


def replay(h,p):
    z=(h.astype(float)-p["center"]).astype("<f4")
    x,ex=cast(z,True)
    a,ea=cast(p["basis"],False)
    b,eb=cast(p["emit"],False)
    y,sy=product(x,a)
    r,sr=product(y,b)
    return np.ldexp(r.astype(float),ex+ea+eb+sy+sr),z.astype(float)@p["basis"]@p["emit"]


def main(role,controller,native,decoder):
    path=Path("bin")/("g-recallrx-"+RX[:14])
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=RX:
        raise ValueError("receiver pin")
    u=runpy.run_path(str(path))["contact"]()
    b=u.engine()
    c=b.capture()
    api,rig,driver,a,tr,t,e,d=c.boot()
    c.need(role=="audit" and api.pin("g-recallaudit",controller).resolve()==Path(__file__).resolve(),"entry")
    a.masked(["models",a.MASK[0],"bin/g-recallx-"+u.INPUTS[:14]])
    def receipt(name,h):
        return json.loads(t.read(e,Path("relay")/(b.NAME+"-"+name+".json"),h))
    def bank(name,h):
        return t.arrays(e,b.NAME+"-"+name,h)
    att=api.Attempt(rig,b.NAME+"-audit",controller)
    n=receipt("native",native)
    r=receipt("decode",decoder)
    c.need(r["controller"]==RX and n["wire"]==r["wire"] and r["package"]==a.PACKAGE,"lineage")
    y=bank("hidden",n["hidden"])["y"]
    layout=bank("order",n["order"])["order"]
    wire=bank("wire",n["wire"])
    c.need(y.shape==(4608,1024) and np.array_equal(np.sort(layout),np.arange(4608)),"order")
    for values,entry in zip(y.reshape(256,18,1024),n["history"],strict=True):
        hidden=values[6:].reshape(6,2,1024)
        for pair,ref in zip(hidden,entry["terminal"],strict=True):
            c.need([c.digest(z) for z in pair]==[v[1] for v in ref],"terminal provenance")
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    c.need(info["parameters"]==n["frame"],"J frame")
    rig.room()
    wire_words,dense=replay(y[layout],p)
    c.need(c.digest(wire_words)==n["j"]==c.digest(wire["j"]) and
           c.digest(dense)==n["dense"]==c.digest(wire["dense"]),"reproject")
    att.finish(native=native,decoder=decoder,terminals=3072,coordinates=wire_words.size,
               exact_macs=len(y)*(1024*32+32*32),j=c.digest(wire_words),dense=c.digest(dense))


if __name__=="__main__":
    main(*sys.argv[1:])
