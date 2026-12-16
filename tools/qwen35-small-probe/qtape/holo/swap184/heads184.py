"""Freeze both permutations per model on public 182 states. No new model calls."""
import sys
from pathlib import Path
from functools import lru_cache
import json
import numpy as np

HERE=Path(__file__).resolve().parent
Q=HERE.parent/'cal183'
sys.path.insert(0,str(Q))
import replay183
from replay183 import study183 as prev
from fit183 import base,g,check,packet,sha,encode,git,rev,ROOT,H,l
import qualify
import wire183
ID='neo-infinity-swap-184'
MODELS='DB'
OPS='SR'
SPECS=('native','common001','common030','equal001','equal030')


def file(k):
    return ROOT/'lab'/(ID+'-'+k)


def meta(k):
    return json.loads(file(k+'.json').read_bytes())


def save(k,payload):
    with file(k).open('xb') as f:
        f.write(payload)
    check(file(k).read_bytes()==payload,'save')


def op(tag,x,u):
    check(tag in ('S','R'),'operation')
    return qualify.operation('D' if tag=='S' else 'B',x,u)


def read(t,w):
    return qualify.predict(t,w)


def equal_heads(t,y):
    # Train-only PCA after the original live-minus-cut and cut scaling.
    a,b=np.moveaxis(t.astype(float),1,0)
    z=np.column_stack([a-b,b])
    mu=z.mean(0)
    z-=mu
    scales=np.repeat([np.sqrt(np.mean(q*q)) for q in np.hsplit(z,2)],b.shape[1])
    z/=scales
    _,s,vt=np.linalg.svd(z,full_matrices=False)
    check(len(s)>=768 and s[767]>1.e-8,'rank')
    p=vt[:768].T
    q=z@p
    result={}
    for suffix,penalty in [('001',.001),('030',.03)]:
        v=np.linalg.solve(q.T@q+penalty*len(t)*np.eye(768),q.T@(y-y.mean(0)))
        w=p@v/scales[:,None]
        result['equal'+suffix]=np.vstack([w,y.mean(0)-mu@w])
    return result


@lru_cache(None)
def heads():
    _,old=prev.frozen()
    bank=g.data('pairs')
    rows=qualify.pairs()
    reports={}
    out={}
    train=slice(1536)
    test=slice(1792,None)
    y=np.column_stack([op(tag,**rows) for tag in OPS])
    for k,orig,penalty in [('D','S',.001),('B','R',.03)]:
        check(int(old[k+'layer'])==1,'original depth')
        h=bank[k][:,0]
        shared=equal_heads(h[train],y[train])
        for tag,j in [('S',0),('R',16)]:
            t=y[:,j:j+16]
            name=k+tag
            w=qualify.fit(h[train],t[train],penalty)
            if tag==orig:
                check(np.array_equal(w,old[k+'w']),'original coefficient bytes')
            out[name+'native']=w
            for suffix,reg in [('001',.001),('030',.03)]:
                out[name+'common'+suffix]=w if reg==penalty else qualify.fit(h[train],t[train],reg)
                out[name+'equal'+suffix]=shared['equal'+suffix][:,j:j+16].copy()
            live=qualify.quality(read(h[test],w),t[test])
            cut=qualify.quality(qualify.predict(h[test],w,True),t[test])
            reports[name]=dict(penalty=penalty,live=live,cut=cut,
                passed=live['rank']>=.65*2048 and cut['rank']==0 and live['mse']<=.9*cut['mse'])
    return out,dict(native=reports,hashes={k:sha(v.tobytes()) for k,v in out.items()})


def local_losses(a,weights,operands):
    z=a['z'].reshape(-1,16)
    loss={}
    for i,k in enumerate(MODELS):
        t=a[k+'one'].reshape(len(z),2,-1)
        u=operands[:,i].reshape(-1,16)
        for tag in OPS:
            for name in SPECS:
                v=read(t,weights[k+tag+name])
                loss[name+k+tag]=((v-op(tag,z,u))**2).mean(1)
    return loss


def public():
    params,r=heads()
    a=wire183.data('relay')
    u=prev.late()[1]
    losses=local_losses(a,params,u)
    r['spent183']={n:float(v.mean()) for n,v in losses.items()}
    check(all(cell['passed'] for cell in r['native'].values()),'self test')
    b=encode(r)
    if not file('fit.json').exists():
        save('fit.json',b)
    check(file('fit.json').read_bytes()==b,'calibration')
    for name,v in r['native'].items():
        print(name,v['live']['rank'],v['live']['mse'],v['cut']['mse'])
    print(r['spent183'])


if __name__=='__main__':
    public()
