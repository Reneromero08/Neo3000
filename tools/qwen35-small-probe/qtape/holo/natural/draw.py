"""Local custody for the one-use NEO infinity OP164 draw."""
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sys
import numpy as np

NAME="neo-infinity-164-20261215"
N=48
HERE=Path(__file__).resolve().parent
LAB=HERE.parents[4]/"lab"


def file(tag):
    return LAB/(NAME+"-"+tag)


def sha(b):
    return sha256(b).hexdigest()


def store(p,d):
    with p.open("x") as f:
        json.dump(d,f,allow_nan=False,sort_keys=True,indent=2)
        f.write("\n")


def sample(key):
    """Fresh two-stroke images on a 4x4 camera. Never condition on embedding or score."""
    if len(key)!=32:
        raise ValueError("key")
    rng=np.random.default_rng(int.from_bytes(key,"little"))
    grid=np.indices((4,4)).reshape(2,-1).T.astype(float)
    def unit(x):
        y=x-x.mean(-1,keepdims=True)
        return y/np.linalg.norm(y,axis=-1,keepdims=True)
    def camera(count):
        points=rng.uniform(-.3,3.3,(count,2,2,2))
        u,v=points[:,:,0],points[:,:,1]
        d=v-u
        s=grid-u[:,:,None,:]
        a=np.clip((s*d[:,:,None]).sum(-1)/(d*d).sum(-1)[:,:,None],0,1)
        dist=((s-d[:,:,None]*a[...,None])**2).sum(-1)
        return unit(np.exp(-dist/.38).sum(1))
    clean=camera(N*32)
    noise=unit(rng.standard_normal(clean.shape))
    perturbed=unit(clean+.10*noise)
    items=camera(N*24).reshape(N,8,3,16)
    values=np.stack((items[:,:,0],-items[:,:,0],items[:,:,1],items[:,:,2]),axis=2)
    flips=rng.integers(2,size=(N,16),dtype=np.int64)
    take=np.arange(32)[None,:]^np.repeat(flips,2,axis=1)
    values=values.reshape(N,32,16)[np.arange(N)[:,None],take]
    x=np.stack([clean.reshape(N,32,16),perturbed.reshape(N,32,16),values],axis=1)
    if not np.isfinite(x).all() or abs(np.linalg.norm(x,axis=-1)-1).max()>1.e-12:
        raise ValueError("camera")
    order=rng.permutation(N*96)
    return (x.reshape(-1,16)[order].astype("<f8").tobytes(),
            np.argsort(order).astype("<u4").tobytes(),
            flips.astype("u1").tobytes()),x


def design(key,blobs):
    return dict(id=NAME,n=N,numpy=np.__version__,key=sha(key),sampler=sha(Path(__file__).read_bytes()),
                streams={k:sha(v) for k,v in zip(("images","layout","labels"),blobs,strict=True)})


if __name__=="__main__":
    key=secrets.token_bytes(32)
    blobs,_=sample(key)
    for k,b in zip(("opening","images","layout"),(key,*blobs[:2]),strict=True):
        with (Path(sys.argv[1])/k).open("xb") as f:
            f.write(b)
    store(file("design.json"),design(key,blobs))
