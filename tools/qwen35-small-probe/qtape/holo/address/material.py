"""Local custodian. Commit the draw without sending a scoring key to CatCAS."""
import json
from pathlib import Path
import secrets
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"retrieval"))
import design as old
import trace_design as trace

ID="neo-q38-address-20261215"
N=192
sha=old.sha


def file(k):
    return old.LAB/(ID+"-"+k)


def excluded(raw):
    k=bytes.fromhex(json.loads(old.path("opening.json").read_bytes())["key"])
    t=bytes.fromhex(json.loads(trace.file("opening.json").read_bytes())["key"])
    _,f,rows=old.sample(k,raw)
    _,g=trace.build(t,raw,k)
    seen=set(f[:,2:4].ravel())|set(g[:,2])
    if len(seen)!=288:
        raise ValueError("prior pool")
    return rows,seen


def build(key,raw):
    if len(key)!=32 or sha(raw)!=old.DATA:
        raise ValueError("identity")
    rows,seen=excluded(raw)
    rng=np.random.default_rng(int.from_bytes(key,"little"))
    pool=rng.permutation(np.setdiff1d(np.arange(len(rows)),list(seen))).tolist()
    items=[]
    for frame in range(N):
        i=pool.pop()
        j=i
        if frame>=N//2:
            while rows[i,-1]==rows[j,-1]:
                j=pool.pop()
        z=pool.pop()
        while rows[z,-1] in (rows[i,-1],rows[j,-1]):
            z=pool.pop()
        x=old.digit(rows[i,:64])
        y=-x if i==j else old.digit(rows[j,:64])
        stale=old.digit(rows[z,:64])
        a,b=np.linalg.qr(rng.normal(size=(16,2)))[0].T*rng.choice([-1.,1.],(2,1))
        distract=old.unit(rng.normal(size=(3,16)))
        flip=int(rng.integers(2))
        first=int(rng.integers(2))
        values=np.stack((x,y))[[flip,1-flip]]
        items.append((np.vstack([a,b,values,stale,distract,[a,b][first]]),[frame,i,j,z,flip,first]))
    rng.shuffle(items)
    x,t=zip(*items)
    x,t=np.array(x,"<f8"),np.array(t,"<i8")
    ids=set(t[:,1:4].ravel())
    if (len(ids)!=480 or ids&seen or x.shape!=(N,9,16) or
        not np.allclose(np.linalg.norm(x,axis=-1),1,rtol=0,atol=2e-14) or
        not np.allclose((x[:,0]*x[:,1]).sum(1),0,rtol=0,atol=2e-14) or
        not np.array_equal(x[:,8],x[np.arange(N),t[:,5]])):
        raise ValueError("draw")
    return x,t


if __name__=="__main__":
    raw=Path(sys.argv[1]).read_bytes()
    key=secrets.token_bytes(32)
    x,t=build(key,raw)
    for name,data in (("key",key),("stimulus",x.tobytes())):
        with (Path(sys.argv[2])/name).open("xb") as f:
            f.write(data)
    old.write(file("design.json"),dict(name=ID,source=sha(x.tobytes()),labels=sha(t.tobytes()),
             key=sha(key),shape=x.shape,images=480,dataset=sha(raw),numpy=np.__version__,
             design=sha(Path(__file__).read_bytes())))
