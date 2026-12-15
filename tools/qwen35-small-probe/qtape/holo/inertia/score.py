"""Outcome-independent geometric estimands and precommitted statistical gates."""
import math
import numpy as np

SHUFFLE=[3,0,6,2,7,1,5,4]


def need(ok,label):
    if not ok:
        raise ValueError(label)


def angles(dot):
    need(np.isfinite(dot).all() and np.max(abs(dot))<1+2e-11,"non-unit cosine")
    t=np.arccos(np.clip(dot,-1.,1.))
    need(np.all(t<np.pi-1.e-7),"antipodal state")
    return t


def root(sq):
    need(np.min(sq)>-5.e-12,"negative Gram distance")
    return np.sqrt(np.maximum(sq,0.))


def velocity(pa,pb,ab):
    a,b=angles(pa),angles(pb)
    return root(a*a+b*b-2*(ab-pa*pb)/(np.sinc(a/np.pi)*np.sinc(b/np.pi)))


def path(g,order):
    i,j,k=order[:-2],order[1:-1],order[2:]
    ab,bc,ac=g[:,i,j],g[:,j,k],g[:,i,k]
    a,b=angles(ab),angles(bc)
    dot=(ab*bc-ac)/(np.sinc(a/np.pi)*np.sinc(b/np.pi))
    turn=root(a*a+b*b-2*dot)
    speed=angles(g[:,order[:-1],order[1:]])
    return dict(speed=float(speed.mean()),turn=float(turn.mean()),
                normalized=float(turn.mean()/speed.mean()),
                speed_change=float(abs(a-b).mean()),steps=speed.mean(0).tolist(),
                changes=turn.mean(0).tolist())


def unpack(rows,name):
    g=np.tile(np.eye(28),(len(rows),1,1))
    i,j=np.triu_indices(28,1)
    g[:,i,j]=g[:,j,i]=[r[name+"_gram"] for r in rows]
    need(np.isfinite(g).all() and np.min(np.linalg.eigvalsh(g))>-2e-10,"Gram")
    return g


def project(z):
    a=z.astype(float)
    drift=abs(a[:,1:,:3]-a[:,:1,:3]).max()
    # A common origin is always the clean arm. Any drift disqualifies transfer.
    b=np.concatenate((a[:,0],a[:,1:,3:].reshape(len(a),20,-1)),axis=1)
    b/=np.linalg.norm(b,axis=-1,keepdims=True)
    return b@b.swapaxes(1,2),float(drift)


def summary(a,idx,log=False):
    if not np.isfinite(a).all():
        return None
    values=np.r_[np.mean(a),np.quantile(a[idx].mean(1),[.025,.975])]
    return (np.exp(values) if log else values).tolist()


def signs(v):
    if not np.isfinite(v).all():
        return None
    pos=int((v>0).sum())
    n=int((v!=0).sum())
    return [pos,n,sum(math.comb(n,k) for k in range(pos,n+1))/2**n]


def directional(v,idx):
    ci=summary(v,idx,True)
    sign=signs(v)
    return dict(ratio=ci,sign=sign,passed=bool(ci and ci[1]>1 and sign[2]<.025),
                frame_log=[float(t) if np.isfinite(t) else None for t in v])


def loggain(a,b):
    good=(a>0)&(b>0)
    return np.where(good,np.log(np.where(good,a,1.))-np.log(np.where(good,b,1.)),np.nan)


def byframe(ordered):
    return ordered.reshape(24,2,*ordered.shape[1:]).mean(1)


def analyze(g,labels,delta,idx):
    n=len(g)
    need(n==48 and labels.shape==(48,8),"held-out panel")
    sort=np.lexsort((labels[:,2],labels[:,1]))
    need(np.array_equal(labels[sort,1:3],np.indices((24,2)).reshape(2,-1).T),"pairing")
    g=g[sort]
    arms=labels[sort,4:]
    need(np.all(np.sort(arms)==[1,2,3,4]),"arms")
    starts=8+5*(arms-1)
    r=np.arange(n)[:,None]
    v=velocity(g[:,2,3,None],g[r,2,starts],g[r,3,starts])
    dist=angles(g[r[:,:,None],np.arange(3,8),starts[:,:,None]+np.arange(5)])
    gv=v.reshape(n,2,2).mean(2)/delta
    gd=dist.reshape(n,2,2,5).mean(2)
    effect=byframe(loggain(gv[:,0],gv[:,1]))
    direct=byframe(loggain(gd[:,0,0],gd[:,1,0]))
    primary=directional(effect,idx)
    control=directional(direct,idx)
    lag=byframe(loggain(gd[:,1,-1],gd[:,1,0]))
    rec=summary(lag,idx,True)
    avg=byframe(np.log(np.where(gv>0,gv,np.nan)))
    return dict(natural=path(g,list(range(8))),shuffled=path(g,SHUFFLE),
                velocity=primary,direct=control,passed=primary["passed"] and control["passed"],
                gain=[summary(avg[:,i],idx,True) for i in range(2)],
                inertia=[summary(-avg[:,i],idx,True) for i in range(2)],
                angular=gd.mean(0).tolist(),tail=rec,half=bool(rec and rec[2]<.5),
                transverse_zero_count=int((gd[:,1,-1]==0).sum()),
                final_log=[float(t) if np.isfinite(t) else None for t in lag]),effect


def corr(a,b):
    x=a-a.mean(-1,keepdims=True)
    y=b-b.mean(-1,keepdims=True)
    denom=np.sqrt((x*x).sum(-1)*(y*y).sum(-1))
    return (x*y).sum(-1)/np.where(denom>0,denom,np.nan)


def transfer(a,b,idx,gates):
    diff=summary(a-b,idx)
    rho=np.r_[corr(a,b),np.quantile(corr(a[idx],b[idx]),[.025,.975])]
    defined=bool(np.isfinite(rho).all())
    return dict(difference=diff,correlation=rho.tolist() if defined else None,
                passed=bool(gates and diff and defined and rho[1]>0 and
                            max(map(abs,diff[1:]))<np.log(1.1)))


def interventions(rows,idx):
    g=np.array([x["gram"] for x in rows])
    need(g.shape==(24,5,5) and np.max(abs(g-g.transpose(0,2,1)))<1e-9 and
         np.min(np.linalg.eigvalsh(g))>-1e-9 and (g[:,0,0]>0).all(),"causal gram")
    g=g/g[:,0:1,0:1]
    err=root(np.diagonal(g,axis1=1,axis2=2)[:,2:]+1-2*g[:,0,2:])
    removal=summary(1-root(g[:,1,1]),idx)
    keep,matched,random=[summary(y,idx) for y in err.T]
    wins=[summary(y-err[:,0],idx) for y in err[:,1:].T]
    return dict(removal=removal,keep=keep,matched=matched,random=random,improvements=wins,
                passed=bool(removal[1]>0 and keep[2]<.5 and min(w[1] for w in wins)>0))


def score(labels,q,bank,community):
    rng=np.random.default_rng(381215)
    grams={k:(unpack(q["rows"],k),0.) for k in ("state","hidden")}
    grams.update({k:project(v) for k,v in bank.items()})
    scorecard={}
    for name,start,delta,offset in (("primary",24,.12,0),("replica",72,.06,24)):
        panel=slice(start,start+48)
        idx=rng.integers(24,size=(30000,24))
        effects={}; data={}; shared={}
        for k,(g,drift) in grams.items():
            result,effects[k]=analyze(g[panel],labels[panel],delta,idx)
            data[k]=dict(result,peak_prefix_drift=drift)
        for stage in ("j","linear","residual"):
            a,b="q_"+stage,"m_"+stage
            gates=all(data[k]["passed"] and grams[k][1]==0. for k in (a,b))
            shared[stage]=transfer(effects[a],effects[b],idx,gates)
        community_gate=interventions(community["rows"][offset:offset+24],idx)
        scorecard[name]=dict(data=data,transfer=shared,community=community_gate)
    success=dict(directional=all(p["data"]["state"]["passed"] for p in scorecard.values()),
                 recovery=all(p["data"]["state"]["half"] for p in scorecard.values()),
                 mechanism=all(p["community"]["passed"] for p in scorecard.values()),
                 shared=all(p["transfer"][stage]["passed"] for stage in ("j","residual")
                            for p in scorecard.values()))
    return dict(panels=scorecard,passed=success)
