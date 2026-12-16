"""Separate 173 orientation diagnostic. Inputs are the spent OP166 archive."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'certified'),str(HERE.parent/'horizon')]
import judge as old
import cones
SOURCE='e8de433b4c4aabadd978601a2ef6e9a2f2a0c7761338beb236e4a22878107274'
ID='neo-infinity-frames-173'
check=old.check


def flip(v):
    return v[...,::-1]


def grams(x,y):
    parts=[float(z).as_integer_ratio() for z in (*x,*y)]
    m=max(b for _,b in parts)
    v=[a*(m//b) for a,b in parts]
    a,b=v[:16],v[16:]
    return sum(i*j for i,j in zip(a,b)),sum(i*i for i in a),sum(i*i for i in b)


def law(x,y,ok):
    values=cones.batch([grams(a,b) if v else None for a,b,v in
                        zip(x.reshape(-1,16),y.reshape(-1,16),ok.ravel(),strict=True)])
    return np.array([(a+b)/(2*cones.Q) for a,b in values]).reshape(ok.shape)


def energy(x,y,ok):
    e=(x-y)[ok]
    return {name:float(np.mean(np.sum(v*v,axis=-1))) for name,v in
            [('both',e),('even',.5*(e+flip(e))),('odd',.5*(e-flip(e)))]}


def exact_identity(x,a,b,ok):
    total=gap=F(0)
    for t,u,v in zip(x[ok].flat,a[ok].flat,b[ok].flat,strict=True):
        i,j,k=map(lambda x:F(float(x)),(t,u,v))
        total+=((i-j)**2+(i-k)**2)/2-(i-(j+k)/2)**2
        gap+=(j-k)**2/4
    check(total==gap,'parallelogram')
    return float(gap/int(ok.sum()))


def sources():
    receipt=old.d.file('results.json')
    check(sha256(receipt.read_bytes()).hexdigest()==SOURCE,'source')
    opened=old.ev.read(old.d.file('opening.json'))
    old.ev.seal(opened['seal'])
    rec,banks,pads=old.ev.verify()
    key=bytes.fromhex(opened['key'])
    data,labels=old.d.sample(key)
    raw,traffic=old.checkwire.replay(data,rec,banks,pads,None)
    rows=old.p.split(data)
    replay=dict(seal=opened['seal'],**old.assess(rows,labels,rec,banks,raw,traffic))
    check(replay==json.loads(receipt.read_bytes()),'archive')
    t=old.trials(raw)
    targets=old.intent(rows,labels)[0]
    x=targets[:,2]
    check(np.array_equal(x,flip(targets[:,3])),'world identity')
    ok=t['status'][:,7:9,2]==0
    check(np.array_equal(ok[:,0],ok[:,1]) and ok[:,0].sum()==248,'coverage')
    ok=ok[:,0]
    q=t['reply'][:,7:9,2]
    check(np.array_equal(q[:,0],flip(q[:,1])) and
          np.array_equal(np.rint(x[ok]*2**24),q[:,0][ok]),'Q24 identity')
    heads={}
    for name,y in banks['outputs'].items():
        pred=y[np.argsort(banks['order']['order'])]
        z=old.ordered(pred[:-1].reshape(384,8,16))
        check(np.array_equal(z[:,2:4],z[:,7:9]),'role replay')
        heads[name]=(z[:,7],flip(z[:,8]))
    return x,ok,heads,q[:,0]*2.**-24,replay


def study():
    cones.selfcheck()
    x,ok,heads,raw,replay=sources()
    ix=np.random.default_rng(173019).integers(32,size=(50000,32))
    def stats(values):
        by=values.mean(1)
        return dict(mean=float(by.mean()),ci95=np.quantile(by[ix].mean(1),[.025,.975]).tolist())
    results={}
    for name,(a,b) in heads.items():
        avg=.5*(a+b)
        other=np.roll(b,-1,axis=1)
        alt=ok&np.roll(ok,-1,axis=1)
        variants={'first':a,'second':b,'mean':avg,'misregistered':.5*(a+flip(b)),
                  'next':.5*(a+other)}
        metrics={k:law(x,v,alt if k=='next' else ok) for k,v in variants.items()}
        risk={k:energy(x,v,alt if k=='next' else ok) for k,v in variants.items()}
        gains={k:stats(metrics['mean']-v) for k,v in metrics.items() if k!='mean'}
        check(np.array_equal(flip(avg),.5*(flip(b)+flip(a))),'equivariance')
        exact=exact_identity(x,a,b,ok)
        check(abs((risk['first']['both']+risk['second']['both'])/2-risk['mean']['both']-exact)<1.e-13,'rounding')
        margin=x-flip(x)
        check(np.array_equal(margin,-flip(margin)),'odd contrast')
        order=old.pair(a,flip(b),margin,ok,ok)['both']
        check(order==replay['comparisons'][name]['order']['both'],'registered')
        sym=old.pair(avg,flip(avg),margin,ok,ok)['both']
        even_null=old.pair(.5*(a-flip(a)),.5*(flip(b)-b),margin,ok,ok)['both']
        check(even_null==order,'invisible even subspace')
        shared=metrics['mean']-metrics['next']
        counts=alt.sum(1)
        gain=shared*alt
        z=gain.sum(1)[ix].sum(1)/counts[ix].sum(1)
        results[name]=dict(agreement={k:stats(v) for k,v in metrics.items()},gains=gains,
                     next_on_common=dict(n=int(alt.sum()),mean=float(gain.sum()/alt.sum()),
                                         ci95=np.quantile(z,[.025,.975]).tolist()),
                     squared_error=risk,quadratic_improvement=exact,prior_order=order,
                     collapsed_order=sym,even_removed=even_null,
                     orientation_gate=all(g['ci95'][0]>0 for g in gains.values()))
    return dict(id=ID,source=SOURCE,controller=sha256(Path(__file__).read_bytes()).hexdigest(),
                results=results,completed=int(ok.sum()),raw_matched=stats(law(x,raw,ok)),
                verdict='accept' if results['residual']['orientation_gate'] else 'reject')


if __name__=='__main__':
    result=study()
    p=old.d.LAB/(ID+'.json')
    if p.exists():
        check(result==json.loads(p.read_bytes()),'replay')
    else:
        with p.open('x') as f:
            json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
            f.write('\n')
    print(result['verdict'],result['results']['residual']['agreement'])
