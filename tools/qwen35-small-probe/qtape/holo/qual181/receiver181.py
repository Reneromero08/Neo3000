"""An explicitly cued continuous receiver. No operation IDs, source tags or labels."""
import numpy as np

SHAPES=((4,),(2,32,8),(2,8),(2,8),(2,))
ARMS=('live','replace0','replace1','restore','neutral','constant','noB','noA','shuffle','swapcue')


def unpack(blob):
    w=np.frombuffer(blob,dtype='<f8')
    parts=np.cumsum([int(np.prod(s)) for s in SHAPES])
    if len(w)!=parts[-1] or not np.isfinite(w).all():
        raise ValueError('parameters')
    return [x.reshape(s) for x,s in zip(np.split(w,parts[:-1]),SHAPES,strict=True)]


def features(z,q):
    # One 32-component input. No supplied dot products, answer signs or task labels.
    return (4*z[:,None,:]*q).reshape(len(z),32)


def forward(p,x,c):
    g,w,b,v,d=p
    mix=1/(1+np.exp(-(c@g)))
    h=np.einsum('ni,eih->neh',x,w)+b
    y=h+h*h
    branches=np.einsum('neh,eh->ne',y,v)+d
    return mix*branches[:,0]+(1-mix)*branches[:,1],(mix,h,y,branches)


def arms(z,q,c,p):
    # Adjacent items are alternate worlds with identical queries and instructions.
    # The scalar per item is computed before the paired intervention.
    x=features(z,q)
    live,(u,_,_,b)=forward(p,x,c)
    r,t=b.T
    alt=np.arange(len(z))^1
    swap0=u*r[alt]+(1-u)*t
    swap1=u*r+(1-u)*t[alt]
    rescue=b[alt][alt]
    restore=u*rescue[:,0]+(1-u)*rescue[:,1]
    neutral=(r+t)/2
    constant=forward(p,np.zeros_like(x),c)[0]
    noB=forward(p,x*np.repeat([1.,0.],16),c)[0]
    noA=forward(p,x*np.repeat([0.,1.],16),c)[0]
    out=np.stack([live,swap0,swap1,restore,neutral,constant,noB,noA,
                  forward(p,x,np.roll(c,2,axis=0))[0],forward(p,x,-c)[0]])
    return out,b,u


def read(z,query,p):
    # 4 pairs by 2 queries, each query has 16 numbers per axis.
    a=query[:4].reshape(4,2,16)
    c=query[4:,:8].reshape(4,2,4)
    if not np.isfinite(query).all() or np.max(abs(a@a.swapaxes(-1,-2)-np.eye(2)))>1e-11:
        raise ValueError('query')
    q=np.repeat(a,2,axis=0)
    results=[arms(z,q,np.repeat(c[:,i],2,axis=0),p) for i in range(2)]
    margins,states,mix=[np.stack(rows,axis=-1) for rows in zip(*results,strict=True)]
    if not np.array_equal(margins[0],margins[3]) or not np.array_equal(states[:,:,0],states[:,:,1]):
        raise ValueError('branch replay')
    return dict(margins=margins,states=states[:,:,0],mix=mix)
