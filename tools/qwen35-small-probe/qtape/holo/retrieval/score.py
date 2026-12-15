"""Frame-paired blind scoring. No weights, search, training or output calibration."""
import math
import numpy as np

TIE=1.e-10
ROUTES=("j_residual","j_linear","dense_residual","dense_linear")


def need(x,msg):
    if not x:
        raise ValueError(msg)


def decision(m):
    need(np.isfinite(m).all(),"margin")
    return np.where(m>TIE,1.,np.where(m< -TIE,0.,.5))


def pair_scores(values,choice):
    # axes = paired history, A/B cue, coordinates. N is scored against the last write.
    delta=choice[:,:,0]-choice[:,:,1]
    direction=np.stack((delta,-delta,-delta),axis=2)
    margins=(values*direction).sum(-1)
    out=decision(margins)
    return dict(key=out[:,:,:2].mean((1,2)),recent=out[:,:,2].mean(1),
                joint=(out[:,:,:2]==1).all(2).mean(1),
                preference=margins[:,:,:2].mean((1,2)),
                last_preference=margins[:,:,2].mean(1),
                match=out,margins=margins)


def arrange(tags,prediction,order):
    need(prediction.shape==(4608,16) and np.isfinite(prediction).all() and
         np.array_equal(np.sort(order),np.arange(4608)),"prediction layout")
    z=prediction[np.argsort(order)].reshape(256,18,16)
    branches=z[:,6:].reshape(256,2,3,2,16)
    take=tags[:,None,5:,None,None]
    return z[:,:2],z[:,2:6].reshape(256,2,2,16),np.take_along_axis(branches,take,axis=2)


def classic(pair,queries):
    """Exact Q38 directional overwrite, signed KV, and a raw-camera inverse."""
    m=np.zeros(pair.shape[:2]+(16,16))
    for obs in pair.transpose(2,0,1,3):
        k=obs[...,None]
        m=.8*m
        m+=.5*(k-m@k)@k.swapaxes(-1,-2)
    ask=queries[:,None]
    predicted=ask@m.swapaxes(-1,-2)
    # At write boundaries only, delta update with separate value and address.
    kv=np.zeros_like(m)
    for i in (0,2):
        k=pair[:,:,i,:,None]
        v=pair[:,:,i+1,:,None]
        kv=.8*kv
        kv+=.5*(v-kv@k)@k.swapaxes(-1,-2)
    assoc=ask@kv.swapaxes(-1,-2)
    # Even a precision-limited observer of the camera can undo the input map.
    camera=np.random.default_rng(8021).normal(0,.02,(16,1024))
    inv=np.linalg.pinv(camera)
    def reverse(z):
        return (z@camera).astype("<f4").astype(float)@inv
    h=reverse(pair)
    q=reverse(queries)[:,None]
    keys=h[:,:,[0,2]]
    val=h[:,:,[1,3]]
    raw=q@keys.swapaxes(-1,-2)@val
    return m,dict(original=predicted,signed_kv=assoc,raw_lookup=raw,
                  current=np.broadcast_to(q,raw.shape))


def frame(values,grid):
    return values[grid].mean(axis=1)


def exact(v):
    pos=int(np.sum(v>0))
    neg=int(np.sum(v<0))
    n=pos+neg
    return dict(positive=pos,negative=neg,ties=len(v)-n,
                p=sum(math.comb(n,i) for i in range(pos,n+1))/2**n)


def interval(z,idx,alpha):
    return np.r_[z.mean(),np.quantile(z[idx].mean(1),[alpha/2,1-alpha/2])].tolist()


def gate(z,idx,count):
    alpha=.05/count
    ci=interval(z,idx,alpha)
    tail=exact(z)
    return dict(effect=ci,sign=tail,passed=bool(ci[1]>0 and tail["p"]<alpha))


def panel(grid,out,single,writes,collision,dist,idx):
    records={}
    for k,r in out.items():
        key=frame(r["key"],grid)
        recent=frame(r["recent"],grid)
        pref=frame(r["preference"],grid)
        recpref=frame(r["last_preference"],grid)
        acc=r["key"][grid]
        records[k]=dict(accuracy=interval(key,idx,.05),recency=interval(recent,idx,.05),
                        both=float(frame(r["joint"],grid).mean()),
                        addressed_margin=interval(pref,idx,.05),margin_sign=exact(pref),
                        neutral_margin=interval(recpref,idx,.05),neutral_sign=exact(recpref),
                        by_wash=acc.mean(0).tolist(),
                        by_slot=r["match"][grid][...,:2].mean((0,1,2)).tolist(),
                        across_minus_along=interval(acc[:,1]-acc[:,0],idx,.05),
                        frames=key.tolist(),neutral_frames=recent.tolist())
    primary=out["j_residual"]
    counter=out["j_residual_swap"]
    original=out["original"]
    k=frame(primary["key"],grid)
    n=frame(primary["recent"],grid)
    checks=dict(chance=gate(k-.5,idx,6),matrix=gate(k-frame(original["key"],grid),idx,6),
                state=gate(k-frame(counter["key"],grid),idx,6))
    recent=dict(chance=gate(n-.5,idx,4),state=gate(n-frame(counter["recent"],grid),idx,4))
    imm=float(single[grid].mean())
    passed=bool(k.mean()>=.55 and imm>=.75 and all(v["passed"] for v in checks.values()))
    last=bool(n.mean()>=.55 and imm>=.75 and all(v["passed"] for v in recent.values()))
    by_wash=dist[grid]
    angular=by_wash[:,:,1,-3:].mean(2)
    angular_change=interval(np.log(angular[:,1]/angular[:,0]),idx,.05)
    return dict(measures=records,singleton=imm,write_time=float(writes[grid].mean()),
                primary=checks,secondary=recent,passed=passed,recency_passed=last,
                collision_contexts=int(collision[grid].sum()),
                full_matrix_ceiling=float((1.-.5*collision[grid]).mean()),
                angular_final=angular.mean(0).tolist(),angular_ratio=np.exp(angular_change).tolist(),
                distance_mean=by_wash.mean(0).tolist(),
                final_displacements=int((by_wash[:,:,0,-3:]>0).sum()),
                fourth_to_final=by_wash[:,:,0,[2,-3,-2,-1]].mean(0).tolist())


def analyze(x,t,pred,order,native):
    pair=x[:,:14].reshape(256,2,7,16)
    cues=np.take_along_axis(x[:,14:],t[:,5:,None],axis=1)
    target=pair[:,:,[1,3]]
    matrix,base=classic(pair,cues)
    collision=(matrix[:,0]==matrix[:,1]).all((1,2))
    need(collision[t[:,0]<64].all(),"lost signed symmetry")
    out={k:pair_scores(v,target) for k,v in base.items()}
    direction=target-target[:,:,::-1]
    single=writes=None
    for k in ROUTES:
        anchors,early,values=arrange(t,pred[k],order)
        if k=="j_residual":
            single=decision((anchors*direction[:,0]).sum(-1))
            writes=decision((early*direction).sum(-1))
        out[k]=pair_scores(values[:,:,:,0],target)
        out[k+"_swap"]=pair_scores(values[:,:,:,1],target)
    changes={}
    for k in ("residual","linear"):
        a,b=out["j_"+k],out["dense_"+k]
        changes[k]=int((a["match"]!=b["match"]).sum())
    dist=np.array([y["distances"] for y in native["history"]])
    need(dist.shape==(256,2,9) and np.isfinite(dist).all() and (dist[:,:,6:]>0).all(),"state evidence")
    dist[:,:,6:]=np.take_along_axis(dist[:,:,6:],t[:,None,5:],axis=2)
    grid=np.empty((128,2),int)
    grid[t[:,0],t[:,1]]=np.arange(256)
    rng=np.random.default_rng(380681)
    panels={name:panel(g,out,single,writes,collision,dist,rng.integers(64,size=(60000,64)))
            for name,g in zip(("polarity","image"),np.split(grid,2))}
    need(np.all(out["current"]["key"]==.5) and np.all(out["current"]["recent"]==.5),"balance")
    return dict(panels=panels,dense_changes=changes,
                addressed=all(r["passed"] for r in panels.values()),
                recency=all(r["recency_passed"] for r in panels.values()))
