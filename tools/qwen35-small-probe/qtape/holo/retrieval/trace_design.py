"""Disjoint blind test of matched identity through a neutral recipient."""
import gzip
import io
import json
from pathlib import Path
import secrets
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import design as old

NAME="neo-q38-trace-20261215"
N=96


def file(k):
    return old.LAB/(NAME+"-"+k)


def build(key,raw,prior):
    if len(key)!=32 or old.sha(raw)!=old.DATA:
        raise ValueError("material")
    _,past,rows=old.sample(prior,raw)
    seen=np.unique(past[:,2:4])
    rng=np.random.default_rng(int.from_bytes(key,"little"))
    choices=rng.choice(np.setdiff1d(np.arange(len(rows)),seen),N,replace=False)
    entries=[]
    for i,img in enumerate(choices):
        x=old.digit(rows[img,:64])
        basis=np.linalg.qr(np.column_stack([x,rng.normal(size=(16,4))]))[0].T
        u,v,b,c,e=basis*rng.choice([-1.,1.],(5,1))
        keys=np.linalg.qr(rng.normal(size=(16,3)))[0].T*rng.choice([-1.,1.],(3,1))
        a,d=keys[:2]
        probes=keys[rng.permutation(3)]
        for wash,direction in enumerate((u,v)):
            suffix=.8*np.stack((b,c,e))+.6*direction
            # No source image in recipient writes. The recipient is identical for either order.
            y,z=old.unit(rng.normal(size=(2,16)))
            flip=int(rng.integers(2))
            h=x*(-1 if flip else 1)
            obs=np.vstack([a,y,d,z,suffix,a,h,d,-h,suffix,a,-h,d,h,suffix,probes])
            entries.append((obs,[i,wash,int(img),flip]))
    rng.shuffle(entries)
    x,t=zip(*entries)
    return np.array(x,"<f8"),np.array(t,"<i8")


def validate(x,t):
    if (x.shape!=(2*N,24,16) or len(set(t[:,2]))!=N or set(t[:,0]*2+t[:,1])!=set(range(2*N))
        or not np.allclose(np.linalg.norm(x,axis=-1),1,rtol=0,atol=2e-14)):
        raise ValueError("frames")
    for item,(_,wash,_,flip) in zip(x,t,strict=True):
        p=item[:21].reshape(3,7,16)
        if (not np.all(p[:,[0,2,4,5,6]]==p[:1,[0,2,4,5,6]]) or
            not np.array_equal(p[1,[1,3]],-p[2,[1,3]]) or not np.array_equal(p[1,1],-p[1,3])
            or not np.allclose(abs(p[0,4:]@p[1,1]),.6*(1-wash),rtol=0,atol=2e-14)):
            raise ValueError("pair")


if __name__=="__main__":
    key=secrets.token_bytes(32)
    prior=bytes.fromhex(json.loads(old.path("opening.json").read_bytes())["key"])
    x,t=build(key,Path(sys.argv[1]).read_bytes(),prior)
    validate(x,t)
    for k,b in (("tracekey",key),("tracex",x.tobytes())):
        with (Path(sys.argv[2])/k).open("xb") as f:
            f.write(b)
    old.write(file("design.json"),dict(key=old.sha(key),source=old.sha(x.tobytes()),
              labels=old.sha(t.tobytes()),design=old.sha(Path(__file__).read_bytes())))
