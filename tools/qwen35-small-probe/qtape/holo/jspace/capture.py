"""CatCAS only. Fixed public sensor calibration. No evaluation code or test keys."""
import hashlib
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import struct
import sys
import time

import numpy as np

ID = "neo-jspace-20261215"
HOME = Path("relay")
CAL, VAL, N = 512, 64, 128
LAYERS = (1,4,8,12,18)
TAP = "d5d49a4540a2eff00ecc8cb4cc02404145d027b2d8e56707c91665bc54b54a24"
STRICT = "852b27bb7edf12ee60f29b85ee404c5b3addc35153505762751010cc6942c663"
MULTI = "7bec4fd9eba43073d5c5dcf1b79b0a3397608fa063e6f626d6f8fd70a81f2d8c"
IMAGE = "3184297cdf4f29314df6ba2a03ccc133da8e50a00a0bec8de01ef9360ce9b8e8"
REF = "f1e068779b7790684188ff39d09babd88536a92a73ef430ecfda1a3247aef70c"


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(x):
    return sha(np.ascontiguousarray(x).tobytes())


def pin(prefix,h):
    path = Path("bin")/(prefix+"-"+h[:14])
    need(len(h)==64 and not path.is_symlink() and sha(path.read_bytes())==h, prefix)
    return path


def load(prefix,h):
    m = type(sys)(prefix)
    f = str(pin(prefix,h))
    m.__file__ = f
    SourceFileLoader(prefix, f).exec_module(m)
    return m


def host(controller, prefix, path):
    need(os.uname().nodename=="catcas" and os.geteuid()==os.getuid()==1000,"host")
    need(pin(prefix,controller).resolve()==Path(path).resolve(),"controller")
    p = load("relay-images",IMAGE)
    i = p.load("isolate")
    _,_,f = i.modules()
    api = f.tape_api()
    rig = api["Rig"]()
    return p,rig,api,f


def sensor(x,role):
    # Each frozen network has its own independent dense camera.
    w = 1024 if role=="A" else 384
    scale = .02 if role=="A" else .04
    bank = np.random.default_rng({"A":8021,"B":8033,"C":8091}[role]).normal(0,scale,(16,w))
    return (x @ bank).astype("<f4")


def objects(rng,n):
    # Eight signed properties with continuous magnitudes and eight nuisances.
    x = rng.uniform(.75,1.25,(n,8))*rng.choice([-1.,1.],(n,8))
    x *= np.linspace(1.3,.75,8)
    x = np.column_stack((x,rng.normal(0,.20,(n,8))))
    return x/np.linalg.norm(x,axis=1,keepdims=True)


def training():
    return objects(np.random.default_rng(420091),CAL+VAL)


def claim(rig,role):
    path = HOME/(ID+"-"+role+".json")
    need(not path.exists() and not path.is_symlink(),"consumed")
    ticket = (ID+" "+role).encode()
    rig.svc["durable_write"](path,ticket)
    return path,ticket


def finish(rig,pair,role,start,**d):
    path,ticket = pair
    d.update(id=ID,role=role,seconds=time.monotonic()-start)
    raw = json.dumps(d,separators=(",",":"),allow_nan=False).encode()+b"\n"
    print("sealed",path,rig.svc["publish"](path,raw,ticket),flush=True)


def extract(rig,x,controller,calibrate):
    """Verify the six historical final states in an unmodified worker too."""
    small = np.random.default_rng(120815).normal(0,.02,(6,1024)).astype("<f4")
    matrix = sensor(x,"A")
    send,get = rig.vm["send"],rig.vm["read"]
    out = np.empty((len(x),5,1024),dtype="<f4")
    stats = []
    with rig.vm["process"]([str(pin("j-taps",TAP)),"holo"]) as proc:
        reads = total = 0
        while True:
            offset,n = struct.unpack("<II",get(proc,8))
            if offset==0xffffffff:
                need(n==1024,"handshake")
                break
            total += n
            reads += 1
            need(n>0 and total<rig.reader.size*3,"read budget")
            if reads%1024==0:
                rig.room()
            send(proc,rig.reader.read_at(offset,n))
        need((reads,total)==(23464,1537627008),"weight access")
        print("verified archive stream",reads,flush=True)

        def one(v):
            send(proc,struct.pack("<I",1024)+v.tobytes())
            y = np.frombuffer(get(proc,24576),"<f4").reshape(6,1024)
            need(np.isfinite(y).all(),"numerics")
            return y

        check = np.stack([one(z) for z in small])
        need(np.array_equal(check[0],one(small[0])) and
             all(len(np.unique(batch,axis=0))==6 for batch in check.transpose(1,0,2)),"reset or collapse")
        print("conformance",digest(check[:,-1]),flush=True)
        if calibrate is not None:
            need(np.array_equal(check[:,-1],calibrate),"different from strict prior worker")
        else:
            need(digest(check)==controller,"capture drift")
        for j,v in enumerate(matrix):
            if j%32==0:
                rig.room()
                if j%128==0:
                    print("captured",j,flush=True)
            out[j]=one(v)[:5]
        need(np.array_equal(check[0],one(small[0])),"late drift")
        send(proc,bytes(4))
        need(proc.wait(timeout=30)==0 and not proc.stdout.read(1),"worker close")
    return out,dict(probes=digest(check),final=digest(check[:,-1]),historical=digest(check[:,-1])==REF,
                    rows=len(x)+8,reads=reads,sent=total,hidden=digest(out),taps=TAP)


def main(role,controller):
    p,rig,api,f = host(controller,"j-capture",__file__)
    pin("j-taps",TAP)
    pin("j-multi",MULTI)
    if role=="check":
        print("ready",ID,rig.minimum)
        return
    need(role=="cal","calibration only")
    start = time.monotonic()
    rig.open_archive()
    rig.worker = str(pin("holo-latent",STRICT))
    small = np.random.default_rng(120815).normal(0,.02,(6,1024)).astype("<f4")
    stats = []
    with f.worker(rig,"holo",stats) as run:
        expected = run(small)
    public = training()
    y,meta = extract(rig,public,None,expected)
    ticket = claim(rig,role)
    rig.svc["durable_write"](HOME/(ID+"-public.f32"),y.tobytes())
    finish(rig,ticket,role,start,controller=controller,strict=stats,capture=meta,
           calibration=digest(public),layers=LAYERS,**rig.close())


if __name__=="__main__":
    main(*sys.argv[1:])
