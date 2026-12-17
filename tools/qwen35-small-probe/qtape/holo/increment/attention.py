"""Two continuous rows. The update path receives only the lower row and a cache."""
import math
import numpy as np

WIDTH=384


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def maps():
    rng=np.random.default_rng(6619)
    return [[(rng.permutation(32),rng.choice([-1,1],32)) for _ in range(12)] for _ in range(2)]


def sensor(x,scheme):
    check(x.ndim==2 and x.shape[1]==32,'half')
    return np.concatenate([((x[:,p].astype(float)-5)*0.01)*sign for p,sign in scheme],axis=1).astype('f')


def ln(w,name,x):
    u=x-x.mean(1,keepdims=True)
    u/=np.sqrt(np.mean(u*u,axis=1,keepdims=True)+1e-12)
    return u*w[name+'.weight']+w[name+'.bias']


def start(w,x,pos):
    return ln(w,'embeddings.LayerNorm',x+w['embeddings.token_type_embeddings.weight'][0]
              +w['embeddings.position_embeddings.weight'][pos])


def dense(w,name,x):
    return x@w[name+'.weight'].T+w[name+'.bias']


def heads(w,name,x):
    return dense(w,name,x).reshape(len(x),12,32)


def kv(w,p,x):
    return tuple(heads(w,p+'attention.self.'+k,x) for k in ('key','value'))


def mix(q,left,right):
    (a,u),(b,v)=left,right
    logit=np.sum(q*(b-a),axis=2,keepdims=True)/np.float32(math.sqrt(32))
    # Two-position softmax, stable even for highly unbalanced rows.
    z=np.exp(-np.abs(logit))
    w=np.where(logit>=0,1/(1+z),z/(1+z))
    return ((1-w)*u+w*v).reshape(-1,WIDTH)


def finish(w,p,x,mixed):
    z=ln(w,p+'attention.output.LayerNorm',x+dense(w,p+'attention.output.dense',mixed))
    h=dense(w,p+'intermediate.dense',z)
    erf=np.fromiter(map(math.erf,(h/np.float32(math.sqrt(2))).flat),dtype='f',count=h.size)
    a=.5*h*(1+erf.reshape(h.shape))
    return ln(w,p+'output.LayerNorm',z+dense(w,p+'output.dense',a))


def solo(w,features,pos):
    x=start(w,features,pos)
    for i in range(6):
        p=f'encoder.layer.{i}.'
        x=finish(w,p,x,dense(w,p+'attention.self.value',x))
    return x


def pair(w,upper,lower):
    a,b=start(w,upper,0),start(w,lower,1)
    cache=[]
    for i in range(6):
        p=f'encoder.layer.{i}.'
        left,right=kv(w,p,a),kv(w,p,b)
        cache.append(left)
        a=finish(w,p,a,mix(heads(w,p+'attention.self.query',a),left,right))
        b=finish(w,p,b,mix(heads(w,p+'attention.self.query',b),left,right))
    return (a+b)*.5,(cache,a)


def update(w,lower,saved):
    cache,upper=saved
    b=start(w,lower,1)
    for i,left in enumerate(cache):
        p=f'encoder.layer.{i}.'
        b=finish(w,p,b,mix(heads(w,p+'attention.self.query',b),left,kv(w,p,b)))
    return (upper+b)*.5


def match(a,b):
    check(a.shape==b.shape and a.dtype==b.dtype==np.float32,'format')
    return np.all(a.view('<u4')==b.view('<u4'),axis=1)


def run(w,ref,x):
    m0,m1=maps()
    ta=sensor(x[:500,:32],m0)
    tb=sensor(x[:500,32:],m1)
    # Independently evaluate every attention head and feed-forward in double.
    a=pair(w,ta[:4],tb[:4])[0]
    b=np.stack([ref.reference(w,np.stack([u,v])).mean(0) for u,v in zip(ta[:4],tb[:4])])
    err=float(np.max(np.abs(a-b)))
    check(err<3e-4,'reference')
    dense_train=pair(w,ta,tb)[0]
    solo_train=(solo(w,ta,0)+solo(w,tb,1))*.5
    partial=x[500:].copy().reshape(-1,8,8)
    partial[:,4:,4:]=0
    old_top=sensor(partial[:,:4].reshape(-1,32),m0)
    old_lower=sensor(partial[:,4:].reshape(-1,32),m1)
    old_dense,saved=pair(w,old_top,old_lower)
    retained=partial[:,4:,:4].copy()
    old_upper=solo(w,old_top,0)
    old_solo=.5*(old_upper+solo(w,old_lower,1))
    check(match(update(w,old_lower,saved),old_dense).all(),'no edit')
    patch=x[500:].reshape(-1,8,8)[:,4:,4:].copy()
    lower=sensor(np.concatenate([retained,patch],axis=2).reshape(-1,32),m1)
    dense_update=update(w,lower,saved)
    solo_update=.5*(old_upper+solo(w,lower,1))
    # Independent full calls only after both candidates have been materialized.
    top=sensor(x[500:,:32],m0)
    bottom=sensor(x[500:,32:],m1)
    dense_ref,other=pair(w,top,bottom)
    solo_ref=.5*(solo(w,top,0)+solo(w,bottom,1))
    rows=[old_dense,dense_train,dense_update,dense_ref,old_solo,solo_train,solo_update,solo_ref]
    check(all(np.isfinite(z).all() for z in rows),'nonfinite')
    return dict(zip(('dense_old','dense_train','dense_update','dense_ref',
                     'solo_old','solo_train','solo_update','solo_ref'),rows),
                upper_changed=int((~match(saved[1],other[1])).sum()),
                reference_max=err,
                kv_bytes=sum(t.nbytes for pair_ in saved[0] for t in pair_)//300,
                upper_bytes=old_upper.nbytes//300,retained_pixels=retained.nbytes//300)
