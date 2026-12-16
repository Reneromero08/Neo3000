"""Single local draw. The target map and the opening stay off CatCAS."""
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[4]/"lab"
NAME="neo-infinity-165-20261215"
N=32


def file(tag):
    return LAB/(NAME+"-"+tag)


def store(p,obj):
    with p.open("x") as f:
        json.dump(obj,f,sort_keys=True,allow_nan=False,indent=2)
        f.write("\n")


def sample(key):
    if len(key)!=32:
        raise ValueError("key")
    rng=np.random.default_rng(int.from_bytes(key,"little"))
    grid=np.indices((4,4)).reshape(2,-1).T.astype(float)
    def unit(a):
        z=a-a.mean(-1,keepdims=True)
        return z/np.linalg.norm(z,axis=-1,keepdims=True)
    def camera(n):
        pts=rng.uniform(-.3,3.3,(n,2,2,2))
        u,v=pts[:,:,0],pts[:,:,1]
        d=v-u
        r=grid-u[:,:,None,:]
        t=np.clip((r*d[:,:,None]).sum(-1)/(d*d).sum(-1)[:,:,None],0,1)
        dist=((r-d[:,:,None]*t[...,None])**2).sum(-1)
        return unit(np.exp(-dist/.38).sum(1))
    def pixels(x):
        return np.rint(x*(1<<24)).astype("<i4")
    base=np.arange(16).reshape(4,4)
    ops=np.stack([np.rot90(base),np.fliplr(base)]).reshape(2,16)
    data=[]
    labels=[]
    for _ in range(N):
        clean=camera(32)
        noisy=unit(clean+.10*unit(rng.standard_normal(clean.shape)))
        endpoints=camera(8)
        action=np.repeat(rng.integers(2,size=4),2)
        order=rng.permutation(32)
        p2=rng.permutation(32)
        query=rng.permutation(8)
        worlds=[]
        for i in range(6):
            rel=np.vstack([noisy[8:24],endpoints,noisy[:8]])
            if i==1:
                rel[8:16]=noisy[16+(np.arange(8)^1)]
            if i==5:
                rel[8:16]=noisy[24]
            perm=np.tile(np.arange(16),(32,1))
            perm[:8]=ops[action^(i==2)]
            perm[8:16]=ops[action^(i!=2)]
            rows=p2 if i==3 else order
            worlds.append(np.column_stack([pixels(rel),perm])[rows])
        data.append(np.concatenate([pixels(clean)[order].ravel(),pixels(noisy)[query].ravel(),
                                    np.argsort(order)[p2],np.array(worlds).ravel()]).astype("<i4"))
        labels.append((endpoints,action,order,p2,query))
    return np.stack(data).tobytes(),labels


def design(key,data):
    return dict(id=NAME,n=N,numpy=np.__version__,key=sha256(key).hexdigest(),
                operands=sha256(data).hexdigest(),sampler=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    key=secrets.token_bytes(32)
    data,_=sample(key)
    for name,b in [("key",key),("draw",data),("owners",secrets.token_bytes(8192*16))]:
        with (Path(sys.argv[1])/name).open("xb") as f:
            f.write(b)
    store(file("design.json"),design(key,data))
