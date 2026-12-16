"""Train on the 768 locked neutral anchors. Evaluate spent subjects separately."""
import sys
from pathlib import Path
import numpy as np
from functools import lru_cache
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'neutral182'
sys.path.insert(0,str(OLD))
import blind182 as base
import geometry182 as g
import station_launch as l
from station_launch import sha,check,encode,packet,ROOT,H,git,rev
from geometry182 import TAGS,apply,ridge
import json
ID='neo-infinity-cal-183'
ARMS=('frozen','gain','own32','joint32','direct256','own256','unsupervised','omit','joint','wrong','unit')


def file(k):
    return ROOT/'lab'/(ID+'-'+k)


def save(k,b):
    with file(k).open('xb') as f:
        f.write(b)
    check(file(k).read_bytes()==b,'write')


def meta(k):
    return json.loads(file(k+'.json').read_bytes())


def coordinates(k,h,p):
    tag='N'+k
    return ((h.astype(float)-p[tag+'mu'])@p[tag+'P'])/p[tag+'256scale']


def gain(v,t):
    a=(v*t).sum()/(v*v).sum()
    check(a>0,'positive gain')
    return float(a)


def chart(z,y,weight):
    # Regularized MAXVAR GCCA. A shared 32-dimensional training chart,
    # plus three linear encoders and one pooled regression.
    terms=[]
    for x in [z[k] for k in TAGS]+[y]:
        x=x-x.mean(0)
        c=x.T@x
        terms.append(x@np.linalg.solve(c+.001*np.trace(c)*np.eye(len(c)),x.T))
    m=sum(terms[:3])/3+weight*terms[3]
    ev,u=np.linalg.eigh(m)
    check(ev[-32]>1.e-8,'rank')
    target=u[:,-32:]*np.sqrt(len(y)/32)
    maps={k:ridge(z[k],target) for k in TAGS}
    enc={k:apply(z[k],maps[k]) for k in TAGS}
    def head(keys):
        return ridge(np.vstack([enc[k] for k in keys]),np.tile(y,(len(keys),1)))
    return maps,head(TAGS),{k:head(TAGS.replace(k,'')) for k in TAGS}


def compose(a,b):
    return np.vstack([a[:-1]@b[:-1],a[-1]@b[:-1]+b[-1]])


@lru_cache(None)
def fit():
    p,w,_=base.frozen()
    y=base.frames()[:768].astype(float)/524288
    bank=g.data('cal')
    z={k:coordinates(k,bank[k][:768],p) for k in TAGS}
    out={}
    stats={}
    def add(k,name,t):
        out[k+name]=t
    for k in TAGS:
        name='N'+k
        add(k,'mu',p[name+'mu'])
        add(k,'P',p[name+'P']/p[name+'256scale'])
        for n in (32,256):
            t=name+str(n)
            r=p[t+'R'][0]
            proj=np.eye(256,n)*(p[name+'256scale']/p[t+'scale'])
            head=p['N'+str(n)+'decoder']
            a=np.vstack([proj@r@head[:-1],head[-1]])
            add(k,'frozen' if n==32 else 'direct256',a)
            if n==32:
                stats[k]=gain(apply(z[k],a),y)
                add(k,'gain',a*stats[k])
            own=p[t+'own']
            add(k,'own'+str(n),np.vstack([proj@own[:-1],own[-1]]))
    for name,n,weight in [('joint32',32,1.),('unsupervised',256,0.),('joint',256,1.)]:
        maps,head,omit=chart({k:z[k][:,:n] for k in TAGS},y,weight)
        for k in TAGS:
            m=maps[k]
            a=np.vstack([np.eye(256,n)@m[:-1],m[-1]])
            add(k,name,compose(a,head))
            if name=='joint':
                add(k,'map',a)
                add(k,'omit',compose(a,omit[k]))
                add(k,'wrong',compose(a,np.vstack([np.roll(head[:-1],11,axis=0),head[-1]])))
                out['decoder']=head
    return out,w,dict(gains=stats,hashes={k:sha(v.tobytes()) for k,v in {**out,**w}.items()})


def forecast(a,p):
    result={}
    for k in TAGS:
        z=(a[k].reshape(-1,a[k].shape[-1]).astype(float)-p[k+'mu'])@p[k+'P']
        code=apply(z,p[k+'map'])
        shared=apply(code,p['decoder'])
        check(np.max(abs(shared-apply(z,p[k+'joint'])))<1.e-10,'factorization')
        values=[apply(z,p[k+t]) for t in ARMS[:-1]]
        values.append(shared/np.linalg.norm(shared,axis=1,keepdims=True))
        result[k+'code']=code
        result[k+'pred']=np.stack(values,axis=1)
    return result


def spent():
    p,w,r=fit()
    x=base.cues()/524288.
    a=g.data('blind')
    z=forecast(a,p)
    q=base.questions()[0]
    ask=lambda v:base.evaluate.questions(v,q)
    truth=ask(x)
    for k in TAGS:
        d={}
        for n,tag in enumerate(ARMS):
            v=z[k+'pred'][:,n]
            if tag=='frozen':
                check(np.max(abs(v-a['N'+k+'32'][:,1].reshape(-1,16)))<1.e-10,'legacy')
            err=((x-v)**2).reshape(-1,2,8).mean((0,2))
            hits=(ask(v)*truth>0).mean((0,1,3))
            d[tag]=dict(mse=err.tolist(),accuracy=hits.tolist())
            print(k,tag,np.round(err,5),np.round(hits,4))
        r[k]=d
    return r


if __name__=='__main__':
    r=spent()
    if not file('fit.json').exists():
        save('fit.json',encode(r))
    check(file('fit.json').read_bytes()==encode(r),'fit')
