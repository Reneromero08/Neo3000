"""Independent causal MPNet donor, then a separate input-blind frozen decoder."""
import math
from pathlib import Path
import hashlib
import sys
import runpy
from types import SimpleNamespace
import numpy as np

CAP = "162771c84938cce90f8e0b445310322d489a03cb50846c1c7f9b6defb2ba91b2"
WITNESS = "f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"


def get_capture():
    f=Path("bin")/("g-motioncap-"+CAP[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=CAP:
        raise ValueError("capture pin")
    return SimpleNamespace(**runpy.run_path(str(f)))


def causal(w,x):
    """Four original blocks and an added triangular mask. Exact distance buckets 0..7."""
    n,t,d=x.shape
    if t>8 or t<1 or d!=768:
        raise ValueError("sequence")
    def norm(x,k):
        z=x-x.mean(-1,keepdims=True)
        return z/np.sqrt((z*z).mean(-1,keepdims=True)+1e-5)*w[k+".weight"]+w[k+".bias"]
    def linear(x,k):
        return np.einsum("...d,hd->...h",x,w[k+".weight"],dtype=np.float64)+w[k+".bias"]
    h=norm(x.astype(float)+w["embeddings.position_embeddings.weight"][2:2+t],"embeddings.LayerNorm")
    lag=np.arange(t)[:,None]-np.arange(t)
    bias=w["encoder.relative_attention_bias.weight"][np.maximum(lag,0)].transpose(2,0,1)
    for i in range(4):
        p=f"encoder.layer.{i}."
        key=p+"attention.attn."
        q,k,v=[linear(h,key+name).reshape(n,t,12,64).transpose(0,2,1,3) for name in "qkv"]
        logit=np.where(lag>=0,q@k.swapaxes(2,3)/8.+bias,-np.inf)
        prob=np.exp(logit-logit.max(-1,keepdims=True))
        mix=(prob/prob.sum(-1,keepdims=True)@v).transpose(0,2,1,3).reshape(h.shape)
        y=norm(h+linear(mix,key+"o"),p+"attention.LayerNorm")
        a=linear(y,p+"intermediate.dense")
        cdf=np.fromiter(map(math.erfc,(-a/math.sqrt(2)).flat),float,count=a.size).reshape(a.shape)
        h=norm(y+linear(.5*a*cdf,p+"output.dense"),p+"output.LayerNorm")
    return h


def reference(w,x):
    """Position-wise recurrence with a growing cache, separate normalization and GELU."""
    def ln(y,k):
        return (y-np.mean(y))/math.sqrt(float(np.var(y))+1e-5)*w[k+".weight"]+w[k+".bias"]
    def aff(y,k):
        return w[k+".weight"]@y+w[k+".bias"]
    cache=[[] for _ in range(4)]
    rows=[]
    for t,v in enumerate(x):
        h=ln(v.astype(float)+w["embeddings.position_embeddings.weight"][2+t],"embeddings.LayerNorm")
        for i,memory in enumerate(cache):
            p=f"encoder.layer.{i}."
            key=p+"attention.attn."
            q,k,z=[aff(h,key+name).reshape(12,64) for name in "qkv"]
            memory.append((k,z))
            scores=np.array([(q*a).sum(1)*.125+w["encoder.relative_attention_bias.weight"][t-j]
                             for j,(a,_) in enumerate(memory)])
            weights=np.exp(scores-scores.max(0))
            mix=sum(u[:,None]*b for u,(_,b) in zip(weights/weights.sum(0),memory))
            h=ln(h+aff(mix.ravel(),key+"o"),p+"attention.LayerNorm")
            f=aff(h,p+"intermediate.dense")
            act=np.array([v*(.5+.5*math.erf(v/np.sqrt(2.))) for v in f])
            h=ln(h+aff(act,p+"output.dense"),p+"output.LayerNorm")
        rows.append(h)
    return np.array(rows)


def donor(c,api,rig,run,a,t,e,attempt):
    cam=api.load("g-study",e.STUDY).Camera(api,rig,"D")
    c.need(cam.sha==a.MP,"MPNet")
    p,record=run.load_map(a,t,e,c.MAP)
    x=c.source(api)
    raw=cam.sensor(x).reshape(-1,8,768)
    checks=[]
    out=[]
    for i in range(0,len(raw),20):
        rig.room()
        y=causal(cam.w,raw[i:i+20])
        if i in (0,120,360,580):
            r=reference(cam.w,raw[i])
            err=float(abs(r-y[0]).max())
            singleton=float(abs(a.reference(cam.w,raw[i,:1])-y[0,:1]).max())
            c.need(max(err,singleton)<1e-9,"causal reference")
            checks.append([i,err,singleton])
        out.append(y)
        if i%100==0:
            print("MPNet",i)
    h=np.vstack(out).reshape(-1,768)
    c.need(np.isfinite(h).all(),"finite")
    for group in h.reshape(120,5,8,768):
        c.compact(group)
    z=h-p["center"]
    j=e.project(rig.session.w,z,p)+p["mean"]
    err=rig.session.errors(j,z@p["basis"]@p["emit"]+p["mean"])
    c.need(err["max"]<2e-5,"MPNet projection")
    attempt.finish(inputs=c.SOURCE,model=a.MP,hidden=c.digest(h),references=checks,
                   alignment=c.MAP,mapping=record["mapping"],error=err,
                   wire=c.store(api,rig,"mwire",j=j),wire_bytes=c.digest(j),rows=len(j))


def decode(c,api,rig,run,a,tr,t,e,d,attempt,wires):
    p,r=run.frozen(a,tr,t,e)
    w=api.load("g-witness",WITNESS)
    values={}; errors={}
    for name,seal in zip(("q","m"),wires,strict=True):
        j=t.arrays(e,c.ID+"-"+name+"wire",seal)["j"]
        c.need(j.shape==(4800,32),"message size")
        j.setflags(write=False)
        y=d.predict(j,p)
        reference_y=w.reference(j,p)
        errors[name]={k:float(np.max(abs(y[k]-reference_y[k]))) for k in ("linear","residual")}
        c.need(max(errors[name].values())<1.e-11,"readout")
        for k,z in (("j",j),("linear",y["linear"]),("residual",y["residual"])):
            values[name+"_"+k]=z.reshape(120,5,8,-1)
    run.check_frozen(a,t,e,p,r)
    attempt.finish(package=a.PACKAGE,decoder=a.DECODER,fit=a.FIT,count=r["count"],
                   arrays=a.hashes(p),reference=errors,wires=wires,
                   predictions=c.store(api,rig,"predictions",**values),
                   hashes={k:c.digest(v) for k,v in values.items()})


def main(role,controller,*wires):
    c=get_capture()
    api,rig,run,a,tr,t,e,d=c.boot()
    c.need(api.pin("g-motiontransfer",controller).resolve()==Path(__file__).resolve(),"entry")
    mask=["models", "relay/neo-guarded-j-20261215-parameters.npz"]
    if role=="mpnet":
        mask += [a.MASK[0]]
    else:
        c.need(role=="decode" and len(wires)==2,"decoder")
        mask += ["bin/g-motionx-"+c.SOURCE[:14],"bin/g-mpnet-"+a.MP[:14],
                 "relay/"+c.ID+"-native.npz","relay/"+a.ID+"-map.npz"]
    a.masked(mask)
    attempt=api.Attempt(rig,c.ID+"-"+role,controller)
    attempt.record.update(masked=mask,source_code=CAP)
    if role=="mpnet":
        donor(c,api,rig,run,a,t,e,attempt)
    else:
        decode(c,api,rig,run,a,tr,t,e,d,attempt,wires)


if __name__=="__main__":
    main(*sys.argv[1:])
