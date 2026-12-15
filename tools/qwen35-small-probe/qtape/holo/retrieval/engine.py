"""CatCAS-only synchronized query branches. No source labels, decoder or targets."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace
import numpy as np

CAP="162771c84938cce90f8e0b445310322d489a03cb50846c1c7f9b6defb2ba91b2"
WORKER="bec920ebcf005829ac6eb127d5bc76480198a48ae6593e28df50330b89f4c1ed"
NAME="neo-q38-recall-20261215"


def capture():
    p=Path("bin")/("g-motioncap-"+CAP[:14])
    if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=CAP:
        raise ValueError("source")
    return SimpleNamespace(**runpy.run_path(str(p)))


@contextmanager
def worker(api,rig,log):
    get,send=rig.vm["read"],rig.vm["send"]
    need=api.need
    with rig.vm["process"]([str(api.pin("g-recover",WORKER)),"holo"]) as proc:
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
        print("loaded")
        def run(x,pos,flag=0):
            need(x.dtype==np.dtype("<f4") and x.shape==(1024,) and 0<=pos<=7,"input")
            if pos==0:
                rig.room()
            send(proc,struct.pack("<I",(flag<<24)+(pos<<16)+1024)+x.tobytes())
            values=np.frombuffer(get(proc,4*(1024+3*6144)),"<f4")
            need(get(proc,4)==struct.pack("<I",262144),"cells")
            s=np.frombuffer(get(proc,4*262144),"<f4")
            h=np.frombuffer(get(proc,4*1024),"<f4")
            need(all(np.isfinite(z).all() for z in (values,s,h)),"nonfinite")
            count["steps"]+=1
            return s,h,values[-6144:]
        yield run
        send(proc,bytes(4))
        need(proc.wait(timeout=30)==0 and not proc.stdout.read(1),"exit")


def prefix(f,seq,slot):
    bank=[]
    for pos,x in enumerate(seq[:7]):
        bank.append(f(x,pos,slot+1 if pos==6 else 0))
    return tuple(np.stack(z) for z in zip(*bank))


def query(f,x,slot,donor=None):
    return f(x,7,4+3*slot+(0 if donor is None else 1+donor))


def digest_bank(c,result):
    return [c.digest(z) for z in result]


def smoke(role,controller):
    c=capture()
    api,rig,run,a,tr,t,e,d=c.boot()
    c.need(role=="smoke" and api.pin("g-recallengine",controller).resolve()==Path(__file__).resolve(),"role")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    rng=np.random.default_rng(51117)
    z=rng.normal(size=(8,16))
    z/=np.linalg.norm(z,axis=1,keepdims=True)
    x=rig.session.c.sensor(z,"A")
    y=x.copy()
    y[[1,3]]*=-1
    log=[]
    attempt=api.Attempt(rig,NAME+"-engineering",controller)
    rig.open_archive()
    with worker(api,rig,log) as f:
        old,ref=rig.session.pr.public()
        for i,v in enumerate(rig.session.c.sensor(old[:4],"A")):
            c.need(f(v,0)[1].tobytes()==ref[i,1].tobytes(),"reference")
        history=[]
        for i,seq in enumerate([x,y]):
            prefix(f,seq,i)
            history.append(f(seq[-1],7))
        oracle=[]
        for i,seq in enumerate([x,y]):
            direct=query(f,seq[-1],i)
            same=query(f,seq[-1],i,i)
            changed=query(f,seq[-1],i,1-i)
            need=api.need
            need(digest_bank(c,history[i])==digest_bank(c,direct)==digest_bank(c,same),"branch parity")
            need(c.digest(changed[0])==c.digest(history[1-i][0]) and
                 c.digest(changed[1])!=c.digest(direct[1]),"swap")
            oracle.append([digest_bank(c,b) for b in (direct,same,changed)])
    attempt.finish(archive=rig.close_archive(),worker=WORKER,io=log,oracle=oracle)


if __name__=="__main__":
    smoke(*sys.argv[1:])
