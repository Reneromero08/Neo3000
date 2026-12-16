"""Frozen MPNet two-slot edge substitution. No draw, task labels or fitting."""
import math
import numpy as np
from engine import check

ID = 'neo-infinity-causal-180'
N = 32
ARMS = ('live', 'replace_K', 'replace_V', 'replace_both', 'static', 'cut', 'scramble', 'restore')
SIGNS = np.array([[1.,1.],[1.,-1.],[-1.,1.],[-1.,-1.]])


def replay(core, w, probe, cache):
    """Recompute the recipient slot with interventions at the incoming edges only."""
    n = len(probe)
    mate = np.arange(n) ^ 4  # four signed queries per world
    x = np.repeat(probe[None], 7, axis=0)
    def average(v):
        return np.repeat(v.reshape(-1,4,12,64).mean(1),4,axis=0)
    bias = w['encoder.relative_attention_bias.weight'].astype(float)
    for layer, (km, vm, gate) in enumerate(cache, 4):
        root = f'encoder.layer.{layer}.'
        att = root+'attention.attn.'
        def dense(x, name):
            return core.dense(x,w,att+name).reshape(7,n,12,64)
        q,k,v = [dense(x,name) for name in 'qkv']
        keys = np.stack([km[mate],km,km[mate],average(km),km,km[np.arange(n)^3],km])
        values = np.stack([vm,vm[mate],vm[mate],average(vm),vm,vm[np.arange(n)^3],vm])
        odds = (q*(keys-k)).sum(-1)/8. + (bias[1]-bias[0])
        p = np.exp(-np.logaddexp(0.,-odds))
        # Non-adaptive donor path. The receiver still sees its own query.
        p[3] = np.repeat(gate.reshape(-1,4,12).mean(1),4,axis=0)
        p[4] = 0.
        mix = p[...,None]*values+(1.-p[...,None])*v
        y = core.norm(x+core.dense(mix.reshape(7,n,768),w,att+'o'),w,
                      root+'attention.LayerNorm')
        z = core.dense(y,w,root+'intermediate.dense')
        cdf = np.fromiter(map(math.erfc,(-z/math.sqrt(2.)).flat),float,count=z.size)
        x = core.norm(y+core.dense(z*.5*cdf.reshape(z.shape),w,root+'output.dense'),
                      w,root+'output.LayerNorm')
    return x


def evaluate(core, ref, w, cam, mapping, coef, j, axes, witness):
    check(j.shape==(8,32) and axes.shape==(4,2,16),'batch')
    check(abs(axes@axes.transpose(0,2,1)-np.eye(2)).max()<1e-12,'frame')
    q = (SIGNS@axes/math.sqrt(2)).reshape(-1,16)
    prefix = core.prefix(w,cam.sensor(1.5*q),1).reshape(4,4,768)
    probe = np.repeat(prefix,2,axis=0).reshape(32,768)
    h = np.repeat(core.lift(j,mapping),4,axis=0)
    pair = np.stack([h,probe],axis=1)
    state, cache = pair, []
    bias = w['encoder.relative_attention_bias.weight'].astype(float)
    for layer in range(4,12):
        att = f'encoder.layer.{layer}.attention.attn.'
        q,k,v = [core.dense(state,w,att+name).reshape(32,2,12,64) for name in 'qkv']
        odds = (q[:,1]*(k[:,0]-k[:,1])).sum(-1)/8. + (bias[1]-bias[0])
        cache.append((k[:,0],v[:,0],np.exp(-np.logaddexp(0.,-odds))))
        state = core.block(w,state,layer)
    patched = replay(core,w,probe,cache)
    y = state[:,1]
    mate = np.arange(32)^4
    err = np.array([abs(patched[-1]-y).max(),abs(patched[2]-y[mate]).max(),
                    abs(patched[4]-patched[4,mate]).max(),0.])
    if witness:
        err[3] = abs(ref.higher(w,pair[:2],4)-state[:2]).max()
    check(err.max()<1.e-8,'state reconstruction')
    all_states = np.concatenate([y[None],patched])
    check(np.isfinite(all_states).all(),'nonfinite')
    raw = np.einsum('ani,i->an',all_states,coef).reshape(len(ARMS),4,2,4)
    return dict(raw=raw, errors=err,
                movement=np.linalg.norm(all_states-y[None],axis=-1).reshape(len(ARMS),4,2,4))
