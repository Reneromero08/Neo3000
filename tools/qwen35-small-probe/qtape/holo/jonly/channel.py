"""Blind readout. Only binary64 J, frozen receiver output, and deployed arrays."""
import numpy as np
import loans
import engine as e
from engine import check

ID = 'neo-infinity-jonly-178'
N = 128
ARMS = ('feral','ridge','kernel','expanded')
ALL = ARMS+('frozen','permuted')
BYTES = (248*48+2+10)*8


def length(x):
    return np.sqrt((x*x).sum(-1,keepdims=True))


def unit(x):
    n = length(x)
    check(np.isfinite(n).all() and (n>1.e-12).all(),'direction')
    return x/n


def features(u,scale):
    """744 deterministic coordinates. No stored random projection matrix."""
    i,j = np.triu_indices(32)
    i,j = i[:-1],j[:-1]  # Last square follows from unit length and the intercept.
    a = np.arange(184)
    p,q,r = a%32,(a%32+1+a//32)%32,(a%32+10+a//32)%32
    return np.column_stack((np.ones(len(u)),u,scale*u[:,i]*u[:,j],
                            scale**2*u[:,p]*u[:,q]*u[:,r]))


def gram(kind,u,k,param):
    cos = u@k.T
    if kind=='ridge':
        return cos+param
    check(kind=='kernel','kernel')
    return np.exp(-param*np.maximum(0.,2.-2.*cos))


def direction(kind,u,table,param):
    if kind=='expanded':
        return features(u,param)@table.reshape(744,16)
    keys,values = table[:,:32],table[:,32:]
    if kind in ('feral','permuted'):
        check(param==3,'neighbor count')
        ids = np.argsort(-(u@keys.T),axis=1,kind='stable')[:,:int(param)]
        return values[ids].mean(1)
    return gram(kind,u,keys,param)@values


def blend(z,v,weight):
    return length(z)*unit((1-weight)*unit(z)+weight*unit(v))


def read(j,z,models):
    check(j.dtype=='<f8' and j.shape==(8,32) and z.shape==(8,16),'J only')
    check(set(models)==set(ALL) and models['frozen'].shape==(10,) and
          all(v.dtype=='<f8' and not v.flags.writeable and
              ((v[-10:]>=.5)&(v[-10:]<=1)).all() for v in models.values()),'calibration')
    out = {'frozen':z}
    u = unit(j)
    for name in ARMS+('permuted',):
        blob = models[name]
        check(blob.shape==(BYTES//8,) and blob.dtype=='<f8' and
              np.isfinite(blob).all() and not blob.flags.writeable,'reader size')
        param,w = blob[-12:-10]
        check(0<w<=1 and param>0,"configuration")
        v = direction(name,u,blob[:-12].reshape(248,48),param)
        out[name] = blend(z,v,w)
    dirs = np.stack([out[k] for k in ALL])
    probs = np.stack([e.neural(out[k],dict(reliability=models[k][-10:]))[:,0]
                      for k in ALL])
    check(np.isfinite(probs).all() and (probs>=0).all() and (probs<=1).all(),'probability')
    return dirs,probs


def split(j):
    check(j.dtype=='<f8' and j.shape==(8,32) and np.isfinite(j).all(),'wire type')
    words = np.ascontiguousarray(j).view('<u2').reshape(8,8,16).transpose(1,0,2)
    halves = words.reshape(2,4,8,16)
    parity = np.bitwise_xor.reduce(halves,axis=1,keepdims=True)
    return np.concatenate((halves,parity),axis=1).astype('<i4')


def join(parts):
    a = np.asarray(parts)
    check(a.shape==(2,5,8,16) and a.dtype=='<i4' and
          ((a>=0)&(a<=65535)).all() and not np.bitwise_xor.reduce(a,axis=1).any(),'wire')
    words = a[:,:4].reshape(8,8,16).transpose(1,0,2)
    j = np.ascontiguousarray(words,dtype='<u2').view('<f8').reshape(8,32)
    check(np.isfinite(j).all(),'finite')
    return j


def lease(parts,accept):
    _,keys,witness,first,t,_ = loans.job(parts[0],lambda _:None)
    tables = np.repeat(t,5,axis=0)
    tables[:,1:9,:16] = parts
    phase = 0
    obs = []
    def callback(x):
        nonlocal phase
        epoch,hop = divmod(phase,3)
        phase += 1
        check(epoch<5 and x.shape==(8,16) and x.dtype=='<i4','wire state')
        if hop==0:
            check(np.array_equal(x,first),'address')
            return keys[1:9]
        if hop==1:
            check(np.array_equal(x,parts[epoch]),'tape reply')
            obs.append(x.copy())
            if epoch==4:
                accept(np.stack(obs))
        else:
            check(not x.any(),'terminal')
        return keys[np.zeros(8,int)]
    return 2,keys,witness,first,tables,callback
