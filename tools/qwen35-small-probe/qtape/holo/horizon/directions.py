"""On the opened archive integrate out the probes for fixed vector estimates."""
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'paired')]
import cones
import custody as c

LAB=HERE.parents[4]/'lab'
REPORT=LAB/'neo-infinity-cones-169.json'
HASH='d9fa847ceb3b910b8aa26cc434b437a8702fd3a77366ae7ae2220bef65a04137'


def panels():
    c.check(sha256(c.data(c.path('results.json'))).hexdigest()==HASH,'archive')
    opening=c.read('opening.json')
    c.verify(opening['seal'])
    src,labels=c.scenes(bytes.fromhex(opening['scene']))
    target,_,raw,_=c.legacy.intent(c.p.split(src),labels)
    tap=c.arrays('taps',c.read('live.json')['taps'])
    ok=(tap['status'][2::3].reshape(32,6,8)[:,:2]==0).transpose(0,2,1)
    both=ok.all(2)
    c.check(both.sum()==248 and ok.sum()==500,'admitted')
    bank=c.arrays('direct-out',c.read('direct.json')['output'])
    order=c.rng(bytes.fromhex(opening['probe']),b'frozen').permutation(512)
    def recover(k):
        out=np.empty_like(bank[k])
        out[order]=bank[k]
        return out.reshape(32,8,2,16)
    x=target[:,:2].transpose(0,2,1,3)
    a=raw[:,:2].transpose(0,2,1,3)
    h=recover('residual')
    full=np.ones_like(ok)
    return x,dict(residual=(h,ok),linear=(recover('linear'),ok),
                  next_residual=(np.roll(h,-1,axis=1),np.roll(ok,-1,axis=1)),
                  compact=(a,full),matched=(a,ok),
                  disable_G=(raw[:,[0,4]].transpose(0,2,1,3),full))


def vec(a):
    return [F(float(v)) for v in a]


def sub(x,y):
    return [a-b for a,b in zip(x,y,strict=True)]


def reduce_row(x,y,valid):
    if not valid:
        return None,0.,0.
    # Scale both vectors by the same power of two. All operations here are exact.
    m=max(t.denominator for t in x+y)
    a,b=([int(t*m) for t in v] for v in (x,y))
    dot=sum(i*j for i,j in zip(a,b,strict=True))
    xx=sum(i*i for i in a)
    yy=sum(j*j for j in b)
    c.check(xx>0,'target')
    # Upper bound for half-credit correction, rounded up to a multiple of 2^-80.
    if yy:
        eps=2*F(1.e-8)*m/isqrt_lower(yy)
        upper=min(.5,math.ceil(eps*(1<<80))/(1<<80))
    else:
        upper=0.
    # Independent numerical angle via half angles of normalized chord lengths.
    a=np.array(x,float)
    b=np.array(y,float)
    a/=np.linalg.norm(a)
    if yy:
        b/=np.linalg.norm(b)
        p=1-2*math.atan2(np.linalg.norm(a-b),np.linalg.norm(a+b))/math.pi
    else:
        p=.5
    return [dot,xx,yy],p,upper


def isqrt_lower(z):
    return F(math.isqrt(z<<160),1<<80)


def records():
    x,methods=panels()
    ref={}
    for k,(values,valid) in methods.items():
        one,two=[],[]
        for a,b,mask in zip(x.reshape(-1,2,16),values.reshape(-1,2,16),valid.reshape(-1,2),strict=True):
            j,l=map(vec,a)
            u,v=map(vec,b)
            one.append(reduce_row(sub(j,l),sub(u,v),mask.all()))
            two.extend([reduce_row(j,u,mask[0]),reduce_row(l,v,mask[1])])
        ref[k]=one+two
    return ref


def packet(ref):
    return cones.packed([[row[0] for row in rows] for rows in ref.values()])


def bounds(lst):
    n=len(lst)
    # Sum endpoints in integers. The displayed values are rounded approximations.
    lo=sum(z[0] for z in lst); hi=sum(z[1] for z in lst)
    return dict(n=n,lo=lo,hi=hi,mean=(lo+hi)/(2*n*cones.Q))


def examine(ref,receipt):
    c.check(receipt['packet']==sha256(packet(ref)).hexdigest() and
            receipt['driver']==sha256((HERE/'cones.py').read_bytes()).hexdigest(),'remote pins')
    c.check(len(receipt['workers'])==6,'workers')
    results={}
    average={}
    for i,(k,rows) in enumerate(ref.items()):
        actual=receipt['workers'][i]
        z=cones.batch([r[0] for r in rows])
        c.check(actual['cpu']==i and actual['count']==len(rows) and actual['sha']==cones.digest(z)
                and actual['max_width']==max(b-a for a,b in z)
                and actual['sums']==list(map(sum,zip(*z))),'remote replay')
        stats={}
        for task,sl in [('mixed',slice(None,256)),('absolute',slice(256,None))]:
            pairs=z[sl]
            vals=rows[sl]
            approx=np.array([(l+h)/(2*cones.Q) for l,h in pairs])
            err=max(abs(p-a) for (_,p,_),a in zip(vals,approx,strict=True))
            c.check(err<1.e-13,'chord')
            stats[task]=dict(all=bounds(pairs),available=bounds([x for x,r in zip(pairs,vals) if r[0] is not None]),
                             tolerance_bound=max(r[2] for r in vals),max_chord_error=float(err))
            if task=='mixed':
                average[k]=approx.reshape(32,8).mean(1)
        results[k]=stats
    selection=np.random.default_rng(169016).integers(32,size=(50000,32))
    def measure(x):
        return dict(rate=float(x.mean()),ci95=np.quantile(x[selection].mean(1),[.025,.975]).tolist())
    bootstrap={k:measure(v) for k,v in average.items()}
    for k in ['linear','next_residual','matched']:
        bootstrap['vs_'+k]=measure(average['residual']-average[k])
    m,b=bootstrap['residual'],bootstrap['vs_next_residual']
    retained=m['ci95'][0]>.50 and b['rate']>=.10 and b['ci95'][0]>0
    return dict(source=HASH,controller=sha256(Path(__file__).read_bytes()).hexdigest(),q=cones.Q,
                archive=results,mixed=bootstrap,retained=retained,receipt=receipt)


if __name__=='__main__':
    cones.selfcheck()
    ref=records()
    if sys.argv[1:2]==['emit']:
        raw=packet(ref)
        with open(sys.argv[2],'xb') as f:
            f.write(raw)
        print(sha256(raw).hexdigest(),len(raw))
    else:
        if sys.argv[1:2]==['record']:
            journal=Path(sys.argv[2]).read_text().splitlines()
            [receipt]=[json.loads(row) for row in journal if row.startswith('{')]
            c.check(any('Deactivated successfully.' in row for row in journal),'status')
            report=examine(ref,receipt)
            report['service']=[row for row in journal if not row.startswith('{')]
            with REPORT.open('x') as f:
                json.dump(report,f,indent=2,sort_keys=True,allow_nan=False)
                f.write('\n')
        saved=json.loads(REPORT.read_bytes())
        expected=examine(ref,saved['receipt'])
        c.check(dict(expected,service=saved['service'])==saved,'drift')
        print(saved['retained'],saved['mixed'])
