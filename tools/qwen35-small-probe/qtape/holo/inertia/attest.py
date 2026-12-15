"""CatCAS evidence check only. No network, model, decoder, guest or input key."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import runpy
import struct
import sys
import numpy as np

CAP="162771c84938cce90f8e0b445310322d489a03cb50846c1c7f9b6defb2ba91b2"


def mark(seed):
    h=hashlib.sha256()
    for _ in range(4096):
        seed=(1664525*seed+1013904223)&0xffffffff
        h.update(seed.to_bytes(4,"little"))
    return h.hexdigest()


def packet(api,arm,g,x):
    key=arm["packet"]
    seed,mode=arm["seed"],arm["mode"]
    path=Path("runs")/("v12-"+key+".holo")
    raw=path.read_bytes()
    payload=raw[64:]
    api.need(not path.is_symlink() and api.sha(raw)==key and len(raw)==arm["size"]==394464 and
             struct.unpack_from("<8s4I32s2I",raw)==(b"HOLO140\0",1,162,0,len(payload),
             hashlib.sha256(payload).digest(),seed,0),"envelope")
    api.need(struct.unpack_from("<8I",payload)==(0x3833514e,1,mode,8,6144,192,32,20) and
             list(struct.unpack_from("<192I",payload,32))==g and
             payload[800:-384]==x.tobytes(),"pulse and group provenance")
    b,a,c=np.frombuffer(payload[-384:],"<i4").reshape(3,32).astype(np.int64)
    api.need(max(abs(y).max() for y in (a,b,c))<2**28,"bounds")
    w=np.outer(b,a+c)-np.outer(a+c,b)
    delta=(x[0].view("<u4")^x[1].view("<u4"))[:,g].copy()
    if mode:
        w.fill(0)
        delta.fill(0)
    tag=mark(seed)
    msg=dict(opcode=162,initrd_sha256=key,sha_tape_before=tag,sha_tape_after=tag,
             tape_restored_exact=True,error=7 if mode==2 else 0)
    if mode!=2:
        msg.update(delta=delta.tobytes().hex(),wedge=w[np.triu_indices(32,1)].tobytes().hex())
    api.need(api.sha(api.encode(msg))==arm["receipt"],"readback")
    return api.sha(payload[-384:])


def main(role,controller,seal):
    p=Path("bin")/("g-motioncap-"+CAP[:14])
    if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=CAP:
        raise ValueError("capture")
    c=SimpleNamespace(**runpy.run_path(str(p)))
    api,rig,run,a,tr,t,e,d=c.boot()
    api.need(role=="attest" and api.pin("g-motionaudit",controller).resolve()==Path(__file__).resolve(),"entry")
    a.masked(["models",a.MASK[0],"bin/g-mpnet-"+a.MP[:14],"bin/g-motionx-"+c.SOURCE[:14]])
    att=api.Attempt(rig,c.ID+"-attest",controller)
    def record(s,h):
        return json.loads(t.read(e,c.ROOT/(c.ID+"-"+s+".json"),h))
    tape=record("tape",seal)
    q=record("qwen",tape["qwen"])
    comm=record("community",tape["mechanism"])
    groups=record("groups",comm["groups"])["groups"]
    native=t.arrays(e,c.ID+"-native",q["native"])
    act,hidden=native["act"],native["hidden"]
    worst=0.
    for i,row in enumerate(q["rows"]):
        rig.room()
        api.need(c.digest(act[i])==row["activation"] and c.digest(hidden[i])==row["hidden"],"capture")
        x=hidden[i].astype(float)
        z=np.vstack([x[0],x[1:,3:].reshape(20,-1)])
        tri=np.triu_indices(28,1)
        ns=np.sqrt((z*z).sum(1))
        gram=np.einsum("ik,jk->ij",z,z)/np.outer(ns,ns)
        worst=max(worst,float(abs(gram[tri]-row["hidden_gram"]).max()))
        for y in act[i,1:]:
            api.need(y[:3].tobytes()==act[i,0,:3].tobytes() and
                     y[7].tobytes()==act[i,0,7].tobytes(),"pulse support")
    api.need(worst<1e-12,"hidden gram")
    for row in comm["rows"]:
        i=row["i"]
        clean,pulse=act[i,:2]
        ref=row["arms"]["clean"]
        api.need(c.digest(hidden[i,0])==ref["hidden"] and native["states"][i,-1].tobytes().hex()
                 ==ref["final_state"],"clean state")
        for name,ids in zip(comm["order"],[[],range(6144),sorted(set(range(6144))-set(groups[0])),*groups],
                            strict=True):
            mask=np.zeros(6144,bool)
            mask[list(ids)]=True
            rebuilt=np.where(mask,pulse,clean)
            api.need(c.digest(rebuilt)==row["arms"][name]["signal"],"signal provenance")
    locks=[]
    for row in tape["rows"]:
        rig.room()
        locks.append([packet(api,r,groups[0],act[row["i"],:2]) for r in row["arms"]])
    att.finish(tape=seal,coordinates=locks,hidden_gram_max=worst,histories=len(q["rows"]),
               rebuilt_signals=6*len(comm["rows"]),packets=sum(map(len,locks)))


if __name__=="__main__":
    main(*sys.argv[1:])
