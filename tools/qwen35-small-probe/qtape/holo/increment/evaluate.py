"""Independent evaluation after all model outputs have been sealed."""
import hashlib
import numpy as np

C=500
E=300


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def unit(x):
    norm=np.linalg.norm(x,axis=1,keepdims=True)
    check((norm>0).all(),'zero row')
    return x/norm


def linear(train,y):
    a=train.astype(float)
    offset=a.mean(0)
    z=unit(a-offset)
    shift=z.mean(0)
    z-=shift
    labels=np.eye(10)[y[:C]]
    bias=labels.mean(0)
    coef=z.T@np.linalg.solve(z@z.T+0.1*np.eye(C),labels-bias)
    return lambda x:(unit(x.astype(float)-offset)-shift)@coef+bias


def kernel(k,y):
    a=np.linalg.solve(k+.01*np.eye(C),np.eye(10)[y[:C]])
    return lambda z:z@a


def classify(logits):
    check(logits.shape==(E,10) and np.isfinite(logits).all(),'scores')
    return np.argmax(logits,axis=1)


def effects(old,candidate,full,head,y):
    check(all(np.isfinite(a).all() and a.shape==full.shape and a.dtype==full.dtype
              for a in (old,candidate,full)),'invalid embedding')
    pred0,pred,pred1=[classify(head(a)) for a in (old,candidate,full)]
    bits=lambda a: np.ascontiguousarray(a).view('u1').reshape(E,-1)
    same=np.all(bits(candidate)==bits(full),axis=1)
    d=np.linalg.norm(candidate.astype(float)-full,axis=1)/np.linalg.norm(full.astype(float),axis=1)
    check(np.isfinite(d).all(),'relative error')
    return dict(old=pred0.tolist(),updated=pred.tolist(),full=pred1.tolist(),old_hash=digest(old),
                new_hash=digest(candidate),reference_hash=digest(full),exact=int(same.sum()),
                old_correct=int((pred0==y).sum()),full_correct=int((pred1==y).sum()),
                updated_correct=int((pred==y).sum()),corrected=int(((pred0!=y)&(pred==y)).sum()),
                broken=int(((pred0==y)&(pred!=y)).sum()),flips_vs_full=int((pred!=pred1).sum()),
                changed_full=int(np.any(bits(old)!=bits(full),axis=1).sum()),
                relative_mean=float(d.mean()),relative_max=float(d.max()))


def score(x,y,p,m):
    labels=y[C:]
    # Match SCALE's normalization and feature centering.
    a=x.astype(float)
    a=unit(a-a[:C].mean(0))
    pred=classify(linear(a[:C],y)(a[C:]))
    read=kernel(p['local'][:C]/65532.,y)
    global_head=kernel(np.exp(-p['global_distance'][:C].astype(float)/4096.),y)
    routes={}
    for key in ('direct','borrow'):
        routes[key]=effects(p['old'],p[key],p['local'][C:],lambda v:read(v/65532.),labels)
    routes['global']=effects(np.exp(-p['old_global'].astype(float)/4096.),
                             p['global_embedding'],p['global_reference'],global_head,labels)
    for key in ('dense','solo'):
        routes[key]=effects(m[key+'_old'],m[key+'_update'],m[key+'_ref'],
                            linear(m[key+'_train'],y),labels)
    for r in routes.values():
        r['qualified']=bool(r['exact']==E and r['corrected']>0 and
                            r['full_correct']>=int((pred==labels).sum()))
    return dict(labels=labels.tolist(),pixels=pred.tolist(),pixel_correct=int((pred==labels).sum()),
                routes=routes)
