"""CatCAS continuous input, state and prefix capture. Does not receive the key."""
from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
from types import ModuleType

import numpy as np

ID = "neo-q38-20261215"
WORKER = "288b62688bd3346ba76cbf40ac7d32193c710c8c572fbf71f87d82d85628e135"
RUN = "f694c01667288afded2a965a63f33d278caa912d15edb68688be9f5f31be2cc6"
SOURCE = "5921e48436f709526bee7acaed215588bf7fe76f07930eefa501c915f584b052"
MAP = "b99071e557b1edcc1da76c5b20f08642449e310ecb1a1db352804e61cd0fc8e4"
ROOT = Path("relay")


def need(check, label):
    if not check:
        raise ValueError(label)


def digest(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def boot():
    p = Path("bin")/("g-cross_run-"+RUN[:14])
    data = p.read_bytes()
    need(not p.is_symlink() and hashlib.sha256(data).hexdigest()==RUN,"driver")
    run = ModuleType("runner")
    exec(compile(data,str(p),"exec"),run.__dict__)
    a,tr,t,e,api,d = run.boot()
    return api,api.Rig(),run,a,tr,t,e,d


def source(api):
    x=np.frombuffer(api.pin("g-motionx",SOURCE).read_bytes(),"<f8").reshape(120,5,8,16)
    need(np.isfinite(x).all() and abs(np.linalg.norm(x,axis=-1)-1).max()<1e-12,"observation")
    need(np.array_equal((x!=x[:,:1]).any(-1),np.broadcast_to(
         (np.arange(5)[:,None]!=0)&(np.arange(8)==3),(120,5,8))),"pulse support")
    return x


def store(api,rig,tag,**bank):
    buf=io.BytesIO()
    np.savez(buf,**bank)
    data=buf.getvalue()
    path=ROOT/(ID+"-"+tag+".npz")
    rig.svc["durable_write"](path,data)
    need(api.sha(path.read_bytes())==api.sha(data),"store")
    return api.sha(data)


@contextmanager
def worker(api,rig,inject,log):
    send,get=rig.vm["send"],rig.vm["read"]
    mode="inject" if inject else "holo"
    with rig.vm["process"]([str(api.pin("g-motion",WORKER)),mode]) as proc:
        reads=total=0
        while True:
            offset,n=struct.unpack("<II",get(proc,8))
            if offset==0xffffffff:
                need(n==1024,"handshake")
                break
            reads+=1
            total+=n
            need(0<n<=1<<20 and total<=1537627008 and reads<=23464,"archive budget")
            if not reads%1024:
                rig.room()
            send(proc,rig.reader.read_at(offset,n))
        need((reads,total)==(23464,1537627008),"HOLO read")
        entry=dict(mode=mode,reads=reads,sent=total,steps=0)
        log.append(entry)
        print("loaded",mode)

        def forward(x,signal=None):
            need(x.shape[1:]==(1024,) and 1<=len(x)<=8 and x.dtype==np.dtype("<f4") and
                 inject==(signal is not None) and (not inject or
                 (signal.shape==(len(x),6144) and signal.dtype==x.dtype)),"worker input")
            states=[]; hidden=[]; active=[]
            rig.room()
            for i,v in enumerate(x):
                data=struct.pack("<I",(i<<16)+1024)+v.tobytes()
                if inject:
                    data+=signal[i].tobytes()
                send(proc,data)
                raw=get(proc,4*(1024+(1 if inject else 3)*6144))
                act=np.frombuffer(raw[-6144*4:],"<f4")
                need(not inject or act.tobytes()==signal[i].tobytes(),"patch mismatch")
                active.append(act)
                cells,=struct.unpack("<I",get(proc,4))
                need(0<cells<=1048576 and entry.setdefault("cells",cells)==cells,"state shape")
                states.append(np.frombuffer(get(proc,cells*4),"<f4"))
                hidden.append(np.frombuffer(get(proc,4096),"<f4"))
                entry["steps"]+=1
            arrays=tuple(np.stack(z) for z in (states,hidden,active))
            need(all(np.isfinite(z).all() for z in arrays),"finite response")
            return arrays

        yield forward
        send(proc,bytes(4))
        need(proc.wait(timeout=30)==0 and not proc.stdout.read(1),"worker close")


def compact(z):
    # Identical prehistory for each pulse. Retain one copy.
    need(all(z[0,:3].tobytes()==a[:3].tobytes() for a in z[1:]),"acausal prefix")
    return np.concatenate([z[0],*z[1:,3:]])


def gram(rows):
    x=rows.astype(float)
    x/=np.linalg.norm(x,axis=1,keepdims=True)
    g=x@x.T
    need(np.isfinite(g).all() and abs(np.diag(g)-1).max()<1.e-10,"gram")
    return g


def indices():
    return np.triu_indices(28,1)


def capture(api,rig,e,attempt):
    x=source(api)
    c=rig.session.c
    s=api.load("g-study",e.STUDY)
    p,info=s.parameters(api,e.CAL)
    old,ref=rig.session.pr.public()
    probe=c.sensor(old[:4],"A")
    rig.open_archive()
    log=[]; rows=[]; states=[]; hidden=[]; signals=[]
    with worker(api,rig,False,log) as forward:
        for i,z in enumerate(probe):
            need(forward(z[None])[1].tobytes()==ref[i,1].tobytes(),"prefix reference")
        print("reference checked")
        for i,case in enumerate(x):
            seqs=c.sensor(case,"A")
            st,h,act=[np.stack(group) for group in zip(*(forward(r) for r in seqs))]
            need(all(a.tobytes()==act[0,-1].tobytes() for a in act[:,-1]),"convolution tail")
            gs=gram(compact(st))
            gh=gram(compact(h))
            # Retain norms as well as the direction of the state.
            rows.append(dict(state=digest(st),hidden=digest(h),activation=digest(act),
                             state_norm=np.linalg.norm(compact(st).astype(float),axis=1).tolist(),
                             state_gram=gs[indices()].tolist(),hidden_gram=gh[indices()].tolist()))
            states.append(np.stack([np.frombuffer(hashlib.sha256(z.tobytes()).digest(),"u1")
                                    for z in st[0]]))
            hidden.append(h)
            signals.append(act)
            if i%12==0:
                print("row",i)
            if i in (0,24,72,119):
                repeat=forward(seqs[0])
                need(all(v.tobytes()==u[0].tobytes() for v,u in zip(repeat,(st,h,act))),"late reset")
        for i,z in enumerate(probe):
            need(forward(z[None])[1].tobytes()==ref[i,1].tobytes(),"late reference")
    archive=rig.close_archive()
    y=np.stack(hidden)
    z=e.center(y.reshape(-1,1024),p)
    j=e.project(rig.session.w,z,p)
    error=rig.session.errors(j,z.astype(float)@p["basis"]@p["emit"])
    need(error["max"]<2e-5,"wire")
    archive_hash=store(api,rig,"native",hidden=y,act=np.stack(signals),states=np.stack(states))
    wire=store(api,rig,"qwire",j=j)
    attempt.finish(archive=archive,worker=WORKER,calibration=e.CAL,inputs=SOURCE,io=log,
                   public=8,replays=4,observations=4800,rows=rows,native=archive_hash,wire=wire,
                   error=error,wire_bytes=digest(j),frame=info["parameters"])


def main(role,controller):
    api,rig,run,a,tr,t,e,d=boot()
    need(api.pin("g-motioncap",controller).resolve()==Path(__file__).resolve(),"controller")
    if role=="check":
        source(api)
        api.pin("g-motion",WORKER)
        p,r=run.frozen(a,tr,t,e)
        run.load_map(a,t,e,MAP)
        run.check_frozen(a,t,e,p,r)
        print("ready",a.PACKAGE)
        return
    need(role=="qwen","role")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    attempt=api.Attempt(rig,ID+"-qwen",controller)
    capture(api,rig,e,attempt)


if __name__=="__main__":
    main(*sys.argv[1:])
