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

io=c.load("v15-beta_io","76ba76a6ef733193866d0985a3370e21f2b43ac0506447e1e7391bc2d1d5c3b4")
rd=c.load("v15-radix","bef3701f93ba3d41c3a39c66ae4cf9d7f6a211b97d46433208c6580f9bd5ff8f")
TENSOR="02bab6a0eb77ad51435f77665d173876993d725ca3cd953f90c2b0754735db5e"
SEEDS=(17,0xDEADBEEF)


class Recorder(w.Link):
    def __init__(self,c,rig):
        super().__init__(c,rig)
        self.scales=[]

    def multiply(self,x,a,b,seed=17,off=False):
        y=super().multiply(x,a,b,seed,off)
        self.scales.append(dict(index=len(self.history)-1,scale=sum(w.fixed(t)[1] for t in (x,a,b)),
                                emitted=c.digest(y)))
        return y


def compare(actual,native):
    x,y=[np.ascontiguousarray(t,"<f4") for t in (actual,native)]
    def ordered(t):
        u=t.view("<u4")
        return np.where(u>>31,~u,u^0x80000000).astype(np.int64)
    ulp=abs(ordered(x)-ordered(y))
    return dict(**s.errors(x,y),max_ulp=int(ulp.max()),changed_words=int((ulp>0).sum()),
                equal_rows=int((ulp.max(1)==0).sum()),digest=c.digest(x))


def project(link,x,W):
    u,d,v=np.linalg.svd(W.astype(float),full_matrices=False)
    candidates={}
    metrics={}
    for rank in (16,12,6):
        a=u[:,:rank]*d[:rank]
        b=v[:rank]
        y,y2=[s.batches(link,x,a,b,seed,block=16) for seed in SEEDS]
        c.need(c.digest(y)==c.digest(y2),"SVD dependence on seed")
        tag="rank"+str(rank)
        candidates[tag]=y.astype("<f4")
        metrics[tag]=dict(rank=rank,discarded=float(sum(d[rank:]**2)/sum(d**2)),
            factor_bytes=4*(a.size+b.size),output=c.digest(y),seed_replay=c.digest(y2),
            vs_float_svd=s.errors(y,(x.astype(float)@a)@b))
        if rank==16:
            disabled=s.batches(link,x,a,b,17,True,block=16)
            c.need(not disabled.any(),"disabled")
        print("SVD",rank,c.digest(y))
    (out,meta),(repeat,again)=[rd.radix(link,x,W,k) for k in SEEDS]
    c.need(meta==again and c.digest(out)==c.digest(repeat),"integer dependence on seed")
    candidates["radix"]=out
    metrics["radix"]=dict(**meta,output=c.digest(out),seed_replay=c.digest(repeat))
    print("integer",meta)
    return candidates,metrics,disabled.astype("<f4"),d.tolist()


def protect(link,base,draft):
    index=len(link.history)
    values,events=zip(*(link.guard(base[i:i+16],draft[i:i+16],tol=0)
                         for i in range(0,len(base),16)))
    selected=np.vstack(values)
    rolled=np.concatenate(events)
    c.need(selected.tobytes()==base.tobytes(),"rollback bytes")
    c.need(np.array_equal(rolled,(base.view("<u4")!=draft.view("<u4")).any(1)),"guard decision")
    return selected,dict(index=index,rolled=int(rolled.sum()),accepted=int(len(base)-rolled.sum()),
                         draft=c.digest(draft),selected=c.digest(selected),base=c.digest(base))


def main(role,controller):
    _,rig,_,_=c.host(controller,"v15-beta",__file__)
    rig.worker=str(c.pin("v15-worker",io.EXE))
    if role=="check":
        print("pinned",s.ID,w.ELF,rig.minimum)
        return
    c.need(role=="beta","role")
    start=time.monotonic()
    link=Recorder(c,rig)
    rig.open_archive()
    W,h=io.tensor(rig)
    c.need(h==TENSOR,"weights")
    log=[]
    probes=io.probes()
    with io.worker(rig,False,log) as run:
        test=run(probes)
        c.need(c.digest(test[2])==c.REF,"archive conformance")
        ticket=s.claim(rig,role)
        g=c.objects(np.random.default_rng(151557),32)
        z=c.sensor(g,"A")
        normalized,native,final=run(z)
        c.need(c.digest(run(probes)[2])==c.REF,"native reset")
    x=(f.bf16(normalized).astype("<u4")<<16).view("<f4")
    raw=s.errors(normalized.astype(float)@W,native)
    rounded=s.errors(x.astype(float)@W,native)
    print("projection",raw["relative"],rounded["relative"])
    trials,meta,disabled,spectrum=project(link,x,W)
    trials["disabled"]=disabled
    meta["disabled"]={}
    controls={}
    for lane in [None,0,8,15]:
        proposal=native.copy()
        if lane is not None:
            proposal.view("<u4")[:,lane]^=1
        _,guard=protect(link,native,proposal)
        c.need(guard["rolled"]==(0 if lane is None else len(z)),"single ULP")
        controls[str(lane)]=guard
    selected={}
    for tag,proposal in trials.items():
        selected[tag],guard=protect(link,native,proposal)
        meta[tag].update(gate=compare(proposal,native),guard=guard)
        print("guard",tag,guard["rolled"])

    hidden={}
    with io.worker(rig,True,log) as run:
        c.need(c.digest(run(probes,test[1])[2])==c.REF,"probe replay")

        def intervene(v):
            norm,read,y=run(z,v)
            c.need(c.digest(norm)==c.digest(normalized) and c.digest(read)==c.digest(v),"gate provenance")
            return y

        for tag,proposal in trials.items():
            h0=hidden[tag]=intervene(proposal)
            h1=intervene(selected[tag])
            t=meta[tag]
            t.update(hidden=compare(h0,final),guarded=compare(h1,final))
            t["numerical"]=max(t["gate"]["relative"],t["hidden"]["relative"])<1e-4
            t["precise"]=t["numerical"] and t["gate"]["equal_rows"]==t["hidden"]["equal_rows"]==32
            t["compact"]=t.get("factor_bytes",32768)<32768 and t["precise"]
            print("final",tag,t["hidden"]["equal_rows"],t["hidden"]["relative"],t["guarded"]["equal_rows"])
        c.need(c.digest(run(probes,test[1])[2])==c.REF,"injected reset")
    for tag,value in hidden.items():
        _,meta[tag]["hidden_guard"]=protect(link,final,value)
    checks=dict(exact=meta["radix"]["precise"],sensitive=meta["disabled"]["hidden"]["equal_rows"]==0,
                rollback=all(m["guarded"]["equal_rows"]==32 for m in meta.values()),
                compact=any(m["compact"] for m in meta.values()))
    stats=rig.close()
    stats.pop("guest")
    c.need(not stats.pop("boots"),"other boots")
    s.finish(rig,ticket,role,start,controller=controller,tensor=h,offset=io.OFF,bytes=32768,
             subjects=c.digest(g),inputs=c.digest(z),pre=c.digest(normalized),rounded=c.digest(x),
             beta=c.digest(native),hidden=c.digest(final),spectrum=spectrum,log=log,probe=c.REF,
             reference=dict(fp32=raw,bf16=rounded),arms=meta,controls=controls,checks=checks,
             scales=link.scales,**link.seal(rig,s.ID,role),**stats)


if __name__=="__main__":
    main(*sys.argv[1:])
