"""Offline conventional oracle. Compare guest output with a clean table and direct XOR."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE.parent/"natural"))
import protocol as p
from protocol import check
import wire as w


def lookup(keys,queries):
    return ((queries[:,None].astype("i8")-keys)**2).sum(-1).argmin(1)


def solve(k,v,q):
    take=np.tile(np.arange(16),(8,1))
    ans=[]
    ids=[]
    for s,cue in enumerate(q):
        route=lookup(k,cue)
        rows=v[route]
        take=np.take_along_axis(take,rows[:,16:],1)
        y=rows[:,:16] if s<2 else np.take_along_axis(rows[:,:16],take,1)
        ids.append(route)
        ans.append(y)
    return np.stack(ids),np.stack(ans)


def live(raw,k,v):
    t=np.frombuffer(raw[:8192],"<u4").reshape(64,32).copy()
    for j in range(64):
        rows=v[(k[:,j%32] & (1<<(j//32)))!=0]
        t[j]^=np.bitwise_xor.reduce(rows.view("<u4"),axis=0)
    return sha256(t.tobytes()+raw[8192:]).digest()


def audit(seed,pad,jobs,fault=0,exe=None,corrupt=None):
    raw=w.seed_bytes(seed)
    dirty=w.marked(raw,pad)
    owner=sha256(dirty).digest()
    before=sha256(raw).digest()
    body=p.config(len(jobs),fault)
    pin=sha256(struct.pack("<8s4I32sII",b"HOLO140",1,165,0,len(body),sha256(body).digest(),seed,0)+body).digest()
    payload=raw+body+pin+pad
    output=b"R"+pin+before+b"D"+owner
    logs=[]
    err=[0,11,2][fault]
    indices=[]
    for k,v,q,y in jobs:
        tx=p.start(k,v)
        h=live(dirty,k,v)
        rx=b""
        if corrupt:
            if corrupt=="digest":
                tx=tx[:2079]+bytes([tx[2079]^1])
                err=4
            if corrupt=="rank":
                k=k.copy()
                k[0]=k[1]
                tx=w.packed(k.tobytes())+tx[2080:2144]
                err=3
            if corrupt=="permutation":
                row=v[0].copy()
                row[-1]=row[-2]
                tx=tx[:2144]+w.packed(row.tobytes())
                err=6
            if corrupt=="expectation":
                tx=tx[:2080]+w.packed(bytes(32))+tx[2144:]
                err=11
        elif fault!=1:
            idx,values=solve(k,v,q)
            indices.append(idx)
            rx=b"H"+h
            for j in range(1 if fault==2 else 3):
                check(y is None or np.array_equal(values[j],y[j]),"compact disagreement")
                tx+=b"".join(w.packed(r.tobytes()) for r in q[j])
                rx+=b"Y"+values[j].astype("<i4").tobytes()
        rx+=b"Z"+owner
        logs.append(dict(tx=sha256(tx).hexdigest(),rx=sha256(rx).hexdigest(),state=h.hex() if len(rx)>33 else None))
        payload+=tx
        output+=rx
    output+=b"F"
    receipt=dict(opcode=165,initrd_sha256=pin.hex(),sha_tape_before=before.hex(),sha_tape_after=before.hex(),
                 tape_restored_exact=True,loans=0 if err else len(jobs),error=err)
    if exe:
        proc=subprocess.run([exe],input=payload+pad,capture_output=True,timeout=20)
        check(proc.returncode==(3 if err else 0) and not proc.stderr,str(proc.stderr[:250]))
        check(proc.stdout.startswith(output+b"QEMU_JSON_BEGIN\n"),"host wire")
        check(json.loads(proc.stdout[len(output):].splitlines()[1])==receipt,"host receipt")
    return dict(seed=seed,owner=owner.hex(),history=logs,receipt=receipt),indices


if __name__=="__main__":
    job=(*p.pilot(),None)
    pad=np.random.default_rng(88).bytes(8192)
    for fault in (0,1,2):
        print("error",audit(17,pad,[job],fault,sys.argv[1])[0]["receipt"]["error"])
    for name in ("digest","rank","permutation","expectation"):
        print(name,audit(17,pad,[job],0,sys.argv[1],name)[0]["receipt"]["error"])
    audit(37,bytes(8192),[job]*12,0,sys.argv[1])
    print("OK 8 sanitized checks including 12 successive loans")
