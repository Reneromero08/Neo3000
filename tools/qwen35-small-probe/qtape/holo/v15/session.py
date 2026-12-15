from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

PROTOCOL = "0d92c18755f1aa7f4986cf854aece9c5c5ed38c5848a8412ef6fda114f95c631"
path = Path("bin")/("j-protocol-"+PROTOCOL[:14])
if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=PROTOCOL:
    raise ValueError("protocol")
pr = type(sys)("protocol")
SourceFileLoader("protocol",str(path)).exec_module(pr)
c,f,nn = pr.c,pr.f,pr.nn
w=c.load("v15-wire","dcf1a7a6855e5516330786391f646df8c03d83717bb61d1fb0c0d6a34245124f")
br=c.load("j-bridge","6919bcf1db9f1ba7c07b969df2459c38956a2da2e09d0cc59d22637ad76824cc")
ID="neo-v15-j-20261215"
SELECT="4086385bc0a8c4b5c074b7b08192483d92c2835a3fe90cdde1056fd2e43220f7"


def claim(rig,role):
    path=c.HOME/(ID+"-"+role+".json")
    ticket=(ID+" "+role).encode()
    c.need(not path.exists() and not path.is_symlink(),"consumed")
    rig.svc["durable_write"](path,ticket)
    return path,ticket


def finish(rig,pair,role,start,**d):
    path,ticket=pair
    d.update(id=ID,role=role,seconds=time.monotonic()-start)
    raw=json.dumps(d,separators=(",",":"),allow_nan=False).encode()+b"\n"
    print("sealed",path,rig.svc["publish"](path,raw,ticket),flush=True)


def calibration(p,rig):
    chosen=pr.record("select",SELECT)["selected"]
    x,y=pr.public()
    k=c.LAYERS.index(chosen["donor"])
    c.need(chosen["donor"]==chosen["receiver"]==4,"cuts")
    fa=f.Frame(y[:c.CAL,k],True)
    c.need(c.sha(fa.words.tobytes())==chosen["bank"],"bank")
    cams,views={},[fa.coords(32)]
    for name in "BC":
        rig.room()
        cam=cams[name]=nn.Camera(c,p,name)
        frame=f.Frame(next(cam.solo(x,[4]))[:c.CAL])
        views.append(frame.coords(32))
    c.need(c.digest(f.rotation(*views[:2]))==chosen["rotation"],"rotation")
    maps,_=f.joint(views)
    c.need(max(abs(u.T@u-np.eye(32)).max() for u in maps)<1e-12,"orthogonality")
    return x[:c.CAL],cams,views,maps,fa,k


def errors(a,b):
    x=np.asarray(a,float)
    y=np.asarray(b,float)
    c.need(x.shape==y.shape and np.isfinite(x).all() and np.isfinite(y).all(),"outputs")
    z=x-y
    return dict(max=float(abs(z).max()),rms=float(np.mean(z*z)**.5),
                relative=float(np.linalg.norm(z)/max(1e-30,np.linalg.norm(y))),
                worst_coordinate=[int(k) for k in np.unravel_index(np.argmax(abs(z)),z.shape)])


def batches(link,x,a,b,seed=17,off=False,block=8):
    return np.vstack([link.multiply(x[i:i+block],a,b,seed,off) for i in range(0,len(x),block)])
