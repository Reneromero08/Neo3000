"""Frozen paired gates for the tag-free memory test. No model or fitting step."""
import math
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import custody as c
from custody import draw,reader,stream,oracle,check

N=128
ARMS=("ordinary","ordinary_dual","feedback","feedback_dual","swap")
LIMITS=stream.LEVELS[:4]


def decision(v):
    check(np.isfinite(v).all(),"finite score")
    return np.where(v>1.e-10,1.,np.where(v< -1.e-10,0.,.5))


def split(bank,head):
    pred=bank["outputs"][head][np.argsort(bank["order"]["order"])]
    i=0
    out={}
    for name,shape in reader.LAYOUT.items():
        j=i+int(np.prod(shape))
        out[name]=pred[i:j].reshape(shape+(16,))
        i=j
    check(i==len(pred),"layout")
    return out


def interval(z,idx):
    lo,a,b=np.quantile(z[idx].mean(1),[.0125,.025,.975])
    return dict(mean=float(z.mean()),lower=float(lo),ci95=[float(a),float(b)])


def gate(x,ref,idx):
    delta=x-ref
    pos=int((delta>0).sum())
    neg=int((delta<0).sum())
    n=pos+neg
    p=sum(math.comb(n,k) for k in range(pos,n+1))/2**n
    stats=interval(delta,idx)
    ok=x.mean()>=.75 and stats["mean"]>=.05 and p<.0125 and stats["lower"]>0
    return dict(**stats,p=p,positive=pos,negative=neg,tied=len(x)-n,passed=bool(ok))


def expand(x,probes):
    repeated=np.repeat(x,2,axis=0)
    target=probes^(np.arange(len(probes))%2)[:,None,None]
    return repeated[np.arange(len(probes))[:,None,None],target]


def matches(pred,goal):
    return decision(np.sum(pred*(goal-goal[:,:,::-1]),-1))


def scalar_check(raw,tags,probes,terms,scores):
    records,_=draw.prior.excluded(raw)
    total=0
    for i,(frame,flip,x,y,z,*others) in enumerate(tags):
        a=draw.old.digit(records[x,:64])
        b=-a if x==y else draw.old.digit(records[y,:64])
        check((x==y)==(frame<N//2) and (x==y or records[x,-1]!=records[y,-1]) and
              records[z,-1] not in records[[x,y],-1],"image classes")
        diff=a-b
        for sw,lev,q in np.ndindex(2,4,2):
            seq=i*2+sw
            factor=(-1 if flip^sw^probes[seq,lev,q] else 1)
            for name,p in terms.items():
                m=factor*math.fsum(float(u)*float(v) for u,v in zip(p[seq,lev,q],diff,strict=True))
                ans=1. if m>1.e-10 else (0. if m< -1.e-10 else .5)
                check(ans==scores[name][seq,lev,q],"scalar check")
                total+=1
    return total


def metric(v,mask,which,idx,stale):
    y=v[mask]
    frames=y.mean((1,2))
    a=which[mask]==0
    rec=dict(**interval(frames,idx),wins=int((y==1).sum()),ties=int((y==.5).sum()),
             n=y.size,cold=float(y[a].mean()),recent=float(y[~a].mean()),
             both=int(np.all(y==1,axis=2).sum()),four=int(np.all(y==1,axis=(1,2)).sum()),
             first=float(y[:,:,0].mean()),second=float(y[:,:,1].mean()),
             versus_stale=float(stale[mask].mean()))
    return rec,frames


def panels(x,tags,keys,seeds,bank,raw):
    jobs,q=oracle.timeline(seeds,512)
    goal=expand(x,q)
    rep=split(bank,"residual")
    lin=split(bank,"linear")
    terms={}
    for name,p in (("",rep),("linear_",lin)):
        v=p["first"].reshape(N*2,4,5,2,16)
        for a,arm in enumerate(ARMS):
            terms[name+arm]=v[:,:,a]
        terms[name+"single"]=expand(p["single"],q)
        check(np.array_equal(p["first"],p["second"]) and
              np.array_equal(p["first"][:4],p["tail"][:,:,:4]),"seed or extension decision drift")
        check(np.array_equal(v[:,:,4],v[:,:,3,::-1]),"response to swapped state")
    for name,values in (("",x),("decoded_",rep["single"])):
        out=oracle.floating_reference(np.repeat(keys,2,axis=0),jobs,np.repeat(values,2,axis=0),q,LIMITS)
        for j,k in enumerate(("signed","dual","table")):
            terms[name+k]=out[:,:,j]
    terms["off"]=np.broadcast_to(rep["off"],goal.shape)
    scores={k:matches(v,goal) for k,v in terms.items()}
    scalar=scalar_check(raw,tags,q,terms,scores)
    check(np.all(scores["off"].mean(-1)==.5) and np.all(scores["table"]==1)
          and np.array_equal(scores["dual"],scores["table"]),"compact and disabled")
    idx=np.random.default_rng(163038).integers(0,N//2,(50000,N//2))
    details={}
    for panel,flag in (("polarity",True),("image",False)):
        mask=(tags[:,0]<N//2)==flag
        check(mask.sum()==N//2,"panel")
        strata={}
        for lev,L in enumerate(LIMITS):
            rows={}
            fs={}
            which=q[:,lev].reshape(N,2,2)
            for key,v in terms.items():
                stale=decision(np.sum(v[:,lev]*(goal[:,lev]-np.repeat(x[:,2],2,axis=0)[:,None]),-1))
                rows[key],fs[key]=metric(scores[key][:,lev].reshape(N,2,2),mask,which,idx,stale.reshape(N,2,2))
            strata[str(L)]=rows
        goal512=fs["feedback_dual"]
        tests=dict(chance=gate(goal512,.5,idx),ordinary_dual=gate(goal512,fs["ordinary_dual"],idx))
        details[panel]=dict(levels=strata,gates=tests,
            versus_exact=interval(goal512-fs["dual"],idx))
    changed={h:int(np.sum(scores[h+"feedback_dual"]!=scores[h+"single"])) for h in ("","linear_")}
    return details,scalar,dict(residual=changed[""],linear=changed["linear_"])


def tape_checks(x,keys,seeds,b,r):
    desc=r["tape"]
    events=desc["events"]
    check(len(events)==33,"boot count")
    taps=b["taps"]
    first,second,tail=[taps[k] for k in ("first","second","tail")]
    check(desc["seed_equal"] and np.array_equal(first,second) and desc["prefix_equal"] and
          np.array_equal(first[:4],tail[:,:,:4]),"initial state")
    j=b["values"]["j"]
    base=oracle.replay(keys,seeds,j,{17:events[:16],0xdeadbeef:events[16:32]},
                       {17:first,0xdeadbeef:second},512)
    long=oracle.replay(keys[:4],seeds[:4],j[:4],{71:events[32:]},{71:tail},8192)
    count=0
    statistics={}
    precision=True
    for name,bank,n,limit in (("primary",first,128,512),("extended",tail,4,8192)):
        _,q=oracle.timeline(seeds[:n],limit)
        correct=expand(j[:n],q)
        observed=stream.decode(bank)[:,:,:,3].reshape(correct.shape)
        check(np.array_equal(observed,np.rint(correct*2**24)/2**24),"Q24")
        diff=abs(observed-correct)
        err=float(diff.max())
        precision=precision and err<3.1e-8
        statistics[name]=dict(max_abs=err,relative_peak=float(np.max(np.linalg.norm(
            observed-correct,axis=-1)/np.linalg.norm(correct,axis=-1))),
            reads=int(np.prod(correct.shape[:-1])))
        count+=int(correct.size)
    parity=b["parity"]["out"]
    real=stream.decode(first[:8])[:,:,:,3]
    real_err=float(abs(parity-real).max())
    delta={}
    extended={}
    for head in ("residual","linear"):
        p=split(b,head)
        _,q=oracle.timeline(seeds[:8],512)
        goal=expand(x[:8],q)
        live=matches(p["native"].reshape(goal.shape),goal)
        tape=matches(p["first"][:8,:,:,3].reshape(goal.shape),goal)
        delta[head]=dict(different=int(np.sum(live!=tape)),reads=live.size,
                         max_output=float(abs(p["native"]-p["first"][:8,:,:,3]).max()))
        _,q=oracle.timeline(seeds[:4],8192)
        truth=expand(x[:4],q)
        longscore=matches(p["tail"][:,:,:,3].reshape(truth.shape),truth)
        single=matches(expand(p["single"][:4],q),truth)
        extended[head]=dict(different=int((longscore!=single).sum()),wins=longscore.sum((0,2)).tolist(),
                            per_level=16)
    agree=bool(real_err<2e-5 and max(r["native"]["maxima"])<2e-5 and delta["residual"]["different"]==0)
    return dict(base=base,long=long,coordinates=count,accuracy=statistics,precision=bool(precision),
                native_max=real_err,native_errors=r["native"]["maxima"],native_decisions=delta,
                native_pass=agree,extension=extended)


def score(raw):
    opening=c.read(draw.file("opening.json"))
    c.seal(opening["seal"])
    d,r,h,b=c.verify()
    check(opening["design"]==draw.sha(draw.file("design.json").read_bytes()),"opening")
    x,keys,seeds,tags=c.challenge(d,bytes.fromhex(opening["key"]),raw)
    audits=tape_checks(x,keys,seeds,b,r)
    table,votes,changes=panels(x,tags,keys,seeds,b,raw)
    tests=all(z["passed"] for p in table.values() for z in p["gates"].values())
    passed=bool(tests and audits["native_pass"] and audits["precision"] and
                changes["residual"]==0 and audits["extension"]["residual"]["different"]==0)
    return dict(id=draw.ID,seal=opening["seal"],receipts=h,frames=128,sources=960,scalar_votes=votes,
                panels=table,bootstrap=50000,seed=163038,changes=changes,tape=audits,
                resources={role:rec["resources"] for role,rec in r.items()},comparisons=tests,passed=passed)


if __name__=="__main__":
    results=score(Path(sys.argv[1]).read_bytes())
    path=draw.file("results.json")
    if sys.argv[2:]==["--publish"]:
        draw.old.write(path,results)
    check(results==c.read(path),"results")
    print("verified",results["passed"],results["comparisons"],results["changes"],results["scalar_votes"])
