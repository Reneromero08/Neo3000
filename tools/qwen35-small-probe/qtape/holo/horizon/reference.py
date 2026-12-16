"""Expanded two-image scalar control. No compact code, owner state or predictions."""
from hashlib import sha256
import io
import json
from pathlib import Path
import struct
import sys

import numpy as np

SOURCE="9898adeb58f677a82f9fa6d1d3002191481e8401169fafa7279f296d5d2d6886"
PREFIX=(1,256,4096,65536,1048576)
LIMIT=(1<<64)-1
SEED=0x1670ca7ca5


def pairs(path):
    data=path.read_bytes()
    if path.is_symlink() or sha256(data).hexdigest()!=SOURCE:
        raise ValueError("OP166 taps")
    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        status=z["status"].reshape(32,12,3,8)
        x=z["reply"].reshape(32,12,3,8,16)
        ok=(status[:,:2,2]==0).all(1)
        v=x[:,:2,2].transpose(0,2,1,3)[ok]
        if v.shape!=(246,2,16) or v.dtype!='<i4' or abs(v.astype(float)).max()>=2**24 or abs(v.sum(2)).max()>8:
            raise ValueError("pair bounds")
        return v


def scalar(v,n=PREFIX[-1],seed=SEED):
    bank=v.tolist()
    state=seed
    zero=0
    marks={}
    h=sha256()
    for t in range(n):
        state=(state+0x9e3779b97f4a7c15)&LIMIT
        r=(state^(state>>30))*0xbf58476d1ce4e5b9&LIMIT
        r=(r^(r>>27))*0x94d049bb133111eb&LIMIT
        r^=r>>31
        if t%257==0:
            x,y=(w.copy() for w in bank[t//257%len(bank)])
        else:
            i,j=r&15,(r>>4)&15
            for row in (x,y):
                row[i],row[j]=row[j],row[i]
            if r&256:
                x,y=y,x
        a,b=r>>16,r>>32
        xu=yu=xv=yv=0
        for i in range(16):
            u=1 if a&(1<<i) else -1
            v=1 if b&(1<<i) else -1
            xu+=x[i]*u
            yu+=y[i]*u
            xv+=x[i]*v
            yv+=y[i]*v
        d=(xu-yu)-(xv-yv)
        zero+=int(d==0)
        h.update(struct.pack("<q",d))
        if t+1 in PREFIX:
            marks[str(t+1)]=h.hexdigest()
            print("expanded prefix", t+1, flush=True)
    return dict(prefix=marks,zero=zero)


if __name__=="__main__":
    v=pairs(Path(sys.argv[1]))
    print(json.dumps(dict(pairs=sha256(v.tobytes()).hexdigest(),**scalar(v)),sort_keys=True))
