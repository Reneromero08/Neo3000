"""After prediction lock, replay integer packets and evaluate independent dense equations."""
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

TRIAL = "0944df00d31707def3d525ca55cbbc0cc9e905e060537e79e5783c005ac3a202"
N = 1024


def need(ok,label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def reference(j,p):
    # Separate implementation. Row-affine form, BLAS product and tanh SiLU.
    def affine(x,w):
        return x@w[:-1]+w[-1]
    def act(x):
        return x*(.5+.5*np.tanh(.5*x))
    linear = affine(j,p["linear"])
    whitened = affine(j,p["whiten"])
    total = np.zeros_like(linear)
    radius = np.maximum(.25,np.linalg.norm(whitened,axis=1)/np.sqrt(32))
    radial = np.column_stack((whitened/radius[:,None],np.log(radius)))
    for i in range(4):
        a,b,c,d,e,f = (p[f"m{i}_{k}"] for k in range(6))
        v = whitened if i in (0,2) else radial
        total += act(act(v@a+b)@c+d)@e+f
    return dict(original=affine(j,p["original"]),linear=linear,
                residual=linear+.25*total*p["scale"])


def verify_emission(jw,w,rows,z,params,shared):
    signature,scale = jw.factors(params["basis"],params["emit"])
    need(len(rows)==3*N//8 and z.shape==(N,1024) and shared.shape==(N,32),"OP57 frame")
    for i,row in enumerate(rows):
        slot = i*8%N
        pass_number = i*8//N
        words,e = jw.fixed(z[slot:slot+8])
        off = pass_number==2
        need(row["op"]==57 and row["shape"]==(8,1024,32,32) and
             row["matrices"]==signature and row["seed"]==(0xdeadbeef if pass_number==1 else 17)
             and row["mode"]==int(off) and np.array_equal(row["x"],words),"OP57 inputs")
        y = w.real(row,e+scale)
        expected = np.zeros_like(y) if off else shared[slot:slot+8]
        need(y.tobytes()==expected.tobytes(),"OP57 values")


def verify_guard(rows,wire):
    # Independent representation of the 128 FP32 carriers per FP64 message.
    raw = np.frombuffer(wire,"<u2").reshape(N,128).astype("<f4").view("<u4")
    need(len(rows)==2*N//16,"OP55 frame")
    for i,row in enumerate(rows):
        slot = i*16%N
        damaged = i*16>=N
        base = raw[slot:slot+16]
        draft = base.copy()
        if damaged:
            for r in range(16):
                draft[r,((slot+r)*37+11)%128] ^= 1
        need(row["op"]==55 and row["shape"]==(16,128,0,0) and row["rolls"]==16*int(damaged)
             and row["seed"]==(0xdeadbeef if damaged else 19) and np.array_equal(row["x"],base)
             and np.array_equal(row["other"],draft) and np.array_equal(row["y"],base),"OP55 values")


def main(mode,fit,send_hash,recv_hash,controller):
    path = Path("bin")/("g-trial-"+TRIAL[:14])
    raw = path.read_bytes()
    need(not path.is_symlink() and sha(raw)==TRIAL and mode=="verify","trial")
    trial = ModuleType("trial")
    exec(compile(raw,str(path),"exec"),trial.__dict__)
    t,e,api,d = trial.boot()
    need(api.pin("g-witness",controller).resolve()==Path(__file__).resolve(),"entry")
    rig = api.Rig()
    jw = api.load("g-j_witness",trial.WITNESS)
    w = api.load("v15-witness",jw.WITNESS)
    params,_ = api.load("g-study",e.STUDY).parameters(api,e.CAL)
    p,_ = t.load_fit(e,fit)
    need(np.array_equal(params["direct"],p["original"]),"original")
    def role(label,h):
        name = trial.ID+"-"+label
        rec = json.loads(jw.checked(trial.RELAY/(name+".json"),h))
        need(rec["id"]==name and rec["controller"]==TRIAL and rec["fit"]==fit and
             rec["guest"]==rec["tape"]["guest"]==api.MIXED and
             rec["resources"]["boots"]==rec["tape"]["programs"]+2,"record")
        store = Path("runs") if label=="sender" else trial.RELAY/(name+"-store")
        need(not store.is_symlink(),"packet store")
        def packet(k):
            return jw.checked(store/("v12-"+k+".holo"),k)
        trace = jw.checked(trial.RELAY/(name+".trace"),rec["tape"]["trace"])
        rows,stats = jw.history(w,rec,packet,trace,rig.room)
        return rec,rows,stats
    attempt = api.Attempt(rig,trial.ID+"-witness",controller)
    send,rows,a = role("sender",send_hash)
    native = t.arrays(e,trial.ID+"-native",send["native"])
    shared = np.asarray(send["shared"],"<f8")
    verify_emission(jw,w,rows,native["z"],params,shared)
    dense = (native["z"].astype(float)@params["basis"])@params["emit"]
    need(np.array_equal(dense,native["dense"]),"dense input")
    print("integer sender witnessed",a)
    recv,rows,b = role("receiver",recv_hash)
    wire = api.pin("g-o_wire",recv["wire"]).read_bytes()
    verify_guard(rows,wire)
    j = np.frombuffer(wire,"<f8").reshape(N,32)
    lookup = {v.tobytes():i for i,v in enumerate(shared)}
    order = np.array([lookup[v.tobytes()] for v in j])
    need(len(set(order))==N,"permutation")
    target = {k:np.asarray(v,"<f8") for k,v in recv["predictions"].items()}
    check = reference(j,p)
    check["rotated"] = reference(np.roll(j,7,axis=1),p)["residual"]
    check["null"] = reference(np.zeros((1,32)),p)["residual"]
    delta = {k:float(abs(v-target[k]).max()) for k,v in check.items()}
    need(all(v<1e-11 for v in delta.values()),"independent reconstruction")
    dense_pred = d.predict(dense[order],p)
    full = reference(dense[order],p)
    need(all(abs(full[k]-v).max()<1e-11 for k,v in dense_pred.items()),"dense reconstruction")
    need(rig.boots==0,"witness boot")
    attempt.finish(fit=fit,sender=send_hash,receiver=recv_hash,transport=dict(sender=a,receiver=b),
                   integer=trial.WITNESS,independent_max=delta,order=sha(order.astype("<i8").tobytes()),
                   dense={k:v.tolist() for k,v in dense_pred.items()},
                   perturbation={k:rig.session.errors(target[k],v) for k,v in dense_pred.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
