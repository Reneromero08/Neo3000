"""CatCAS-only continuous prefix and frozen 32-coordinate J emitter."""
import hashlib
import io
from pathlib import Path
import struct
import sys
from types import ModuleType

import numpy as np

RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"
STUDY = "6ef319a4fd7a527a88343dab0bd7fe5660c7628dbf1e1bcc400fbdc517d8b158"
CAL = "395b18e6a1295a83805655f658e6ebcfff6a0275efb13269bb83b9ea3b700600"
CUT = "3546409893d05eebb268dc37d0b6b255c9621a02b95500ab791d12a5277dc98d"
ID = "neo-janchors-20261215"
TRAIN = 8192
VALID = 1024


def need(test, label):
    if not test:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def runtime():
    api = ModuleType("runtime")
    path = Path("bin")/("g-runtime-"+RUNTIME[:14])
    raw = path.read_bytes()
    need(not path.is_symlink() and sha(raw) == RUNTIME, "runtime")
    exec(compile(raw,str(path),"exec"),api.__dict__)
    return api


def anchors():
    rng = np.random.default_rng(651230)
    n = TRAIN + VALID
    x = rng.standard_normal((n,16))
    x[::2,:8] = rng.uniform(-1.8,1.8,(n//2,8))
    x[:,8:] *= rng.uniform(.18,1.1,(n,1))
    return x/np.linalg.norm(x,axis=1,keepdims=True)


def project(w, z, params):
    a,ea = w.fixed(params["basis"].T)
    b,eb = w.fixed(params["emit"].T)
    rows = []
    for start in range(0,len(z),8):
        batch,e = w.fixed(z[start:start+8])
        for u in batch:
            h,s = w.collapse(u,a)
            y,t = w.collapse(h,b)
            rows.append(np.ldexp(y.astype(float),e+ea+eb+s+t))
    return np.stack(rows)


def capture(api, rig, x, reference):
    c = rig.session.c
    rig.worker = str(api.pin("g-cut",CUT))
    rig.open_archive()
    send, get = rig.vm["send"], rig.vm["read"]
    with rig.vm["process"]([rig.worker,"holo"]) as proc:
        reads = total = 0
        while True:
            offset,n = struct.unpack("<II",get(proc,8))
            if offset == 0xffffffff:
                need(n == 1024,"handshake")
                break
            reads += 1
            total += n
            need(n > 0 and total <= 1537627008 and reads <= 23464,"read budget")
            if reads%1024 == 0:
                rig.room()
            send(proc,rig.reader.read_at(offset,n))
        need((reads,total) == (23464,1537627008),"archive stream")
        print("verified HOLO read",reads)

        def one(v):
            send(proc,struct.pack("<I",1024)+v.tobytes())
            y = np.frombuffer(get(proc,4096),"<f4")
            need(np.isfinite(y).all(),"hidden")
            return y

        old, ref = reference
        probe = c.sensor(old,"A")
        for i,v in enumerate(probe):
            if i%32 == 0:
                rig.room()
            need(one(v).tobytes() == ref[i].tobytes(),"prefix mismatch "+str(i))
        print("prefix bytes agree",len(probe))
        inp = c.sensor(x,"A")
        out = np.empty((len(x),1024),"<f4")
        for i,v in enumerate(inp):
            if i%32 == 0:
                rig.room()
            if i%512 == 0:
                print("objects",i,len(x))
            out[i] = one(v)
        for i in (0,-1):
            need(one(probe[i]).tobytes() == ref[i].tobytes(),"late reset")
        send(proc,bytes(4))
        need(proc.wait(timeout=30)==0 and not proc.stdout.read(1),"worker close")
    return out, dict(worker=CUT,archive=rig.close_archive(),reads=reads,sent=total,
                     references=len(ref),reference=sha(ref.tobytes()),late=2,
                     sensor=sha(inp.tobytes()),hidden=sha(out.tobytes()))


def store(rig,name,**data):
    f = io.BytesIO()
    np.savez(f,**data)
    rig.svc["durable_write"](Path("relay")/(name+".npz"),f.getvalue())
    return sha(f.getvalue())


def center(hidden,p):
    return (hidden.astype(float)-p["center"]).astype("<f4")


def main(mode,controller):
    api = runtime()
    need(mode == "anchors" and api.pin("g-emitter",controller).resolve()==Path(__file__).resolve(),"entry")
    study = api.load("g-study",STUDY)
    rig = api.Rig()
    params,_ = study.parameters(api,CAL)
    old,ref = rig.session.pr.public()
    need(old.shape==(576,16) and ref.shape==(576,5,1024),"prior")
    attempt = api.Attempt(rig,ID+"-capture",controller)
    x = anchors()
    h,meta = capture(api,rig,x,(old,ref[:,1]))
    z = center(h,params)
    j = project(rig.session.w,z,params)
    dense = (z.astype(float)@params["basis"])@params["emit"]
    err = rig.session.errors(j,dense)
    need(len(np.unique(j,axis=0))==len(x) and np.isfinite(j).all() and err["max"]<2e-5,"training wire")
    data = store(rig,ID,x=x,j=j)
    attempt.finish(study=ID,runtime=RUNTIME,calibration=CAL,train=TRAIN,validation=VALID,
                   capture=meta,source=sha(x.tobytes()),wire=sha(j.tobytes()),data=data,error=err)


if __name__ == "__main__":
    main(*sys.argv[1:])
