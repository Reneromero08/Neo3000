"""Custodian for a disjoint crossed path. No labels supplied to CatCAS."""
from pathlib import Path
import sys
import secrets
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import LAB,sha,write

NAME="neo-q38-cross-20261215"


def design(key):
    rng=np.random.default_rng(int.from_bytes(key,"little"))
    pairs=[]
    for i in range(24):
        q,r=np.linalg.qr(rng.normal(size=(16,3)))
        x,u,v=(q*np.sign(np.diag(r))).T
        for a,p in enumerate([u,v]):
            for b,f in enumerate([u,v]):
                s=(np.arange(8)-3)[:,None]*.2
                y=x*np.cos(s)+np.where(s<0,p,f)*np.sin(s)
                z=np.tile(y,(3,1,1))
                flip=int(rng.choice([-1,1]))
                z[1:,3]=x*np.cos(.12)+flip*np.stack([u,-u])*np.sin(.12)
                pairs.append((z,(i,a,b,flip)))
    order=rng.permutation(96)
    return tuple(np.stack([pairs[j][k] for j in order]) for k in (0,1))


if __name__=="__main__":
    root=Path(sys.argv[1])
    key=secrets.token_bytes(32)
    x,_=design(key)
    with (root/"crosskey").open("xb") as f:
        f.write(key)
    with (root/"crossx").open("xb") as f:
        f.write(x.tobytes())
    write(LAB/(NAME+"-design.json"),dict(secret=sha(key),source=sha(x.tobytes()),
          design=sha(Path(__file__).read_bytes()),rows=len(x)))
