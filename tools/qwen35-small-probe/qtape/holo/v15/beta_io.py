from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

SESSION="9ad8da91539f05fa109aeb3a7cdec75d2e7ad4e808f237339e49dd4c5f7ed20b"
src=Path("bin")/("v15-session-"+SESSION[:14])
if src.is_symlink() or hashlib.sha256(src.read_bytes()).hexdigest()!=SESSION:
    raise ValueError("session")
s=type(sys)("session")
SourceFileLoader("session",str(src)).exec_module(s)
c,w,f,br,nn=s.c,s.w,s.f,s.br,s.nn

from contextlib import contextmanager
import struct
import subprocess

EXE="bcfd5775670f16a9237087f2dba9c2a891cd7ee1f8e544a88ede39ec241dee8c"
DESCRIPTOR=b"blk.0.ssm_beta.weight"+struct.pack("<IQQIQ",2,1024,16,30,508694656)
OFF=10961696+508694656


def tensor(rig):
    c.need(rig.reader.read_at(10943168,len(DESCRIPTOR))==DESCRIPTOR,"BF16 descriptor")
    raw=rig.reader.read_at(OFF,32768)
    W=(np.frombuffer(raw,"<u2").astype("<u4")<<16).view("<f4").reshape(16,1024)
    c.need(np.isfinite(W).all() and f.bf16(W).tobytes()==raw,"tensor")
    return W.T.copy(),c.sha(raw)


@contextmanager
def worker(rig,inject,log):
    send,get=rig.vm["send"],rig.vm["read"]
    mode="inject" if inject else "holo"
    with rig.vm["process"]([rig.worker,mode]) as proc:
        reads=total=0
        while True:
            offset,n=struct.unpack("<II",get(proc,8))
            if offset==0xffffffff:
                c.need(n==1024,"handshake")
                break
            total+=n
            reads+=1
            c.need(0<n<=1<<20 and total<rig.reader.size*3,"read budget")
            if reads%1024==0:
                rig.room()
            send(proc,rig.reader.read_at(offset,n))
        c.need((reads,total)==(23464,1537627008),"archive access")
        record=dict(mode=mode,reads=reads,streamed=total,rows=0)
        log.append(record)
        print("loaded",mode,flush=True)

        def run(x,trial=None):
            c.need(x.shape[1:]==(1024,) and ((trial is not None)==inject),"mode")
            if inject:
                c.need(trial.shape==(len(x),16) and np.isfinite(trial).all(),"state")
            rows=[]
            for i,z in enumerate(x):
                if i%8==0:
                    rig.room()
                data=struct.pack("<I",1024)+z.astype("<f4").tobytes()
                if inject:
                    data+=trial[i].astype("<f4").tobytes()
                send(proc,data)
                rows.append(np.frombuffer(get(proc,2064*4),"<f4"))
                record["rows"]+=1
            out=np.stack(rows)
            c.need(np.isfinite(out).all(),"nonfinite")
            if inject:
                c.need(out[:,1024:1040].tobytes()==trial.astype("<f4").tobytes(),"external gate")
            return out[:,:1024],out[:,1024:1040],out[:,1040:]

        yield run
        send(proc,bytes(4))
        c.need(proc.wait(timeout=30)==0 and not proc.stdout.read(1),"worker exit")


def probes():
    return np.random.default_rng(120815).normal(0,.02,(6,1024)).astype("<f4")


def main(role,controller):
    _,rig,_,_=c.host(controller,"v15-beta_io",__file__)
    rig.worker=str(c.pin("v15-worker",EXE))
    subprocess.run([rig.worker,"--check"],check=True)
    c.need(role=="preflight","preflight only")
    rig.open_archive()
    _,h=tensor(rig)
    print("BF16",h)
    log=[]
    with worker(rig,False,log) as run:
        x,b,y=run(probes())
        print("historical",c.digest(y))
        c.need(c.digest(y)==c.REF,"archived final states")
    with worker(rig,True,log) as run:
        x2,b2,y2=run(probes(),b)
        c.need(c.digest(x2)==c.digest(x) and c.digest(y2)==c.REF,"reinjection")
        c.need(c.digest(run(probes(),np.zeros_like(b))[2])!=c.REF,"inert")
    print("preflight",log,rig.close()["peak"])


if __name__=="__main__":
    main(*sys.argv[1:])
