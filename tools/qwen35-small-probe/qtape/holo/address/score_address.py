"""Prospective paired scores, decision audit and frame bootstrap. Never fit parameters."""
import json
import math
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import seal
import material as m
import protocol as pr
import audit
from seal import need

CELLS=("clean","overlap","rewrite","joint")
N=m.N
TOL=1.e-10


def decision(x):
    need(np.isfinite(x).all(),"finite margin")
    return np.where(x>TOL,1.,np.where(x< -TOL,0.,.5))


def draws(n):
    rng=np.random.default_rng(38771)
    return rng.integers(0,n,(50000,n))


def interval(v,idx):
    n=len(v)
    need(idx.shape==(50000,n),"bootstrap")
    vals=v[idx].mean(1)
    lo,a,b=np.quantile(vals,[.00625,.025,.975])
    return dict(mean=float(v.mean()),ci95=[float(a),float(b)],lower=float(lo))


def gate(x,y,idx):
    delta=x-y
    pos=int((delta>0).sum())
    neg=int((delta<0).sum())
    n=pos+neg
    prob=sum(math.comb(n,k) for k in range(pos,n+1))/2**n
    stats=interval(delta,idx)
    passed=x.mean()>=.75 and delta.mean()>=.05 and prob<.05/8 and stats["lower"]>0
    return dict(**stats,better=pos,worse=neg,tied=len(x)-n,p=prob,passed=bool(passed))


def layout(z):
    dim=z.shape[-1]
    need(z.shape==(N*71,dim),"row count")
    v,u,r,f=np.split(z,np.array([3,7,55])*N)
    return (v.reshape(N,3,dim),u.reshape(N,2,2,dim),
            r.reshape(N,4,2,2,3,dim),f.reshape(N,4,2,2,dim))


def targets(values,first):
    p=np.arange(N)[:,None,None]
    idx=first[:,None,None]^np.arange(2)[None,:,None]^np.arange(2)[None,None,:]
    return values[p,idx]


def matched(single,keys,first):
    result=np.empty((N,4,2,2,2,16))
    for i,c,sw in np.ndindex(N,4,2):
        k,rows,q=pr.schedule(*keys[i],first[i],c,sw)
        result[i,c,sw]=pr.signed(k,single[i,rows],q)
    return result


def unpack(b):
    inv=np.argsort(b["order"]["order"])
    w=b["writes"]
    pool={"signed":b["control"]["base"][:,:,:,0],"dual":b["control"]["base"][:,:,:,1]}
    extra={}
    for head,pred in b["outputs"].items():
        single,implicit,read,fixed=layout(pred[inv])
        prefix="linear_" if head=="linear" else ""
        pool[prefix+"direct"]=read[:,:,:,:,0]
        pool[prefix+"conditioned"]=read[:,:,:,:,1]
        pool[prefix+"head8"]=read[:,:,:,:,2]
        pool[prefix+"clocks"]=fixed
        extra[prefix+"singleton"]=targets(single,w["first"])
        extra[prefix+"implicit"]=implicit
        if head=="residual":
            y=matched(single,w["keys"],w["first"])
            pool["decoded_signed"]=y[:,:,:,0]
            pool["decoded_dual"]=y[:,:,:,1]
    return pool,extra


def reconstruction(b,t):
    inv=np.argsort(b["order"]["order"])
    v,_,read,fixed=layout(b["wire"]["j"][inv])
    goal=targets(v,t[:,5])
    norm=np.linalg.norm(goal,axis=-1)
    result={}
    for c,key in enumerate(CELLS):
        cell={}
        for arm,p in zip(("direct","conditioned","head8","clocks"),[*np.moveaxis(read[:,c],3,0),fixed[:,c]],strict=True):
            rel=np.linalg.norm(p-goal,axis=-1)/norm
            cell[arm]=dict(zip(("median","p95","max"),np.quantile(rel,[.5,.95,1.]).tolist()))
        stats=b["routed"]["stats"][:,c,:,:,0]
        cell["residual_max"]=float(stats[...,0].max())
        cell["weight_norm"]=np.quantile(stats[...,1],[.5,.95,1.]).tolist()
        result[key]=cell
    return result


def originals(raw,t):
    records,_=m.excluded(raw)
    rows=[]
    for f,a,b,z,flip,first in t:
        x=m.old.digit(records[a,:64])
        y=-x if a==b else m.old.digit(records[b,:64])
        need((a==b)==(f<N//2) and (a==b or records[a,64]!=records[b,64]) and
             records[z,64] not in records[[a,b],64],"classes")
        rows.append([x,y])
    return np.asarray(rows)


def summarize(v,goal,truth_z,rows,first,idx,stale):
    delta=goal-goal[:,:,::-1]
    scores=decision(np.sum(v*delta,axis=-1))
    win=scores[rows]
    frames=win.mean((1,2))
    cosine=(goal*v).sum(-1)/np.maximum(np.linalg.norm(v,axis=-1),1.e-30)
    info=dict(**interval(frames,idx),count=int(win.size),wins=int((win==1).sum()),
              losses=int((win==0).sum()),ties=int((win==.5).sum()),
              both=int(np.all(win==1,axis=2).sum()),all_four=int(np.all(win==1,axis=(1,2)).sum()),
              read_order=win.mean((0,1)).tolist(),cosine=float(cosine[rows].mean()))
    a=first[rows]
    j=np.arange(len(rows))
    info["address"]=[float(win[j,:,a].mean()),float(win[j,:,1-a].mean())]
    if stale:
        margins=np.sum(v*(goal-truth_z[:,None,None,:]),axis=-1)
        info["beats_stale"]=float(decision(margins[rows][j,:,a]).mean())
    return info,frames,scores


def adjudicate(b,x,t,raw):
    original=originals(raw,t)
    first=t[:,5]
    goal=targets(x[:,2:4],first)
    need(np.array_equal(goal[:,0,0],original[np.arange(N),t[:,4]^first]),"labels")
    pool,extra=unpack(b)
    idx=draws(N//2)
    panels={}
    checks=0
    margins=goal-goal[:,:,::-1]
    for panel,flag in [("polarity",True),("image",False)]:
        rows=np.flatnonzero((t[:,0]<N//2)==flag)
        need(len(rows)==N//2,"balance")
        frame={}
        details={}
        controls={}
        for key,c in [("reference",None),*zip(CELLS,range(4))]:
            arms=extra if c is None else {name:values[:,c] for name,values in pool.items()}
            frame[key]={}
            details[key]={}
            for method,v in arms.items():
                info,f,s=summarize(v,goal,x[:,4],rows,first,idx,c in (2,3))
                if flag:
                    checks+=audit.votes(v,original,t,s)
                details[key][method]=info
                frame[key][method]=f
            if c is not None:
                y=arms["conditioned"]
                swap=decision((y[:,:,::-1]*margins).sum(-1))
                noquery=decision((y[:,:,:1]*margins).sum(-1))
                constant=decision((y[:,:1]*margins).sum(-1))
                base=decision((y*margins).sum(-1))
                need(np.array_equal(swap,1-base[:,:,::-1]) and
                     np.all(noquery.mean(2)==.5) and np.all(constant.mean(1)==.5),"negative controls")
                controls[key]=dict(wrong=float(swap[rows].mean()),ignore_query=.5,ignore_writes=.5)
        ref=frame["reference"]
        clean=frame["clean"]
        joint=frame["joint"]
        target=joint["conditioned"]
        gates=dict(clean_implicit=gate(clean["conditioned"],ref["implicit"],idx),
                   stress_chance=gate(target,.5,idx),stress_direct=gate(target,joint["direct"],idx),
                   stress_signed=gate(target,joint["signed"],idx))
        extra_gaps={method:interval(target-other,idx) for method,other in
                    {**joint,"singleton":ref["singleton"]}.items() if method!="conditioned"}
        primary=pool["conditioned"][rows]
        scores=decision((primary*margins[rows,None]).sum(-1))
        single=decision((extra["singleton"][rows]*margins[rows]).sum(-1))
        panels[panel]=dict(cells=details,primary=gates,controls=controls,
                           difference_from_joint=extra_gaps,changed_vs_singleton=
                           (scores!=single[:,None]).sum(axis=(0,2,3)).tolist())
    return dict(panels=panels,decision_checks=checks,
                joint_pass={k:all(o["primary"][k]["passed"] for o in panels.values())
                            for k in panels["image"]["primary"]})


def score(raw):
    op=seal.load(m.file("opening.json"))
    seal.custody(op["seal"])
    need(op["design"]==m.sha(m.file("design.json").read_bytes()),"opening")
    d,rec,b=seal.verify()
    x,t=seal.opened(raw,bytes.fromhex(op["key"]),d)
    independent=audit.independent(x,t,b)
    result=adjudicate(b,x,t,raw)
    result.update(name=m.ID,seal=op["seal"],frames=N,reads=3072,bootstrap=50000,
                  seed=38771,independent=independent,reconstruction=reconstruction(b,t),
                  resources={k:u["resources"] for k,u in rec.items()},
                  receipts={k:m.sha(m.file(k+".json").read_bytes()) for k in rec})
    return result


def compare(a,b):
    if isinstance(a,dict):
        need(a.keys()==b.keys(),"fields")
        for k,v in a.items():
            compare(v,b[k])
    elif isinstance(a,list):
        need(len(a)==len(b),"length")
        for u,v in zip(a,b,strict=True):
            compare(u,v)
    elif isinstance(a,float):
        need(math.isclose(a,b,rel_tol=1.e-8,abs_tol=2.e-10),"float")
    else:
        need(a==b,"exact")


if __name__=="__main__":
    results=score(Path(sys.argv[1]).read_bytes())
    path=m.file("results.json")
    if sys.argv[2:]==["--publish"]:
        m.old.write(path,results)
    compare(results,seal.load(path))
    print("verified",results["joint_pass"],results["decision_checks"])
