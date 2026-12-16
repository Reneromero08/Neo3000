"""Score sealed predictions with scene-paired inference. No parameter updates."""
import math
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import custody as c
from custody import check,d,rx,w,sha
import verify


def decision(z):
    check(np.isfinite(z).all(),"scores")
    return np.where(z>1.e-10,1.,np.where(z < -1.e-10,0.,.5))


def interval(z,index):
    check(z.shape==(48,),"scene means")
    return dict(mean=float(z.mean()),ci95=np.quantile(z[index].mean(1),[.025,.975]).tolist())


def compare(a,base,index):
    delta=a-base
    pos=int((delta>0).sum())
    neg=int((delta<0).sum())
    m=pos+neg
    return dict(**interval(delta,index),positive=pos,negative=neg,tied=len(delta)-m,
                p=sum(math.comb(m,j) for j in range(pos,m+1))/2**m)


def unpack(bank,head):
    preds=bank["outputs"][head][np.argsort(bank["order"]["order"])]
    pos=0
    result={}
    for name,shape in rx.LAYOUT.items():
        end=pos+int(np.prod(shape))
        result[name]=preds[pos:end].reshape(shape+(16,))
        pos=end
    check(pos==len(preds),"fit layout")
    for n in w.SIZES:
        check(np.array_equal(result["v0_"+str(n)],result["v1_"+str(n)]),"repeated origin")
    return result


def scalar(arms,votes,values,goal):
    count=0
    for f,j in np.ndindex(goal.shape):
        i=int(goal[f,j])
        diff=values[f,i]-values[f,i^1]
        for name,rows in arms.items():
            z=math.fsum(float(a)*float(b) for a,b in zip(rows[f,j],diff,strict=True))
            label=1. if z>1e-10 else 0. if z< -1e-10 else .5
            check(label==votes[name][f,j],"independent vote")
            count+=1
    return count


def adjudicate(x,j,b):
    frames=np.arange(d.N)[:,None]
    keys,noise,values=x.transpose(1,0,2,3)
    check(np.array_equal(values[:,::4],-values[:,1::4]),"polarity")
    check(np.all(np.linalg.norm(values[:,2::4]-values[:,3::4],axis=-1)>0),"image pairs")
    heads={h:unpack(b,h) for h in ("linear","residual")}
    index=np.random.default_rng(164016).integers(d.N,size=(50000,d.N))
    levels={}
    total=exact_changes=noisy_changes=linear_changes=perceived=0
    peak=0.
    for n in w.SIZES:
        raw_dist=((noise[:,:n,None]-keys[:,None,:n])**2).sum(-1)
        raw_addr=raw_dist.argmin(-1)
        for i,end in enumerate(w.LEVELS):
            label=f"{n}/{end}"
            target=np.stack([w.probes(n,w.inputs(a,n,f)[2],i) for f,a in enumerate(j)])
            truth=target[:,0]
            # Put noisy reads in the same address order as the exact reads.
            perm=np.argsort(target[:,1],axis=1)[frames,truth]
            actual=b["taps"][f"r0_{n}"][:,i]
            where=actual[:,1][frames,perm]
            check(np.array_equal(actual[:,0],truth),"exact identity")
            noisy_base=raw_addr[frames,truth]
            hit=where==truth
            raw_hit=noisy_base==truth
            wanted=values[frames,truth]
            diff=wanted-values[frames,truth^1]
            stored=b["taps"][f"v0_{n}"][:,i,0].astype(float)/2**24
            old=j[:,2][frames,truth]
            check(np.array_equal(stored,np.rint(old*2**24)/2**24),"exact Q24")
            peak=max(peak,float(np.max(abs(stored-old))))
            arms=dict(raw_table=wanted,raw_same_route=values[frames,where],
                      raw_camera=values[frames,noisy_base],
                      disabled=np.broadcast_to(heads["residual"]["zero"],wanted.shape))
            for head,prefix in [("residual",""),("linear","linear_")]:
                pred=heads[head]
                reads=pred[f"v0_{n}"][:,i]
                arms[prefix+"single"]=pred["single"][frames,truth]
                arms[prefix+"exact"]=reads[:,0]
                arms[prefix+"noisy"]=reads[:,1][frames,perm]
                arms[prefix+"compact"]=pred["single"][frames,where]
                arms[prefix+"swapped"]=reads[:,2]
                back=np.argsort(truth,axis=1)
                check(np.array_equal(reads[:,2],reads[:,0][frames,back[frames,truth^1]]),"physical swap")
                check(np.array_equal(arms[prefix+"noisy"],reads[:,0][frames,back[frames,where]]),
                      "same Q24 table output")
            votes={k:decision((v*diff).sum(-1)) for k,v in arms.items()}
            check(np.all(votes["raw_table"]==1) and np.all(votes["disabled"].mean(1)==.5),"bypass")
            total+=scalar(arms,votes,values,truth)
            exact_changes+=int((votes["exact"]!=votes["single"]).sum())
            linear_changes+=int((votes["linear_exact"]!=votes["linear_single"]).sum())
            noisy_changes+=int((votes["noisy"]!=votes["compact"]).sum())
            perceived+=truth.size
            result=dict(address=interval(hit.mean(1),index),hits=int(hit.sum()),count=hit.size,
                        camera_hits=int(raw_hit.sum()),camera=interval(raw_hit.mean(1),index))
            for panel,test in [("polarity",truth%4<2),("image",truth%4>=2)]:
                check(np.all(test.sum(1)==n//2),"panel balance")
                rows={}
                means={}
                for key,y in votes.items():
                    obs=y[test].reshape(d.N,-1)
                    means[key]=obs.mean(1)
                    rows[key]=dict(**interval(means[key],index),n=obs.size,wins=int((obs==1).sum()),
                                   ties=int((obs==.5).sum()),cold=float(y[test&(truth%2==0)].mean()),
                                   recent=float(y[test&(truth%2==1)].mean()))
                check(np.all(means["disabled"]==.5),"constant control")
                result[panel]=dict(rows=rows,address=interval(hit[test].reshape(d.N,-1).mean(1),index),
                    versus_chance=compare(means["noisy"],.5,index),
                    loss=interval(means["single"]-means["noisy"],index))
            levels[label]=result
    final=levels["32/8192"]
    gates=dict(address=bool(final["address"]["mean"]>=.9))
    for name in ("polarity","image"):
        z=final[name]
        gates[name]=bool(z["rows"]["noisy"]["mean"]>=.75 and z["loss"]["mean"]<=.05
                         and z["versus_chance"]["p"]<.025 and z["versus_chance"]["ci95"][0]>0)
    return dict(gates=gates,natural=all(gates.values()),mechanical=bool(peak<3.1e-8 and not exact_changes),
                peak_error=peak,exact_changes=exact_changes,linear_changes=linear_changes,
                compact_noisy_changes=noisy_changes,exact_reads=perceived,scalar_votes=total,levels=levels)


def compute():
    opening=c.read(d.file("opening.json"))
    c.seal(opening["seal"])
    meta,r,h,b=c.verify()
    check(opening["design"]==sha(d.file("design.json").read_bytes()),"design")
    key=bytes.fromhex(opening["key"])
    blobs,x=d.sample(key)
    check(d.design(key,blobs)==meta,"commitments")
    j=c.scenes(b,blobs[1])
    audit=verify.audit(j,r,b)
    return dict(id=d.NAME,seal=opening["seal"],tape=audit,receipts=h,scenes=d.N,seed=164016,
                resamples=50000,resources={k:v["resources"] for k,v in r.items()},**adjudicate(x,j,b))


if __name__=="__main__":
    result=compute()
    if sys.argv[1:]==["--publish"]:
        d.store(d.file("results.json"),result)
    check(result==c.read(d.file("results.json")),"published scores")
    print("verified",result["mechanical"],result["natural"],result["gates"],result["scalar_votes"])
