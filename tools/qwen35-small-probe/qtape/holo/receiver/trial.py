"""Separate CatCAS roles. No question or key input. No network, token IDs, or LM head."""
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

ID = "neo-jobject-20261215"
TRAINER = "d67c282a5b3e4b1e5ee98efc9cbe1760c29a9f6f30304a96ac83368cbd8bd67c"
WITNESS = "9699c11dce94202e2755e11acb512336f5928c89b0461ccf650f69bb5b7792a1"
N = 1024
RELAY = Path("relay")


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def boot():
    path = Path("bin")/("g-train-"+TRAINER[:14])
    raw = path.read_bytes()
    need(not path.is_symlink() and sha(raw)==TRAINER,"trainer")
    t = ModuleType("train")
    t.__file__ = str(path)
    exec(compile(raw,str(path),"exec"),t.__dict__)
    return t,*t.boot()


def isolation(store,deny):
    need(Path("runs").samefile(store) and not any(Path("runs").iterdir()),"private store")
    source = list(Path("bin").glob("g-o_source-*"))
    need(len(source)==1,"source count")
    expected = {str(source[0]),*(str(RELAY/(ID+suffix)) for suffix in
                ("-sender.json","-sender.trace","-native.npz"))}
    need(len(deny)==4 and set(deny)==expected,"mask list")
    for path in ["models",*sorted(expected)]:
        try:
            with Path(path).open("rb") as f:
                f.read(1)
        except PermissionError:
            continue
        raise ValueError("accessible sender material")


def sender(api,e,rig,attempt,h):
    s = api.load("g-study",e.STUDY)
    params,_ = s.parameters(api,e.CAL)
    x = np.frombuffer(api.pin("g-o_source",h).read_bytes(),"<f8").reshape(N,16)
    need(np.isfinite(x).all() and len(np.unique(x,axis=0))==N and
         np.max(abs(np.linalg.norm(x,axis=1)-1.))<1e-12,"source")
    public,ref = rig.session.pr.public()
    reg = rig.register()
    indices = np.r_[0:8,-8:0]
    hidden,cap = e.capture(api,rig,x,(public[indices],ref[indices,1]))
    z = e.center(hidden,params)
    dense = (z.astype(float)@params["basis"])@params["emit"]
    native = e.store(rig,ID+"-native",z=z,dense=dense)
    link = rig.link()
    def project(seed,off):
        chunks = []
        for k in range(0,N,8):
            if k%128==0:
                print("OP57",seed,off,k)
                rig.room()
            chunks.append(link.multiply(z[k:k+8],params["basis"],params["emit"],seed,off))
        return np.vstack(chunks)
    shared = project(17,False)
    repeat = project(0xdeadbeef,False)
    null = project(17,True)
    err = rig.session.errors(shared,dense)
    need(len(np.unique(shared,axis=0))==N and err["max"]<2e-5 and not null.any() and
         shared.tobytes()==repeat.tobytes()==e.project(rig.session.w,z,params).tobytes(),"OP57")
    attempt.finish(registry=reg,capture=cap,inputs=h,native=native,error=err,
                   shared=shared.tolist(),repeat=sha(repeat.tobytes()),null=sha(null.tobytes()),
                   tape=s.trace(link,rig,attempt))


def limbs(x):
    need(x.ndim==2 and x.shape[1]==32 and x.dtype==np.dtype("<f8") and np.isfinite(x).all(),"FP64")
    return np.ascontiguousarray(x).view("<u2").astype("<f4")


def recover(x):
    need(x.dtype==np.dtype("<f4") and x.shape[1]==128 and np.isfinite(x).all() and
         x.min()>=0 and x.max()<=65535 and np.array_equal(x,np.rint(x)),"limb")
    return np.ascontiguousarray(x.astype("<u2")).view("<f8")


def perturb(words):
    faulty = words.copy()
    i = np.arange(len(words))
    faulty.view("<u4")[i,(37*i+11)%128] ^= 1
    return faulty


def receiver(api,e,d,rig,attempt,p,h):
    s = api.load("g-study",e.STUDY)
    j = np.frombuffer(api.pin("g-o_wire",h).read_bytes(),"<f8").reshape(N,32)
    need(len(np.unique(j,axis=0))==N,"duplicate")
    reg = rig.register()
    link = rig.link()
    clean = limbs(j)
    def guard(draft,seed,rollback):
        result = []
        for k in range(0,N,16):
            if k%128==0:
                print("OP55",seed,rollback,k)
                rig.room()
            words,events = link.guard(clean[k:k+16],draft[k:k+16],0,seed)
            need((events==rollback).all(),"rollback")
            result.append(words)
        return recover(np.vstack(result))
    passed = guard(clean,19,False)
    repaired = guard(perturb(clean),0xdeadbeef,True)
    need(j.tobytes()==passed.tobytes()==repaired.tobytes(),"FP64 guard")
    output = d.predict(passed,p)
    fault = d.predict(repaired,p)
    need(all(v.tobytes()==fault[k].tobytes() for k,v in output.items()),"fault replay")
    output.update(null=d.predict(np.zeros_like(passed),p)["residual"][:1],
                  rotated=d.predict(np.roll(passed,7,axis=1),p)["residual"])
    attempt.finish(registry=reg,wire=h,received=sha(passed.tobytes()),repaired=sha(repaired.tobytes()),
                   clean_rollbacks=0,fault_rollbacks=N,tape=s.trace(link,rig,attempt),
                   predictions={k:v.tolist() for k,v in output.items()},
                   outputs={k:sha(v.tobytes()) for k,v in output.items()})


def main(role,fit,h,*args):
    *extra,controller = args
    t,e,api,d = boot()
    need(api.pin("g-trial",controller).resolve()==Path(__file__).resolve(),"controller")
    rig = api.Rig()
    if role in ("preflight","receiver"):
        isolation(RELAY/(ID+"-receiver-store"),extra)
    else:
        need(role=="sender" and not extra,"role")
    p,rec = t.load_fit(e,fit)
    need(rec["controller"]==TRAINER,"trainer identity")
    if role=="preflight":
        api.pin("g-o_wire",h)
        print("MASKS_OK")
        return
    attempt = api.Attempt(rig,ID+"-"+role,controller)
    attempt.record.update(fit=fit,calibration=e.CAL,runtime=e.RUNTIME,decoder=t.DECODER)
    if role=="sender":
        sender(api,e,rig,attempt,h)
    else:
        receiver(api,e,d,rig,attempt,p,h)


if __name__=="__main__":
    main(*sys.argv[1:])
