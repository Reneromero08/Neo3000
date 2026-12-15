"""Independent chain packet replay on CatCAS. No live Qwen evaluation or reissue of trial IDs."""
from pathlib import Path
from types import ModuleType
import hashlib
import json
import struct
import sys

import numpy as np

SOURCE = "neo-guarded-ieee-20261215"
RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"
IMAGE = "2e0ef4c2d37f08cd36a11bee86fec35f5c5defc030369d0a6c050ba47f221356"
CONTROLLER = "a5b2620cd25f32d5f14dab7a4c5df11a9c0bac8c92ced924225f0ee2f6debd08"
FIRST = "60fd0bc3e7d53aece4c4eaf2557d67e89b6aaa74f3dfc36310043a7be0f8411f"
MODES = ("live","write_off","history_off","unchecked","guarded","silu_off","conv_off","refuse")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(path, h):
    require(path.is_file() and not path.is_symlink(), "regular file")
    raw = path.read_bytes()
    require(sha(raw)==h, "input identity")
    return raw


def stage(a):
    h = hashlib.sha256()
    for start in range(0,a.shape[1],64):
        h.update(hashlib.sha256(a[:,start:start+64].tobytes()).digest())
    return h.hexdigest()


def marked(seed):
    h = hashlib.sha256()
    for _ in range(4096):
        seed = (1664525*seed+1013904223) % 2**32
        h.update(seed.to_bytes(4,"little"))
    return h.hexdigest()


def parse(raw, row, name, inputs, tensors):
    seed = 0xdeadbeef if name=="reseed" else 17
    mode = "live" if name=="reseed" else name
    require(len(raw)==12693600 and row["packet"]==sha(raw) and row["mode"]==mode
            and row["seed"]==seed and row["lane"]==7, "packet identity")
    require(struct.unpack_from("<8s4I32s2I",raw)==
            (b"HOLO140\0",1,161,0,len(raw)-64,hashlib.sha256(raw[64:]).digest(),seed,0),
            "envelope")
    require(struct.unpack_from("<8I",raw,64)==(0x3148434e,1,6,6144,MODES.index(mode),7,1024,0),
            "dimensions or intervention")
    end = 96+6*2048
    last = end+6144*2048
    require([sha(raw[96:end]),sha(raw[end:last]),sha(raw[last:])]==[inputs,*tensors],
            "substituted input or weights")
    return (np.frombuffer(raw,"<u2",6*1024,96).reshape(6,-1),
            np.frombuffer(raw,"<u2",6144*1024,end).reshape(6144,-1),
            np.frombuffer(raw,"<f4",6144*4,last).reshape(6144,-1))


def activation(v):
    # Same documented approximation coefficients as the CPU. Use rint and
    # ldexp instead of rounding via the biased 2^23 trick and exponent bits.
    def word(x):
        return np.uint32(x).view("<f4")
    x = -v
    n = np.rint(x*word(0x3fb8aa3b))
    b = (x+n*word(0xbf317200))+n*word(0xb5bfbe8e)
    a = b*b
    u = word(0x3c072010)*b+word(0x3d2b9f17)
    t = word(0x3e2aaf33)*b+word(0x3efffedb)
    p = (u*a+t)*a+word(0x3f7ffff6)*b
    exponent = n.astype(np.int32)
    return v/(np.float32(1)+(np.ldexp(p,exponent)+np.ldexp(np.ones_like(p),exponent)))


def reference(x,w,k,mode):
    def expand(a):
        return np.left_shift(a.astype("<u4"),16).view("<f4")
    # Independent outer products, in input order. No BLAS or guest code.
    a,b = expand(x),np.ascontiguousarray(expand(w).T)
    y = np.zeros((len(x),len(w)), np.float64)
    for j in range(a.shape[1]):
        y += a[:,j,None]*b[j]
    q = y.astype("<f4")
    if mode=="unchecked":
        q[0,7] = -q[0,7]
    if mode=="write_off":
        q[:] = 0
    history = np.zeros((4,len(w)),"<f4")
    conv = np.zeros_like(q)
    for j in range(len(x)):
        history = np.roll(history,-1,axis=0)
        if mode=="history_off":
            history.fill(0)
        history[-1] = q[j]
        if mode!="conv_off":
            for term in history*k.T:
                conv[j] += term
    return q,conv,conv if mode=="silu_off" else activation(conv)


def main(receipt_hash, controller):
    api = ModuleType("guarded_runtime")
    f = Path("bin")/("g-runtime-"+RUNTIME[:14])
    exec(compile(read(f,RUNTIME),str(f),"exec"),api.__dict__)
    require(api.pin("g-replay_chain",controller).resolve()==Path(__file__).resolve(),"witness")
    rig=api.Rig()
    r=json.loads(read(Path("relay")/(SOURCE+".json"),receipt_hash))
    seal=json.loads(read(Path("relay")/(SOURCE+"-predictions.json"),r["predictions"]))
    require(r["id"]==seal["id"]==SOURCE and r["controller"]==seal["controller"]==CONTROLLER
            and r["guest"]==seal["image"]==IMAGE and r["runtime"]==RUNTIME and
            [a["seed"] for a in seal["panels"]]==[161014,161015] and
            seal["panels"][0]["arms"]["live"]["packet"]==FIRST,"source")
    rig.guest=str(api.pin("g-chain",IMAGE))
    attempt=api.Attempt(rig,SOURCE+"-replay",controller)
    attempt.record["guest"]=IMAGE
    registry,_=rig.call(42,b"",17,42)
    require(sha(api.encode(registry["modules"]))==r["registry"]==seal["registry"],"registry")
    checks=[]
    for i,panel in enumerate(seal["panels"]):
        names = (*MODES,"reseed") if i==0 else ("live","history_off","reseed")
        require(set(names)==set(panel["arms"]),"arm set")
        for name in names:
            row=panel["arms"][name]
            packet=row["packet"]
            require(len(packet)==64 and bytes.fromhex(packet).hex()==packet,"packet name")
            raw=read(Path("runs")/("v12-"+packet+".holo"),packet)
            data=parse(raw,row,name,panel["inputs"],seal["tensors"])
            msg,h=rig.call(161,raw[64:],row["seed"],161)
            require(h==packet and sha(api.encode(msg))==row["receipt"] and
                    marked(row["seed"])==row["tape"]==row["returned"]==msg["sha_tape_after"]
                    and msg["repaired"]==row["repairs"]==int(name=="guarded")
                    and msg["error"]==row["error"]==(2 if name=="refuse" else 0),"reproduction")
            test=dict(panel=i,arm=name,receipt=row["receipt"],packet=h)
            if name=="refuse":
                require("stages" not in msg and "activation" not in msg,"refused emission")
            else:
                q,c,a=reference(*data,row["mode"])
                test["independent"]=[stage(z)==v for z,v in zip((q,c,a),msg["stages"],strict=True)]
                test["terminal"]=a.tobytes()==bytes.fromhex(msg["activation"])
                require(row["stages"]==msg["stages"] and
                        sha(bytes.fromhex(msg["activation"]))==row["activation"],"output binding")
            checks.append(test)
            print(i,name,test.get("independent"),flush=True)
    attempt.finish(source=receipt_hash,predictions=r["predictions"],runtime=RUNTIME,checks=checks,
                   exact=all(all(t.get("independent",[])) and t.get("terminal",True) for t in checks))


if __name__=="__main__":
    main(*sys.argv[1:])
