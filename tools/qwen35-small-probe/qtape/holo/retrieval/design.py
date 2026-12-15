"""Local custodian. Neither dataset indices nor scoring labels leave here."""
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import secrets
import sys
import numpy as np

NAME="neo-q38-recall-20261215"
DATA="09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"
LAB=Path(__file__).resolve().parents[5]/"lab"


def path(tag):
    return LAB/(NAME+"-"+tag)


def sha(b):
    return sha256(b).hexdigest()


def write(p,x):
    with p.open("x") as f:
        json.dump(x,f,sort_keys=True,allow_nan=False,indent=2)
        f.write("\n")


def unit(x):
    n=np.linalg.norm(x,axis=-1,keepdims=True)
    if np.min(n)<1e-9 or not np.isfinite(n).all():
        raise ValueError("degenerate")
    return x/n


def digit(x):
    a=x.reshape(4,2,4,2).astype(float).mean((1,3)).ravel()
    return unit(a-a.mean())


def sample(key,raw):
    if len(key)!=32 or sha(raw)!=DATA:
        raise ValueError("inputs")
    rng=np.random.default_rng(int.from_bytes(key,"little"))
    records=np.loadtxt(io.BytesIO(gzip.decompress(raw)),delimiter=",",dtype=np.uint8)
    if records.shape!=(1797,65):
        raise ValueError("dataset")
    pool=rng.permutation(len(records)).tolist()
    entries=[]
    for frame in range(128):
        i=pool.pop()
        x=digit(records[i,:64])
        if frame<64:
            j=i
            y=-x
        else:
            j=pool.pop()
            while records[i,-1]==records[j,-1]:
                j=pool.pop()
            y=digit(records[j,:64])
        # Randomly choose which physical assignment is delivered first per condition.
        d=unit(x-y)
        keys=np.linalg.qr(rng.normal(size=(16,3)))[0].T*rng.choice([-1.,1.],(3,1))
        basis=np.linalg.qr(np.column_stack((d,rng.normal(size=(16,4)))))[0].T
        u,v,b,c,e=basis*rng.choice([-1.,1.],(5,1))
        for wash,direction in enumerate((u,v)):
            suffix=.8*np.stack((b,c,e))+.6*direction
            flip=int(rng.integers(2))
            order=rng.permutation(3)
            # Each row holds two seven-position histories and three anonymous probes.
            pair=np.stack([np.vstack((keys[0],a,keys[1],b0,suffix)) for a,b0 in [(x,y),(y,x)]])
            obs=np.vstack([pair[[flip,1-flip]].reshape(14,16),keys[order]])
            entries.append((obs,[frame,wash,i,j,flip,*np.argsort(order).tolist()]))
    rng.shuffle(entries)
    obs,tags=zip(*entries)
    return np.array(obs,"<f8"),np.array(tags,int),records


def verify(z,t,records):
    if z.shape!=(256,17,16) or t.shape!=(256,8) or not np.isfinite(z).all():
        raise ValueError("shape")
    if not np.allclose(np.linalg.norm(z,axis=-1),1,atol=2e-14,rtol=0):
        raise ValueError("unit")
    if set(t[:,0]*2+t[:,1])!=set(range(256)) or len(set(t[:,2:4].ravel()))!=192:
        raise ValueError("independence")
    for a,(frame,w,i,j,flip,q0,q1,neutral) in zip(z,t,strict=True):
        pair=a[:14].reshape(2,7,16)
        x=digit(records[i,:64])
        y=-x if i==j else digit(records[j,:64])
        if (i==j)!=(frame<64) or (i!=j and records[i,-1]==records[j,-1]):
            raise ValueError("image classes")
        if (not np.array_equal(a[[14+q0,14+q1]],a[[0,2]]) or
            not np.array_equal(pair[flip,[1,3]],[x,y]) or
            not np.array_equal(pair[0],pair[1,[0,3,2,1,4,5,6]]) or
            not np.allclose(a[14:]@a[14:].T,np.eye(3),rtol=0,atol=2e-14) or
            not np.allclose(abs(a[4:7]@unit(x-y)),.6*(1-w),atol=2e-14,rtol=0)):
            raise ValueError("pair integrity")


if __name__=="__main__":
    raw=Path(sys.argv[1]).read_bytes()
    root=Path(sys.argv[2])
    key=secrets.token_bytes(32)
    x,t,records=sample(key,raw)
    verify(x,t,records)
    for k,b in (("key",key),("observations",x.tobytes())):
        with (root/k).open("xb") as f:
            f.write(b)
    write(path("design.json"),dict(name=NAME,key=sha(key),inputs=sha(x.tobytes()),dataset=DATA,
          labels=sha(t.astype("<i8").tobytes()),design=sha(Path(__file__).read_bytes()),
          numpy=np.__version__,shape=x.shape))
