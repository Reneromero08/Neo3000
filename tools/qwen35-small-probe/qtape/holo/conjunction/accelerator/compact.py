"""Exact ternary agreement by bicolored ordering, without GPU, ranks file or census."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import panel as p
from panel import check


def halves(v):
    a=[float(t).as_integer_ratio() for t in v]
    d=max(z[1] for z in a)
    vals=[i*(d//j) for i,j in a]
    n=len(vals)//2
    def sums(xs):
        total=[0]
        for x in xs:
            total=total+[s+x for s in total]+[s-x for s in total]
        return total
    return sums(vals[:n])+sums([-v for v in vals[n:]])


def tied(a):
    h=len(a)//2
    freq=Counter(a[:h])
    return (sum(freq[t] for t in a[h:])-1)//2


def ordering(x):
    by=sorted(range(len(x)),key=x.__getitem__)
    ends=[i for i in range(1,len(by)) if x[by[i-1]]!=x[by[i]]]+[len(by)]
    return by,ends


def count(ordered,y):
    # A pair has credit in half units of 1+sign(dx)*sign(dy). Exclude
    # same-color pairs, query tied abscissas before inserting any of them.
    order,ends=ordered
    h=len(y)//2
    positions={v:i for i,v in enumerate(sorted(set(y)),1)}
    m=len(positions)
    rank=[positions[t] for t in y]
    bins=[[0]*(m+1) for _ in range(2)]
    same=[[0]*(m+1) for _ in range(2)]
    seen=[0,0]
    corr=start=0
    for end in ends:
        for i in order[start:end]:
            j=int(i<h)
            tree=bins[j]
            t=rank[i]
            corr+=same[j][t]-seen[j]
            t-=1
            while t:
                corr+=2*tree[t]
                t&=t-1
        for i in order[start:end]:
            j=int(i>=h)
            tree=bins[j]
            t=rank[i]
            seen[j]+=1
            same[j][t]+=1
            while t<=m:
                tree[t]+=1
                t+=t&-t
        start=end
    check(corr%2==0 and abs(corr)<h*h,'reflection')
    return (h*h-1+corr)//2


def selftest():
    rng=np.random.default_rng(175)
    for d in (2,4,6):
        for k in range(24):
            x,y=rng.integers(-2,3,size=(2,d))
            if k==0:
                y[:]=0
            if k==1:
                y[:]=x
            if k==2:
                y[:]=-x
            s=np.array(list(product((-1,0,1),repeat=d)))[:(3**d-1)//2]
            a=s@x
            b=s@y
            check(tied(halves(y))==int((b==0).sum()),'tie')
            check(count(ordering(halves(x)),halves(y))==int((1+np.sign(a*b)).sum()),'direct')


def main():
    selftest()
    # Rebuild forecasts independently of the packed int128 device file.
    r=p.r
    check(p.sha(r.c.data(r.path('results.json')))==p.SOURCE,'source')
    data,labels=r.verify_draw()
    t,end,trace,_=r.sender(data)
    _,ix,_=r.grid(t,end,r.key('shuffle'))
    x,_,raw,_=r.c.legacy.intent(r.c.p.split(data),labels)
    bank=r.prediction()
    def original(k):
        v=bank[k][np.argsort(ix)].reshape(32,8,4,16)
        return v[:,:,0],v[:,:,1,::-1]
    a,b=original('residual')
    u,v=original('linear')
    heads=np.stack([a,b[...,::-1],(a+b[...,::-1])/2,(u+v[...,::-1])/2,(a+b)/2,
                    (a+np.roll(b[...,::-1],-1,axis=1))/2,raw[:,2],u],axis=2)
    rows=[]
    for target,comp in zip(x[:,2].reshape(-1,16),heads.reshape(-1,8,16),strict=True):
        ta=halves(target)
        order=ordering(ta)
        ys=[halves(z) for z in comp]
        rows.append(dict(half=[count(order,z) for z in ys],ties=[tied(z) for z in ys]+[tied(ta)]))
    audit=p.read('audit')['observation']['rows']
    check(len(rows)==len(audit)==256 and all(a[k]==b[k] for a,b in zip(rows,audit,strict=True)
          for k in ('half','ties')),'all exact row counts')
    raw=json.dumps(rows,sort_keys=True,separators=(',',':')).encode()
    obj=dict(id=p.NAME+'-compact',audit=p.sha(r.c.data(p.path('audit'))),
             implementation=p.sha(Path(__file__).read_bytes()),source=p.SOURCE,
             counts=p.sha(raw),rows=len(rows),half_scores=2048,tie_counts=2304,
             questions_per_row=p.N,partial_sums_per_vector=2*3**8,selfchecks=72)
    p.store('compact',obj)
    print(obj)


if __name__=='__main__':
    if sys.argv[1:]==['test']:
        selftest()
    else:
        main()
