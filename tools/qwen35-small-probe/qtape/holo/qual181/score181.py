"""Registered sign, ranking and selectivity gates. All statistics use whole world pairs."""
import math
import numpy as np
import receiver181 as f
from launch181 import check

OPS=('direction','agreement')
THRESHOLD=.05/40


def canonical(a,first):
    return np.where(first[...,None,None]==0,a,a[...,::-1])


def margins(z,axes):
    a,b=np.moveaxis(z@axes.swapaxes(-1,-2),-1,0)
    return np.stack([4*a,16*a*b],axis=-1)


def signs(s):
    return np.where(abs(s)>1.e-10,np.sign(s),0).astype(int)


def evaluate(d,y):
    m=signs(d)
    right=m==np.sign(y)
    rank=signs(d[:,0]-d[:,1])==np.sign(y[:,0]-y[:,1])
    return right,rank.astype(int)


def test(d):
    w=int((d>0).sum())
    l=int((d<0).sum())
    return dict(gain=float(d.mean()),win=w,loss=l,p=sum(math.comb(w+l,k) for k in range(w,w+l+1))/2**(w+l))


def interval(n,a):
    z=1.95996398454
    p=a/n
    v=z*math.sqrt(n*p*(1-p)+.25*z*z)
    return [(a+z*z/2-v)/(n+z*z),(a+z*z/2+v)/(n+z*z)]


def route(rows,axes,first,x):
    n=len(first)
    y=margins(x,axes)
    check(min(abs(y).min(),abs(y[:,0]-y[:,1]).min())>1e-12,'ambiguous truth')
    eligible=y[:,0]*y[:,1]<0
    check(eligible.sum(0).min()>=32,'discordance')
    bank={}
    for i,k in enumerate(f.ARMS):
        v=rows['margins'][:,i].reshape(n,2,2)
        bank[k]=canonical(v,first)
    bank['rotation']=canonical(rows['rotation'].reshape(n,2,2),first)
    bank['swap']=bank['live'][:,::-1]
    bank['wrong']=bank['live'][:,:,::-1]
    bank['decoded']=margins(rows['z'].reshape(n,2,16),axes)
    bank['linear']=margins(rows['linear'].reshape(n,2,16),axes)
    bank['camera']=y
    check(np.array_equal(bank['live'],bank['restore']),'rescue')
    table,ranking,correct={},{},{}
    for k,d in bank.items():
        right,r=evaluate(d,y)
        correct[k],ranking[k]=right,r
        a=right.sum((0,1))
        both=(right.all(1)&eligible).sum(0)
        counts=r.sum(0)
        table[k]=dict(single=a.tolist(),rank=counts.tolist(),joint=both.tolist(),
                      dual=int(right.all(2).sum()),dual_rank=int(r.all(1).sum()),
                      ci95=[interval(n,int(v)) for v in counts])
    live=ranking['live']
    tests={}
    spec={}
    for i,op in enumerate(OPS):
        other=1-i
        hit=ranking['replace'+str(i)][:,i]
        spared=ranking['replace'+str(other)][:,i]
        t=live[:,i]
        tests[op+'_chance']=test(2*t-1)
        tests[op+'_rotation']=test(t-ranking['rotation'][:,i])
        tests[op+'_wrong']=test(t-ranking['wrong'][:,i])
        tests[op+'_route']=test(spared-hit)
        spec[op]=dict(cost=float((t-hit).mean()),spared_changes=int((t!=spared).sum()),
                      intended_changes=int((t!=hit).sum()))
    both=correct['live'].all(2).mean(1)
    for k in ('neutral','shuffle'):
        tests['dual_'+k]=test(both-correct[k].all(2).mean(1))
    v=table['live']
    gates=dict(utility=min(v['rank'])>=.60*n and min(v['single'])>=.60*2*n and
               bool(np.all(np.array(v['joint'])>=.35*eligible.sum(0))),
               selectivity=all(a['cost']>=.10 and a['spared_changes']<=.12*n
                               and a['intended_changes']>=.65*n for a in spec.values()),
               family=all(t['p']<THRESHOLD for t in tests.values()),
               gains=all(t['gain']>=(.05 if k.startswith('dual_') else .10)
                         for k,t in tests.items() if not k.endswith('chance')))
    return dict(n=n,discordant=eligible.sum(0).tolist(),table=table,selectivity=spec,
                tests=tests,gates=gates,passed=all(gates.values()),
                conditional=dict(disagree=int((y[:,:,0]*y[:,:,1]<0).sum()),
                    both_correct=int(((y[:,:,0]*y[:,:,1]<0)&correct['live'].all(2)).sum())))


def score(a,axes,first,x):
    r={}
    for panel,part in [('attribute',slice(64)),('stroke',slice(64,96))]:
        for number,name in enumerate(('Qwen','MPNet')):
            rows={k:a[k][part,number] for k in ('margins','rotation','linear','z')}
            r[panel+'_'+name]=route(rows,axes[part].reshape(-1,2,16),first[part].ravel(),
                                 x[part].reshape(-1,2,16))
    return r
