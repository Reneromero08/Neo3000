"""Isolated long-sequence parity instrument. No challenge targets or receiver."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace
import numpy as np

NAME="neo-q38-untagged-20261215"
WORKER="ea30d0fa53cdbab31b2db465fc9d9e05d71281ee578610f95eabd8659166754a"
CAP="162771c84938cce90f8e0b445310322d489a03cb50846c1c7f9b6defb2ba91b2"


def boot():
    f=Path("bin")/("g-motioncap-"+CAP[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=CAP:
        raise ValueError("bindings")
    c=SimpleNamespace(**runpy.run_path(str(f)))
    return c,c.boot()


@contextmanager
def worker(api,rig,log):
    send,get=rig.vm["send"],rig.vm["read"]
    need=api.need
    with rig.vm["process"]([str(api.pin("g-unative",WORKER)),"inject"]) as proc:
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

        def step(i,key,payload=None):
            need(0<=i<576 and key.shape==(16,),"step")
            op=np.zeros((3,16,128),"<f4")
            if payload is None:
                op[0,8,:16]=key
            else:
                need(payload.shape==(32,),"tag-free")
                op[1,8,:16]=key
                op[2,8,:32]=payload
            if i%16==0:
                rig.room()
            send(proc,struct.pack("<I",(i<<16)+1024)+bytes(4096)+op.tobytes())
            raw=get(proc,4*(1024+6144))
            need(raw[-6144*4:]==op.tobytes() and get(proc,4)==struct.pack("<I",262144),"signal")
            s=np.frombuffer(get(proc,4*262144),"<f4").reshape(16,128,128)
            y=np.frombuffer(get(proc,4*2048),"<f4").reshape(16,128)
            g=np.frombuffer(get(proc,4*32),"<f4").reshape(2,16)
            need(not np.any(s[:8]) and not np.any(s[9:]) and not np.any(s[8,32:]) and
                 not np.any(s[8,:32,16:]) and not np.any(y[:8]) and not np.any(y[9:]) and
                 not np.any(y[8,32:]) and np.exp(g[0,8])==np.float32(1) and g[1,8]==.5 and
                 np.isfinite(s[8]).all() and np.isfinite(y).all(),"active subspace")
            count["steps"]+=1
            return s[8,:32,:16].copy(),y[8,:32].copy()
        yield step
        send(proc,bytes(4))
        need(proc.wait(timeout=30)==0 and not proc.stdout.read(1),"exit")


def dual(x):
    return np.where(abs(x)==.25,4*x,0.)


def execute(step,groups,correct):
    state=np.zeros((32,16))
    i=0
    results=[]
    maxima=np.zeros(2)
    for writes,queries in groups:
        for k,v in writes:
            key=k.astype(float)
            p=state@key
            u=dual(key)
            payload=p+2*(v-state@u) if correct else v
            new,out=step(i,key,payload)
            i+=1
            expected=state+.5*np.outer(payload-p,key)
            maxima[0]=max(maxima[0],np.max(abs(expected-new)))
            if np.any(out):
                raise ValueError("write leaked")
            state=new.astype(float)
        # Only this query reaches the actual native read. The scale undoes Q norm and head width.
        values=[]
        for q in queries:
            u=dual(q)
            new,y=step(i,u/2)
            i+=1
            if not np.array_equal(state,new):
                raise ValueError("destructive read")
            values.append(y.astype(float)*(2*np.sqrt(128)))
            maxima[1]=max(maxima[1],np.max(abs(state@u-values[-1])))
        results.append(values)
    return np.asarray(results),maxima


def synthetic():
    rng=np.random.default_rng(18637)
    k=np.zeros((4,16))
    k[:,:3]=.5
    k[:,3:7]=(1-2*np.eye(4))*.25
    old=0
    for end in (8,32,128,512):
        def stream(n):
            for _ in range(n):
                yield k[rng.integers(4)],rng.normal(0,.11,32)
        yield stream(end-old),k
        old=end


def pilot(role,controller):
    c,env=boot()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role=="pilot" and api.pin("g-unat",controller).resolve()==Path(__file__).resolve(),"role")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    att=api.Attempt(rig,NAME+"-pilot",controller)
    rig.open_archive()
    log=[]
    with worker(api,rig,log) as step:
        z,err=execute(step,synthetic(),True)
        trial=[]
        expected={}
        for stream,q in synthetic():
            for k,v in stream:
                expected[k.tobytes()]=v
            # A key may not yet have a value.
            trial.append([expected.get(k.tobytes(),np.zeros(32)) for k in q])
        gap=float(np.max(abs(z-trial)))
    att.finish(archive=rig.close_archive(),worker=WORKER,io=log,maximum=err.tolist(),gap=gap)


if __name__=="__main__":
    pilot(*sys.argv[1:])
