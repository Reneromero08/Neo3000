"""Continuous first-block memory port. Synthetic engineering only on direct invocation."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace

import numpy as np

ID="neo-q38-address-20261215"
BASE="0d1b0a8fdcc16dd5afdcb260667d6e869d85e707cde1df4e5d00df2e8eb8e606"
TAP="56e6e8f3744dcb55d1a829ffc22018f23399b2285cfb65d7250111d5411d3717"


def contact():
    f=Path("bin")/("g-recallcontact-"+BASE[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=BASE:
        raise ValueError("base")
    return SimpleNamespace(**runpy.run_path(str(f)))


def program(keys,values,queries):
    """Explicit WRITE, HOLD and two consecutive READs. No learnable parameters."""
    n=len(keys)
    if n not in (2,3) or values.shape!=(n,32) or queries.shape!=(2,16):
        raise ValueError("protocol")
    ops=np.zeros((n+3,3,16,128),"<f4")
    ops[:n,1,:,:16]=keys[:,None,:]
    ops[:n,2,:,:32]=values[:,None,:]
    ops[:n,2,:,32:35]=np.eye(3)[:n,None,:]
    ops[-2:,0,:,:16]=queries[:,None,:]
    if not np.isfinite(ops).all():
        raise ValueError("signal")
    return ops


@contextmanager
def worker(api,rig,log):
    send,get=rig.vm["send"],rig.vm["read"]
    need=api.need
    with rig.vm["process"]([str(api.pin("g-addresstap",TAP)),"inject"]) as proc:
        reads=total=0
        while True:
            offset,n=struct.unpack("<II",get(proc,8))
            if offset==0xffffffff:
                need((reads,total,n)==(23464,1537627008,1024),"archive")
                break
            reads+=1
            total+=n
            need(0<n<=1<<20 and total<=1537627008 and reads<=23464,"read budget")
            if not reads%1024:
                rig.room()
            send(proc,rig.reader.read_at(offset,n))
        count=dict(reads=reads,bytes=total,steps=0)
        log.append(count)
        print("loaded",flush=True)

        def run(ops):
            rig.room()
            for i,op in enumerate(ops):
                need(op.shape==(3,16,128) and op.dtype==np.dtype("<f4") and i<8,"layout")
                send(proc,struct.pack("<I",(i<<16)+1024)+bytes(4096)+op.tobytes())
                raw=get(proc,4*(1024+6144))
                need(raw[-6144*4:]==op.tobytes(),"signal")
                need(get(proc,4)==struct.pack("<I",262144),"state cells")
                state=np.frombuffer(get(proc,4*262144),"<f4").reshape(16,128,128)
                out=np.frombuffer(get(proc,4*2048),"<f4").reshape(16,128)
                gates=np.frombuffer(get(proc,4*32),"<f4").reshape(2,16)
                need(all(np.isfinite(z).all() for z in (state,out,gates)),"finite")
                count["steps"]+=1
                yield state,out,gates
        yield run
        send(proc,bytes(4))
        need(proc.wait(timeout=30)==0 and not proc.stdout.read(1),"exit")


def smoke(mode,controller):
    u=contact()
    c=u.engine().capture()
    api,rig,driver,a,tr,t,e,d=c.boot()
    c.need(mode=="smoke" and api.pin("g-addressport",controller).resolve()==Path(__file__).resolve(),"entry")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    rng=np.random.default_rng(82862)
    x,y=np.linalg.qr(rng.normal(size=(16,2)))[0].T
    z=.75*x+np.sqrt(1-.75**2)*y
    v=rng.normal(size=(3,32))
    att=api.Attempt(rig,ID+"-engineering",controller)
    rig.open_archive()
    log=[]
    records=[]
    with worker(api,rig,log) as run:
        for keys in [np.stack((x,y)),np.stack((x,z,x))]:
            ops=program(keys,v[:len(keys)],keys[:2])
            history=list(run(ops))
            record=[]
            for i,(s,r,g) in enumerate(history):
                q=ops[i,0,0].astype(float)
                checks=[float(abs((m@q)/np.sqrt(128)-r).max()) for m in [s,s.transpose(0,2,1)]]
                record.append(dict(direction=checks,output=c.digest(r),state=c.digest(s),
                              peak=float(abs(s).max()),tags=r[:,32:35].tolist()))
            print("directions",[a["direction"] for a in record],"gates",g.tolist())
            records.append(record)
        c.need(all(c.digest(s)==r["state"] and c.digest(o)==r["output"]
                   for (s,o,g),r in zip(run(ops),record,strict=True)),"repeatability")
    att.finish(archive=rig.close_archive(),worker=TAP,io=log,records=records,gates=g.tolist())


if __name__=="__main__":
    smoke(*sys.argv[1:])
