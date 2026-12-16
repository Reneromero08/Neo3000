"""Fresh OP166 custody. Never send the opening or target maps to CatCAS."""
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[4]/"lab"
PRE=HERE.parent/"chain165"
sys.path.insert(0,str(PRE))
if sha256((PRE/"draw.py").read_bytes()).hexdigest()!="f39780b45b8ebb6a8717a0272945765a492c3f0afa8763f2ee709c3218430d7d":
    raise ValueError("sampler")
import draw

ID="neo-infinity-166-20261215"
N=32


def file(tag):
    return LAB/(ID+"-"+tag)


def store(path,obj):
    data=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:
        f.write(data)
    if path.read_bytes()!=data:
        raise ValueError("serialization")


def sample(key):
    if len(key)!=32:
        raise ValueError("opening")
    base,labels=draw.sample(sha256(b"OP166 input"+key).digest())
    _,updates=draw.sample(sha256(b"OP166 late"+key).digest())
    result=[]
    truth=[]
    for row,info,late in zip(np.frombuffer(base,"<i4").reshape(N,-1),labels,updates,strict=True):
        endpoints,action,order,p2,query=info
        clean=row[:512].reshape(32,16)
        first=row[512:640].reshape(8,16)
        neworder=row[640:672]
        graphs=row[672:].reshape(6,32,32)
        original=clean[np.argsort(order)]
        def ordered(v):
            return v[np.argsort(order)].copy()
        new=ordered(graphs[1])
        new[16:24,:16]=np.rint(late[0]*2**24).astype("<i4")
        turn=new.copy()
        turn[:,16:]=ordered(graphs[2])[:,16:]
        tables=np.stack((graphs[0],graphs[1],new[order],turn[order],graphs[5]))
        # Three independently placed overlaps and three empty neighborhoods.
        stress=original.copy()
        for i,a in enumerate((0,9,18)):
            z=(original[a].astype(float)+.06*original[28+i])
            z-=z.mean()
            stress[24+i]=np.rint(2**24*z/np.linalg.norm(z)).astype("<i4")
        cases=ordered(graphs[0])
        cases[:16,:16]=stress[8:24]
        outside=np.full(16,1<<22,dtype="<i4")
        cues=stress[:8].copy()
        cues[3]=outside
        cases[4,:16]=outside
        cases[8+5,:16]=outside
        cues[6]=stress[7]
        result.append(np.concatenate([x.ravel() for x in
                     (clean,first,neworder,tables,stress[order],cues[query],cases[order])]).astype("<i4"))
        truth.append((endpoints,action,order,p2,query,late[0]))
    return np.stack(result).tobytes(),truth


def design(key,raw,owners):
    h=lambda x:sha256(x).hexdigest()
    return dict(id=ID,key=h(key),draw=h(raw),owners=h(owners),scenes=N,numpy=np.__version__,
                generator=h(Path(__file__).read_bytes()),old=h((PRE/"draw.py").read_bytes()))


if __name__=="__main__":
    key=secrets.token_bytes(32)
    raw,_=sample(key)
    owners=secrets.token_bytes(16*8192)
    for name,data in (("opening",key),("observations",raw),("owners",owners)):
        with (Path(sys.argv[1])/name).open("xb") as f:
            f.write(data)
    store(file("design.json"),design(key,raw,owners))
