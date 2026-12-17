"""Exact local nonlinear update, with a conventional implementation first."""
import hashlib
import math
import numpy as np

C=500
N=800
E=N-C
LOOK=np.array([round(16383*math.exp(-d/1024)) for d in range(4097)],dtype='<u2')
MASK=65535


def check(ok,why):
    if not ok:
        raise ValueError(why)


def digest(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def parts(x):
    check(x.ndim==2 and x.shape[1]==64 and x.dtype==np.uint8 and x.max()<=16,'pixels')
    return x.reshape(-1,2,4,2,4).transpose(0,1,3,2,4).reshape(-1,4,16).copy()


def distances(x,centers):
    # Independent full reference. Accumulate outside uint16.
    a,b=x.astype(np.int32),centers.astype(np.int32)
    return (a*a).sum(1)[:,None]+(b*b).sum(1)[None,:]-2*(a@b.T)


def full(images,templates):
    shape=(len(images),len(templates))
    local=np.zeros(shape,dtype=np.int64)
    total=np.zeros_like(local)
    for j in range(4):
        d=distances(images[:,j],templates[:,j])
        check(d.min()>=0 and d.max()<=4096,'distance')
        local+=LOOK[d]
        total+=d
    check(local.max()<=65532 and total.max()<=16384,'overflow')
    return local.astype('<u2'),total.astype('<u2')


def change(state,patch,prototypes,blank,method,owner=None,reverse=False):
    """Modify exactly one retained row. Never consult the other three patches."""
    n=len(state)
    check(state.shape==(n,) and state.dtype==np.dtype('<u2') and state.flags.c_contiguous,'state')
    check(patch.shape==(16,) and patch.dtype==np.uint8 and patch.max()<=16,'new patch')
    check(prototypes.shape==(n,16) and prototypes.dtype==np.uint8 and blank.shape==(n,),'table')
    check(method in ('direct','global','borrow','disable','corrupt'),'route')
    if method in ('borrow','disable','corrupt'):
        check(owner is not None and owner.shape==state.shape and owner.dtype==state.dtype
              and owner.flags.c_contiguous and not np.shares_memory(owner,state),'owner')
    sign=-1 if reverse else 1
    evaluations=0

    def delta(i):
        nonlocal evaluations
        evaluations+=1
        d=0
        for j in range(16):
            step=int(patch[j])-int(prototypes[i,j])
            d+=step*step
        b=int(blank[i])
        if method=='global':
            return sign*(d-b)
        return sign*(int(LOOK[d])-int(LOOK[b]))

    if method in ('global','direct'):
        for i in range(n):
            state[i]=(int(state[i])+delta(i))&MASK
        return evaluations
    for i in range(n):
        state[i]=(int(state[i])-int(owner[i]))&MASK
    if method!='disable':
        for i in range(n):
            owner[i]=(int(owner[i])+delta(i))&MASK
    if method=='corrupt':
        owner[0]^=1
    for i in range(n):
        state[i]=(int(state[i])+int(owner[i]))&MASK
    if method!='disable':
        for i in range(n):
            owner[i]=(int(owner[i])-delta(i))&MASK
    return evaluations


def run(x):
    quadrants=parts(x)
    templates=quadrants[:C]
    old=quadrants[C:].copy()
    old[:,3]=0
    proto=templates[:,3].copy()
    blank=distances(np.zeros((1,16),dtype=np.uint8),proto)[0].astype('<u2')
    base,base_global=full(old,templates)
    held=quadrants[C:,3].copy()
    direct,global_state=base.copy(),base_global.copy()
    restored,disabled,fault,reverse=[],[],[],[]
    counts={'direct':0,'global':0,'borrow':0}
    rng=np.random.default_rng(9917)
    loan=base.copy()
    for i,p in enumerate(held):
        for a,method in ((direct,'direct'),(global_state,'global')):
            counts[method]+=change(a[i],p,proto,blank,method)
        # Verification harness copies never enter the update.
        owner=rng.integers(0,65536,C,dtype='<u2')
        h=digest(owner)
        off=base[i].copy()
        change(off,p,proto,blank,'disable',owner)
        disabled.append(digest(owner)==h and np.array_equal(off,base[i]) and not np.array_equal(off,direct[i]))
        bad=owner.copy()
        broken=base[i].copy()
        change(broken,p,proto,blank,'corrupt',bad)
        fault.append(digest(bad)!=h and not np.array_equal(broken,direct[i]))
        counts['borrow']+=change(loan[i],p,proto,blank,'borrow',owner)
        restored.append(digest(owner)==h and np.array_equal(loan[i],direct[i]))
        back=loan[i].copy()
        change(back,p,proto,blank,'borrow',owner,reverse=True)
        reverse.append(digest(owner)==h and np.array_equal(back,base[i]))
    # No revised reference until all candidates have been produced.
    expected,expected_global=full(quadrants,templates)
    def kernel(d):
        return np.exp(-d.astype(float)/4096)
    return dict(local=expected,global_distance=expected_global,old=base,old_global=base_global,
                direct=direct,borrow=loan,global_update=global_state,
                global_embedding=kernel(global_state),global_reference=kernel(expected_global[C:]),
                counts=counts,restored=sum(restored),disabled=sum(disabled),
                corruption_detected=sum(fault),reversed=sum(reverse),table=digest(LOOK))
