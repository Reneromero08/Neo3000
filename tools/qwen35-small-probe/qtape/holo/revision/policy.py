"""Two matched likelihood observations. The scorer is separate from the policy."""
import hashlib
import itertools
import struct

import numpy as np

F = np.dtype('<f4')
AXES = np.random.default_rng(190).choice([-1.,1.],(3,1024))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def signal(value, noise, early):
    base, prior, late = AXES
    if early:
        return ((base + prior*value + noise)/64).astype(F)
    return ((late*value + noise)/64).astype(F)


def panel(seed, groups):
    rng=np.random.default_rng(seed)
    for _ in range(groups):
        weak,strong,t=rng.uniform([.16,1.65,.72],[.24,1.95,.88])
        early,late=rng.normal(0,.025,(2,1024))
        for sign,size,direction in itertools.product((-1,1),range(2),(-1,1)):
            p=sign*(weak,strong)[size]
            obs=t*direction
            ports=[signal(0,late,False)]*2
            ports[int(p>0)]=signal(obs,late,False)
            yield (signal(p,early,True),ports,rng.bytes(32)),(float(p),float(obs))


def projection(x, early):
    base,prior,late=AXES
    axis=prior if early else late
    return float(np.mean((64*x.astype(float)-(base if early else 0))*axis))


def arithmetic(case):
    x,ports,_=case
    p=projection(x,True)
    a=int(p>0)
    t=projection(ports[a],False)
    return a,int(p+t>0),int((p if abs(p)>1 else t)>0)


def ridge(rows, labels):
    x=np.asarray(rows,dtype=float)
    m=x.mean(0)
    x-=m
    y=np.asarray(labels,dtype=float)
    gram=x@x.T
    w=x.T@np.linalg.solve(gram+np.eye(len(x))*np.trace(gram)*1e-5/len(x), y-y.mean())
    head=np.r_[w,y.mean()-m@w].astype(F)
    if not np.isfinite(head).all():
        raise ValueError('calibration')
    return head


def score(w,x):
    value=np.cumsum(np.r_[w[-1],x*w[:-1]],dtype=F)[-1]
    if not np.isfinite(value) or value==0:
        raise ValueError('invalid margin')
    return float(value)


def predict(step,case,heads,fault=0):
    x,ports,outputs=case
    h,t0=step(0,x)
    s0=score(heads[0],h)
    a=int(s0>0)^(fault==2)
    feedback=h/np.float32(256) if fault!=1 else np.zeros_like(h)
    h1,t1=step(1,feedback+ports[a])
    s1=score(heads[1],h1)
    b=int(s1>0)
    return dict(scores=[s0,s1],choices=[a,b],consumed=outputs[16*b:16*b+16].hex(),
                trace=t0+t1,final=h1.tobytes().hex(),late=sha(ports[a]))


def fit(step):
    rng=np.random.default_rng(19001)
    first,priors,second,labels=[],[],[],[]
    for i in range(256):
        # 64 prior alone, 64 reply alone, 128 joint. Never use test labels.
        p=0. if 64<=i<128 else rng.uniform(-2,2)
        t=0. if i<64 else rng.uniform(-1,1)
        n,m=rng.normal(0,.025,(2,1024))
        h,_=step(0,signal(p,n,True))
        z,_=step(1,h/np.float32(256)+signal(t,m,False))
        first.append(h)
        priors.append(p)
        second.append(z)
        labels.append(p+t)
    probe=ridge(first[:64],priors[:64])
    return {name:np.stack([probe,ridge(second[:n],labels[:n])])
            for name,n in [('isolated',128),('supervised',256)]}


def assess(panel_rows, results):
    counts=dict(probe=0,correct=0,switch=0,hold=0,agreement=0,late_only=0,prior_only=0,
                arithmetic=0,three_bits=0)
    for (case,(p,t)),r in zip(panel_rows,results,strict=True):
        a,b=r['choices']
        j=int(p>0)
        y=int(p+t>0)
        arm='agreement' if p*t>0 else ('switch' if j!=y else 'hold')
        counts['probe']+=int(a==j)
        counts['correct']+=int(b==y)
        counts[arm]+=int(b==y)
        counts['late_only']+=int((t>0)==y)
        counts['prior_only']+=int(j==y)
        u,v,w=arithmetic(case)
        counts['arithmetic']+=int(u==j and v==y)
        counts['three_bits']+=int(u==j and w==y)
    return counts


def passes(c,n):
    return (c['probe']==c['arithmetic']==c['three_bits']==n
            and c['correct']*16>=15*n and min(c['switch'],c['hold'])*32>=7*n
            and c['correct']>max(c['prior_only'],c['late_only']))


def packet(case,heads,seed,fault,base):
    x,ports,outputs=case
    pad=hashlib.shake_256(struct.pack('<I',seed)).digest(3584*4)
    raw=base.owner(seed)
    dirty=bytes(a^b for a,b in zip(raw,pad))+raw[len(pad):]
    body=(struct.pack('<II',190,fault)+x.tobytes()+np.stack(ports).tobytes()
          +heads.tobytes()+outputs+pad+bytes.fromhex(base.WEIGHTS))
    if len(body)!=34896:
        raise ValueError('wire')
    return (struct.pack('<8s4I32s2I',b'HOLO140',1,190,0,len(body),bytes.fromhex(sha(body)),seed,0)
            +body,sha(raw),sha(dirty))
