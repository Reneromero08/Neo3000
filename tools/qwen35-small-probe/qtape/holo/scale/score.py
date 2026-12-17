"""Paired, frozen readouts of the pre-vocabulary traces. No model dependencies."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

N,C,D=800,500,16
E=N-C
VIEWS=2
WIDTH={'08':1024,'2':2048}
LAYERS=('block6','block12','block24','final')
LABELS=np.eye(10)


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def unit(x):
    norm=np.linalg.norm(x,axis=1,keepdims=True)
    check(np.min(norm)>1e-14 and np.isfinite(norm).all(),'zero or invalid row')
    return x/norm


def center(x):
    return x-x[:C].mean(0)


def standard(x):
    return unit(center(x))


def centroid(x,y):
    return unit(LABELS[y[:C]].T@x[:C])


def predict(x,w):
    return (x@w.T).argmax(1)


def ridge(a,b):
    # Features already centered and scaled. Leave the target intercept unpenalized.
    x=center(a)
    gram=x[:C]@x[:C].T
    coef=np.linalg.solve(gram+0.1*np.eye(C),x[:C]@x[C:].T).T
    return coef@center(b)[:C]+b[:C].mean(0)


def pair_shuffle():
    return np.random.default_rng(17931).permutation(C)


def shuffled(x):
    return np.concatenate([x[pair_shuffle()],x[C:]],axis=0)


def sq(a):
    return (a*a).sum(1)


def cosine(a,b):
    return np.sum(unit(a)*unit(b),axis=1)


def boot_indices(y):
    rng=np.random.default_rng(12534)
    bins=[np.flatnonzero(y[C:]==i) for i in range(10)]
    check(all(len(b)==30 for b in bins),'unbalanced')
    return np.hstack([rng.choice(b,(4000,len(b))) for b in bins])


def interval(values,draw):
    z=np.array(values,dtype=float)
    check(z.shape==(E,),'bootstrap unit')
    low,high=np.quantile(z[draw].mean(1),[.025,.975])
    return [float(z.mean()),float(low),float(high)]


def classify(z,y,draw):
    p=predict(z[C:],centroid(z,y))
    lin=ridge(z,LABELS[y]).argmax(1)
    wrong=predict(z[C:],centroid(z,shuffled(y)))
    return dict(accuracy=interval(p==y[C:],draw),linear=float(np.mean(lin==y[C:])),
                permuted=float(np.mean(wrong==y[C:])),predictions=p.tolist())


def forecast(x,target):
    out=ridge(x,target)
    baseline=sq(center(target)[C:])
    err=sq(out-target[C:])
    wrong=sq(ridge(x,shuffled(target))-target[C:])
    return dict(skill=float(1-err.sum()/baseline.sum()),
                shuffle_skill=float(1-wrong.sum()/baseline.sum()),
                cosine=float(cosine(out,target[C:]).mean()),
                exact=int(np.sum(np.all(out==target[C:],axis=1))),
                error=err.tolist(),base=baseline.tolist())


def project(z):
    x=center(z)
    val,u=np.linalg.eigh(x[:C]@x[:C].T)
    idx=np.arange(C-1,C-D-1,-1)
    check(val[idx[-1]]>1e-10*val[-1],'rank')
    load=x[:C].T@(u[:,idx]/np.sqrt(val[idx]))
    sign=np.sign(load[np.argmax(abs(load),axis=0),np.arange(D)])
    return unit(x@(load*sign))


def rotate(a,b):
    left,_,right=np.linalg.svd(a[:C].T@b[:C],full_matrices=False)
    return left@right


def cka(a,b):
    def kernel(x):
        f=x[C:]-x[C:].mean(0)
        k=f@f.T
        return k/np.sqrt((k*k).sum())
    return float(np.sum(kernel(a)*kernel(b)))


def geometry(a,b,y,draw):
    u,v=project(a),project(b)
    q=rotate(u,v)
    bad=rotate(shuffled(u),v)
    ans={'cka':cka(a,b)}
    def read(z,dest):
        ids=(z@dest[C:].T).argmax(1)
        p=predict(z,centroid(dest,y))
        return dict(retrieval=interval(ids==np.arange(E),draw),
                    transfer=interval(p==y[C:],draw),nearest=ids.tolist(),predictions=p.tolist())
    for name,r in [('aligned',q),('unaligned',np.eye(D)),('permuted',bad)]:
        ans[name]=[read(u[C:]@r,v),read(v[C:]@r.T,u)]
    return ans


def bypass(raw,alt,y,draw):
    clean=standard(raw)
    w=centroid(clean,y)
    p=predict(clean[C:],w)
    shadow=unit(alt-raw[:C].mean(0))
    q=predict(shadow,w)
    delta=np.sqrt(sq(raw[C:]-alt)/sq(raw[C:]))
    same=np.all(raw[C:].astype('<f4').view('<u4')==alt.astype('<f4').view('<u4'),axis=1)
    return dict(exact=int(same.sum()),rel_l2=float(delta.mean()),max_l2=float(delta.max()),
                flips=int((p!=q).sum()),accuracy=interval(q==y[C:],draw),
                change=interval((q==y[C:])*1.-(p==y[C:]),draw),predictions=q.tolist())


def read_capture(path,w):
    check(path.stat().st_size==4*w*VIEWS*(4*N+2*E),'trace size')
    raw=np.fromfile(path,dtype='<f4')
    check(np.isfinite(raw).all(),'finite')
    split=4*N*w*VIEWS
    whole=raw[:split].reshape(VIEWS,N,4,w).astype(float)
    skip=raw[split:].reshape(2,VIEWS,E,w).astype(float)
    check(all(np.any(whole[:,:,k]!=whole[:,:,k+1]) for k in range(3)),'taps')
    return whole,skip


def measure(x,y,whole,skip,draw):
    early,mid,last,final=(whole[:,i] for i in range(4))
    z=standard(final)
    classes={k:classify(standard(f),y,draw) for k,f in zip(LAYERS,(early,mid,last,final))}
    future={k:forecast(a,z) for k,a in [('pixels',standard(x)),('early',standard(early)),('mid',standard(mid))]}
    delta=last-mid
    inc=forecast(standard(mid),delta)
    inc['skill_vs_copy']=float(1-sum(inc['error'])/sq(delta[C:]).sum())
    inc['input_skill']=forecast(standard(x),delta)['skill']
    removed={str(k):bypass(final,t,y,draw) for k,t in zip((13,21),skip)}
    return dict(classes=classes,future=future,increment=inc,removed=removed)


def paired(results,raw,y,draw):
    def hits(m):
        if m=='pixels':
            pred=[raw['predictions']]
        else:
            pred=[v['classes']['final']['predictions'] for v in results[m]]
        return (np.array(pred)==y[C:]).mean(0)
    def avg(m,field):
        return np.mean([v['future']['mid'][field] for v in results[m]],axis=0)
    a,b=hits('08'),hits('2')
    pixels=hits('pixels')
    ratio=[]
    for m in ('08','2'):
        e,g=avg(m,'error'),avg(m,'base')
        ratio.append(np.r_[e.sum()/g.sum(),e[draw].sum(1)/g[draw].sum(1)])
    diff=ratio[0]-ratio[1]
    return dict(accuracy_08=interval(a,draw),accuracy_2=interval(b,draw),
                larger_minus_smaller=interval(b-a,draw),small_minus_pixels=interval(a-pixels,draw),
                large_minus_pixels=interval(b-pixels,draw),
                mid_skill_delta=[float(diff[0]),*map(float,np.quantile(diff[1:],[.025,.975]))])


def run(root,key):
    with np.load(key,allow_pickle=False) as data:
        x=data['x']
        y=data['y']
        ix=data['ix']
    check(x.shape==(N,64) and y.shape==(N,) and len(np.unique(ix))==N and
          ix[:C].max()<ix[C:].min() and np.all(np.bincount(y[:C])==50),'key')
    draw=boot_indices(y)
    raw=classify(standard(x),y,draw)
    results,final,geo,records={},{},{},{}
    for m,w in WIDTH.items():
        path=root/('neo-scale-v1-'+m+'-digits.bin')
        meta=json.loads(path.with_suffix('.json').read_bytes())
        check(meta['output']==digest(path.read_bytes()) and meta['exit']==0 and meta['mode']=='digits','receipt')
        records[m]=meta['output']
        whole,skip=read_capture(path,w)
        results[m]=[measure(x,y,a,skip[:,v],draw) for v,a in enumerate(whole)]
        final[m]=[a[:,3].copy() for a in whole]
        geo['views_'+m]=geometry(*final[m],y,draw)
    for v in range(VIEWS):
        geo['sizes_'+str(v)]=geometry(final['08'][v],final['2'][v],y,draw)
    # Repeated signed permutations preserve the pixel kernel exactly.
    geo['pixels']=geometry(x,x,y,draw)
    return dict(captures=records,key=digest(np.stack([ix,y]).astype('<i4').tobytes()),
                pixels=raw,models=results,geometry=geo,paired=paired(results,raw,y,draw))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,allow_nan=False))
