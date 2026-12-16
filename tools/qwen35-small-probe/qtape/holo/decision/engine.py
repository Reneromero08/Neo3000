"""Finite observation algebra. No model, key, score file or target access."""
import numpy as np

SCENES = 64
ID = 'neo-infinity-decide-176'
BUDGET = np.array([2, 1, 2, 1, 1, 2, 1, 2])
# World number = H + 2V. The instruments read H and H xor V.
CODE = np.array([[0,0],[1,1],[0,1],[1,0]])
BITS = np.array([[0,0],[1,0],[0,1],[1,1]], bool)
FLIP = np.stack([np.arange(16).reshape(4,4)[::1-2*v,::1-2*h].ravel()
                 for v in range(2) for h in range(2)])
# Character of each action in each sensor coordinate.
CHI = 1 - 2*((CODE @ BITS[1:].T) % 2)


def check(ok, why):
    if not ok:
        raise ValueError(why)


def questions():
    # Four symmetry sectors and four unrestricted banks. Every lane asks
    # 48 sign questions and 16 agreements between two further projections.
    q = np.random.default_rng(176).integers(-16, 17, (8,80,16))
    for i, (a,b) in enumerate(((1,1),(-1,1),(1,-1),(-1,-1))):
        t = q[i][:,FLIP]
        q[i] = t[:,0]+a*t[:,1]+b*t[:,2]+a*b*t[:,3]
    check((np.ptp(q,axis=-1)>0).all(), 'constant plane')
    return q


Q = questions()


def margins(x):
    check(x.shape[-2:] == (8,16) and np.isfinite(x).all(), 'decoder')
    # Q19 arithmetic stays exact in int64. Products are agreements, including ties.
    dot = np.einsum('...lwi,lqi->...lwq', x[...,FLIP], Q)
    check(np.isfinite(dot).all(), 'projection')
    a,b = dot[...,48:64],dot[...,64:]
    pair = np.where((a>=0)==(b>=0), 1., -1.) * np.minimum(abs(a),abs(b))
    # Preserve boolean tie convention even at negative zero.
    pair = np.where((pair==0)&((a>=0)!=(b>=0)), -1.e-30, pair)
    return np.concatenate((dot[...,:48],pair),axis=-1)


def raw(x):
    check(x.dtype.kind=='i' and np.max(np.abs(x.astype(float)))<=2**19,'Q19')
    return (margins(x.astype(np.int64))>=0).astype(float)


def bins(x):
    # Reliability table distinguishes plane and agreement questions.
    m = margins(x)
    return m>=0, np.searchsorted([2.,5.,10.,20.],abs(m)) + 5*(np.arange(64)>=48)


def calibrate(z, truth, ok=None):
    sign,k = bins(z)
    hit = (sign==truth)
    if ok is not None:
        k,hit = k[ok],hit[ok]
    n = np.bincount(k.ravel(),minlength=10)
    wins = np.bincount(k[hit],minlength=10)
    return dict(total=n.tolist(), correct=wins.tolist(),
                reliability=np.maximum(.5,(wins+1)/(n+2)).tolist())


def neural(z, cal):
    sign,k = bins(z)
    p = np.asarray(cal['reliability'])[k]
    check(np.isfinite(p).all() and ((p>=.5)&(p<=1)).all(), 'confidence')
    return np.where(sign,p,1-p)


def plan(p):
    """Exact pre-observation Brier reduction for every feasible purchase.

    Walsh terms are orthogonal under uniform worlds. The interaction
    survives conditional expectation only if BOTH sensors are delivered.
    """
    check(p.shape[-3:]==(8,4,64) and np.isfinite(p).all()
          and ((0<=p)&(p<=1)).all(), 'hypotheses')
    coef = np.einsum('...lwq,wc->...lcq',p,CHI)/4
    a,b,c = np.moveaxis(np.mean(coef**2,axis=-1),-1,0)
    gains = np.stack([a*0,.75*a,.75*b,.75*(a+b)+.75**2*c],-1)
    # Earlier indices cost less or tie. Resolve numerical cancellation at 1e-14.
    return np.argmax(np.where(BITS.sum(1)<=BUDGET[:,None], gains.round(14),-1),axis=-1)


def read(p, chosen, receipt):
    check(chosen.shape==p.shape[:-2] and receipt.shape==chosen.shape+(2,)
          and chosen.dtype.kind in 'iu' and np.isin(chosen,range(4)).all()
          and (BITS[chosen].sum(-1)<=BUDGET).all(), 'budget')
    check(np.isin(receipt,[-1,0,1]).all() and
          not ((receipt!=-1)&~BITS[chosen]).any(), 'unpaid observation')
    live = ((receipt[...,None,:]==-1)|(receipt[...,None,:]==CODE)).all(-1)
    check(live.any(-1).all() and np.isfinite(p).all() and
          ((0<=p)&(p<=1)).all(), 'posterior')
    return (np.einsum('...lw,...lwq->...lq',live,p)/live.sum(-1,keepdims=True), live)


def release(p):
    """Only exact arithmetic and unanimous surviving worlds can certify."""
    check(np.isfinite(p).all() and ((0<=p)&(p<=1)).all(), 'answer')
    return np.where((p==0)|(p==1),p,-1).astype('i1')


def hypotheses(x, z, linear, cal):
    q14 = np.sign(x)*((np.abs(x)+16)//32)
    return dict(j=neural(z,cal['j']), raw=raw(x),
                q14=raw(q14), shuffled=neural(np.roll(z,1,axis=-2),cal['j']),
                linear=neural(linear,cal['linear']))


def choose(h):
    return np.stack([plan(h['j']),plan(h['raw'])],-1).astype('i1')


def finish(h, masks, reports):
    # Everyone gets the J buyer's report. The independent optimum is
    # evaluated in a separate call with its own paid packet.
    check(np.array_equal(masks,choose(h)), 'purchase changed')
    out = {}
    for name,v in h.items():
        out[name],live = read(v,masks[...,0],reports[...,0,:])
    out['best'],best_live = read(h['raw'],masks[...,1],reports[...,1,:])
    out.update(survivors=live, best_survivors=best_live,
               certified=release(out['raw']), best_certified=release(out['best']))
    return out
