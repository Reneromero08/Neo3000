"""Deterministic synthetic-only regression. No model or opened panel imports."""
import numpy as np
import receiver181 as f


def unit(v):
    return v/np.linalg.norm(v,axis=-1,keepdims=True)


def sample(rng,n):
    z=unit(rng.standard_normal((n,16)))
    a,b=unit(rng.standard_normal((2,n,16)))
    b=unit(b-a*(a*b).sum(1)[:,None])
    q=np.stack((a,b),axis=1)
    task=rng.integers(2,size=n)
    code=unit((1-2*task[:,None])*np.array([.5,-.5,.5,.5])+rng.normal(0,.12,(n,4)))
    t=4*(z*a).sum(1)
    return f.features(z,q),code,np.where(task==0,t,t*4*(z*b).sum(1)),task


def gradients(p,x,c,target):
    out,(u,h,y,b)=f.forward(p,x,c)
    e=(out-target)/len(x)
    branch=e[:,None]*np.stack((u,1-u),axis=1)
    dh=(1+2*h)*branch[:,:,None]*p[3]
    return [c.T@(e*(b[:,0]-b[:,1])*u*(1-u)),np.einsum('ni,neh->eih',x,dh),
            dh.sum(0),np.einsum('neh,ne->eh',y,branch),branch.sum(0)]


def fit():
    rng=np.random.default_rng(181413)
    p=[rng.normal(0,.16,size=s) for s in f.SHAPES]
    # Mild orientation bias resolves permutation symmetry between identical experts.
    p[0]=np.array([.5,-.5,.5,.5])
    m,v=[[np.zeros_like(t) for t in p] for _ in range(2)]
    for step in range(1,3001):
        x,c,target,_=sample(rng,256)
        for i,g in enumerate(gradients(p,x,c,target)):
            m[i]=.9*m[i]+.1*g
            v[i]=.999*v[i]+.001*g*g
            p[i]-=(.012 if step<=2450 else .003)*(m[i]/(1-.9**step))/(np.sqrt(v[i]/(1-.999**step))+1e-8)
    return b''.join(t.astype('<f8').tobytes() for t in p)


if __name__=='__main__':
    import hashlib
    blob=fit()
    x,c,y,t=sample(np.random.default_rng(17281),8192)
    out,(mix,*_)=f.forward(f.unpack(blob),x,c)
    print(len(blob),hashlib.sha256(blob).hexdigest())
    for i in (0,1):
        k=t==i
        print(i,(y[k]*out[k]>0).mean(),mix[k].mean(),np.std(out[k]-y[k]))
