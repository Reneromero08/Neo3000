"""177. Public geometry, online reader and V16 callbacks. No answer keys."""
import numpy as np
import engine as e
from engine import check
import loans

ID = 'neo-infinity-feral-177'
N = 128
ARMS = ('j','linear','raw','q14','signed','gated','full','square','wrong',
        'alone','global_mean','reverse','no_gate','ridge','fixed','static_frame','perm3')


def norm(x):
    return np.sqrt((x*x).sum(-1,keepdims=True))


def unit(x):
    d = norm(x)
    check(np.isfinite(d).all() and (d>1.e-12).all(),'direction')
    return x/d


def nearest(j,bank):
    sim = unit(j) @ unit(np.asarray(bank['keys'])).T
    check(sim.shape==(8,248) and np.isfinite(sim).all(),'keys')
    ix = np.argsort(-sim,axis=1,kind='stable')[:,:3]
    return ix,sim


def table_rows(bank,ix):
    values = np.asarray(bank['values'],dtype='<i4')
    return np.concatenate((values[ix].transpose(1,0,2),
                           np.rint(values[np.asarray(bank['permutation'])[ix]].mean(1)).astype('<i4')[None]))


def frame(v,j,cut,reverse=False,flat=False):
    """Causal frame using up to three previous rays, before temporal smoothing."""
    out = v.copy()
    mass = np.zeros(len(v))
    for t in range(1,len(v)):
        prev = np.arange(max(0,t-3),t)
        sim = j[prev] @ j[t]
        affinity = np.clip((sim-cut)/(1-cut),0,1)
        # Recent observations contribute more. Reverse only earlier slots.
        weights = 2.**(prev-(t-1))
        if reverse:
            weights = weights[::-1]
        if flat:
            weights = np.ones_like(weights)
        w = weights*affinity
        mass[t] = w.sum()/weights.sum()
        out[t] = unit(v[t]+.5*(w@v[prev])/weights.sum())
    return out,mass


def decode(j,z,bank,rows):
    """Use the three returned value vectors, never their targets on this draw."""
    ix,sim = nearest(j,bank)
    x = np.asarray(bank['values'],dtype=float)
    neighbors = rows[:3].astype(float)
    mean = neighbors.mean(0)
    z0 = unit(z)
    def combine(v):
        return unit(z0+unit(v))
    signed = combine(mean)
    # Gate on the observed local tail and the concentration of the three rays.
    third = np.take_along_axis(sim,ix,axis=1)[:,-1]
    threshold = bank['cut']
    coherence = norm(unit(neighbors).mean(0)).ravel()
    use = (third>=threshold)&(coherence>=bank['coherence'])
    gated = np.where(use[:,None],signed,z0)
    nj = unit(j)
    full,mass = frame(gated,nj,threshold)
    sq = np.argsort(-sim**2,axis=1,kind='stable')[:,:3]
    perm3 = combine(rows[3].astype(float))
    wrong = frame(np.where(use[:,None],perm3,z0),nj,threshold)[0]
    directions = dict(perm3=perm3,signed=signed,gated=gated,full=full,
        square=combine(x[sq].mean(1)),wrong=wrong,alone=unit(mean),
        global_mean=combine(x.mean(0)),reverse=frame(gated,nj,threshold,reverse=True)[0],
        no_gate=frame(signed,nj,threshold)[0],
        fixed=frame(np.where((third>=.159)[:,None],signed,z0),nj,threshold)[0],
        static_frame=frame(gated,nj,threshold,flat=True)[0])
    reads = {k:v*norm(z) for k,v in directions.items()}
    reads['ridge'] = unit(np.column_stack([nj,np.ones(8)])@bank['ridge'])*norm(z)
    aux = dict(index=ix,third=third,coherence=coherence,gate=use,mass=mass)
    return reads,aux


def predict(cue,j,z,linear,bank,rows):
    reads,aux = decode(j,z,bank,rows)
    cal = bank['cal']
    h = e.hypotheses(cue,z,linear,cal)
    del h['shuffled']
    h.update({k:e.neural(v,cal['j']) for k,v in reads.items()})
    check(set(h)==set(ARMS),'arms')
    # Common frozen-J purchases isolate decoder effects. The oracle also buys independently.
    return dict(**h,**aux,masks=e.choose(h),directions=np.stack([reads[k] for k in ('signed','full')]))


def paid(h,masks,reports):
    return e.finish({k:h[k] for k in ARMS},masks,reports)


def lease(cue,select,finish):
    """OP166 edit mode. Feed each new dictionary only after the preceding read."""
    mode,keys,witness,first,table,_ = loans.job(cue,lambda _:None)
    tables = np.repeat(table,5,axis=0)
    phase = 0
    observed = []
    def step(x):
        nonlocal phase
        epoch,hop = divmod(phase,3)
        phase += 1
        check(epoch<5 and x.shape==(8,16) and x.dtype=='<i4','callback')
        if not hop:
            check(np.array_equal(x,first),'address')
            return keys[1:9]
        if hop==1:
            if epoch==0:
                rows = select(x)
                check(rows.shape==(4,8,16) and rows.dtype=='<i4' and
                      (norm(rows.astype(float))<2**20).all(),'neighbor payload')
                tables[1:,1:9,:16] = rows
            else:
                observed.append(x.copy())
                if epoch==4:
                    finish(np.stack(observed))
            check(np.array_equal(x,tables[epoch,1:9,:16]),'guest payload')
        else:
            check(not x.any(),'terminal')
        return keys[np.zeros(8,int)]
    return 2,keys,witness,first,tables,step
