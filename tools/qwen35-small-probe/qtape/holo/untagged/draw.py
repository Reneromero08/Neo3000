"""Private challenge custodian. Only the two numeric streams are staged on CatCAS."""
from pathlib import Path
import json
import secrets
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"address"))
import material as prior

ID="neo-q38-untagged-20261215"
N=128
old=prior.old
sha=old.sha


def file(k):
    return old.LAB/(ID+"-"+k)


def sample(key,raw):
    if len(key)!=32 or sha(raw)!=old.DATA:
        raise ValueError("source")
    records,seen=prior.excluded(raw)
    last=bytes.fromhex(json.loads(prior.file("opening.json").read_bytes())["key"])
    _,recent=prior.build(last,raw)
    seen.update(recent[:,1:4].ravel())
    if len(seen)!=768:
        raise ValueError("exclusions")
    rng=np.random.default_rng(int.from_bytes(key,"little"))
    pool=list(rng.permutation(np.setdiff1d(np.arange(len(records)),list(seen))))
    rows=[]
    for frame in range(N):
        ids=[int(pool.pop())]
        for j in range(1,8):
            if j==1 and frame<N//2:
                ids.append(ids[0])
            else:
                previous={records[i,-1] for i in ids} if j<=2 else set()
                slot=next(i for i in range(len(pool)-1,-1,-1) if records[pool[i],-1] not in previous)
                ids.append(int(pool.pop(slot)))
        images=np.stack([old.digit(records[i,:64]) for i in ids])
        if ids[0]==ids[1]:
            images[1]=-images[0]
        flip=int(rng.integers(2))
        if flip:
            images[[0,1]]=images[[1,0]]
        k=np.zeros((4,16))
        k[:,:3]=.5
        k[:,3:7]=(1-2*np.eye(4))*.25
        k=k[rng.permutation(4)][:,rng.permutation(16)]*rng.choice([-1.,1.],16)
        # Unlabelled schedule seed is independent of images and assignment.
        seed=rng.integers(1,2**31)
        rows.append((images,k,seed,[frame,flip,*ids]))
    rng.shuffle(rows)
    a,b,c,d=zip(*rows)
    x=np.asarray(a,"<f8")
    keys=np.asarray(b,"<f8")
    seed=np.asarray(c,"<i8")
    tags=np.asarray(d,"<i8")
    unique=set(tags[:,2:].ravel())
    if len(unique)!=960 or unique&seen or len(set(c))!=N:
        raise ValueError("independent rows")
    if not np.allclose(np.linalg.norm(x,axis=2),1,rtol=0,atol=2.e-14):
        raise ValueError("payload")
    if not (keys@keys.transpose(0,2,1)==.75+.25*np.eye(4)).all():
        raise ValueError("keys")
    return x,keys,seed,tags


def blobs(x,k,s,t):
    return dict(images=x.tobytes(),schedule=k.tobytes()+s.tobytes(),assignments=t.tobytes())


if __name__=="__main__":
    key=secrets.token_bytes(32)
    raw=Path(sys.argv[1]).read_bytes()
    bank=blobs(*sample(key,raw))
    for name,data in (("opening",key),("images",bank["images"]),("schedule",bank["schedule"])):
        with (Path(sys.argv[2])/name).open("xb") as f:
            f.write(data)
    old.write(file("design.json"),dict(id=ID,sha={k:sha(b) for k,b in bank.items()},
              sampler=sha(Path(__file__).read_bytes()),dataset=sha(raw),key=sha(key),excluded=768,
              records=960,frames=N,numpy=np.__version__))
