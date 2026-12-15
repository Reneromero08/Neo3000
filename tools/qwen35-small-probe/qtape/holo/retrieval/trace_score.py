"""Blind difference matching across interference. No estimated metric or weight."""
from fractions import Fraction
import numpy as np

from score import classic,decision,exact,interval,need


def contrast(z):
    # [frame, interference, assignment, features]. Exact dyadic decision check.
    delta=z[:,:,0]-z[:,:,1]
    score=(delta[:,0]*delta[:,1]).sum(-1)
    for pair,measured in zip(z,decision(score),strict=True):
        f=Fraction.from_float
        dot=sum((f(float(a))-f(float(b)))*(f(float(c))-f(float(d)))
                for a,b,c,d in zip(*pair.reshape(4,-1),strict=True))
        tol=f(1.e-10)
        oracle=1. if dot>tol else 0. if dot< -tol else .5
        need(measured==oracle,"exact pair")
    return score


def matched(z,t,grid,idx):
    y=z[grid].reshape(len(grid),2,2,-1)
    flips=t[grid,3]
    sign=1-2*(flips[:,0]^flips[:,1])
    raw=contrast(y)
    values=decision(raw*sign)
    tail=exact(values-.5)
    accuracy=interval(values,idx,.05)
    singles=[]
    for a,b in ((0,1),(1,0)):
        # Compare one target at a time. Do not center on the test pair.
        d=((y[:,b,:,None]-y[:,a,None,:])**2).sum(-1)
        marg=(d[:,:,1]-d[:,:,0])*sign[:,None]*[1.,-1.]
        singles.append(interval(decision(marg).mean(1),idx,.05))
    return dict(accuracy=accuracy,sign=tail,nearest=singles,scores=values.tolist(),
                margin=(raw*sign).tolist(),threshold=bool(accuracy[0]>=.60 and accuracy[1]>.5 and tail["p"]<.025))


def analyze(x,t,order,outputs,messages):
    grid=np.empty((96,2),int)
    grid[t[:,0],t[:,1]]=np.arange(len(t))
    need(np.array_equal(x[grid[:,0],21:],x[grid[:,1],21:]),"probe matching")
    idx=np.random.default_rng(380992).integers(96,size=(60000,96))
    memories,base=classic(x[:,7:21].reshape(192,2,7,16),x[:,21:])
    need(np.array_equal(memories[:,0],memories[:,1]),"matrix collision")
    z={k:matched(v,t,grid,idx) for k,v in base.items()}
    changed={}
    for name,v in {**outputs,**messages}.items():
        values=v[np.argsort(order)].reshape(192,3,3,-1)
        if name=="j_residual":
            z["unpatched"]=matched(values[:,[0,0]],t,grid,idx)
        changed[name]=int(np.sum(np.any(values[:,1]!=values[:,2],axis=-1)))
        z[name]=matched(values[:,1:],t,grid,idx)
    flips={k:sum(i!=j for i,j in zip(z["j_"+k]["scores"],z["dense_"+k]["scores"]))
           for k in ("residual","linear")}
    return dict(results=z,changed=changed,matched_probes=3,comparisons=96,collisions=192,
                flips=flips,passed=bool(z["j_residual"]["threshold"] and flips["residual"]==0))
