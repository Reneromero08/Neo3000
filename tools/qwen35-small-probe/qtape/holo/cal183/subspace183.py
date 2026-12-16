"""Independent chart validation from normalized anchor scores via stacked SVD."""
import numpy as np
from fit183 import TAGS,base,g,encode,sha,check,save,file,fit


def linear(x,y):
    m=x.mean(0)
    t=y.mean(0)
    b=x-m
    reg=np.sqrt(.001)*np.linalg.norm(b)
    # Explicit regularization rows, no normal equations.
    inputs=np.vstack([b,np.eye(b.shape[1])*reg])
    labels=np.pad(y-t,((0,b.shape[1]),(0,0)))
    w=np.linalg.lstsq(inputs,labels,rcond=None)[0]
    return np.vstack((w,t-m@w))


def affine(x,w):
    return np.column_stack([x,np.ones(len(x))])@w


def factors(x):
    u,s,_=np.linalg.svd(x-x.mean(0),full_matrices=False)
    return u*(s/np.sqrt(s*s+.001*(s@s)))


def assess(v,p,bank,y,width,weight,arm):
    train={}
    test={}
    for k in TAGS:
        basis=p[k+'P'][:,:width]
        train[k]=(bank[k][:768].astype(float)-p[k+'mu'])@basis
        test[k]=(v[k].reshape(-1,len(basis)).astype(float)-p[k+'mu'])@basis
    blocks=[factors(train[k])/np.sqrt(3.) for k in TAGS]
    if weight:
        blocks.append(factors(y))
    u,s,_=np.linalg.svd(np.column_stack(blocks),full_matrices=False)
    chart=u[:,:32]*np.sqrt(24.)
    maps={k:linear(train[k],chart) for k in TAGS}
    codes=np.vstack([affine(train[k],maps[k]) for k in TAGS])
    head=linear(codes,np.tile(y,(3,1)))
    gaps={}
    old=[]
    new=[]
    for k in TAGS:
        t=affine(test[k],maps[k])
        error=abs(affine(t,head)-affine((v[k].reshape(-1,len(p[k+'mu'])).astype(float)-p[k+'mu'])@p[k+'P'],p[k+arm]))
        check(error.max()<1.e-9,'different function')
        gaps[k]=float(error.max())
        if arm=='joint':
            actual=affine(test[k],p[k+'map'])
            old.append(actual)
            new.append(t)
    if old:
        a,b=np.vstack(old),np.vstack(new)
        e=float(abs(a@a.T-b@b.T).max())
        check(e<1.e-9,'different cross-model metric')
        gaps['all_gram']=e
    return dict(boundary_gap=float(s[31]**2-s[32]**2),maximum=gaps)


def audit(views):
    bank=g.data('cal')
    p=fit()[0]
    y=base.frames()[:768].astype(float)/524288.
    return {name:assess(views,p,bank,y,n,t,name) for n,t,name in
            [(32,1,'joint32'),(256,1,'joint'),(256,0,'unsupervised')]}


if __name__=='__main__':
    from wire183 import data
    result=sha(file('result.json').read_bytes())
    stats=audit(data('blind'))
    payload=encode(dict(result=result,stats=stats))
    if not file('subspace.json').exists():
        save('subspace.json',payload)
    check(payload==file('subspace.json').read_bytes(),'subspace')
    print(stats)
