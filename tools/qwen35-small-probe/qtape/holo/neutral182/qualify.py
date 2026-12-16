"""Native slot calibration, layer selection and held-out self qualification."""
import numpy as np
import station_launch as l
from calibration import quantize


def pairs():
    g=np.random.default_rng(182014)
    x=quantize(g.normal(size=(2048,16)))/524288.
    # Expose both recipients to the varying radii expected downstream.
    x[:1536]*=g.uniform(.55,1.35,(1536,1))
    u=quantize(g.normal(size=(1024,16)))/524288.
    return dict(x=x,u=u.repeat(2,axis=0))


def operation(tag,x,u):
    # Distinct affine operations, noncommuting also in their linear parts.
    f=np.roll(x,3,axis=-1) if tag=='D' else x[...,::-1]
    return (f+u)/np.sqrt(2.)


def quality(y,t):
    sign=int((y*t>0).sum())
    d=y[::2]-y[1::2]
    e=t[::2]-t[1::2]
    return dict(sign=sign,rank=int((d*e>0).sum()),mse=float(np.mean((y-t)**2)),
                cos=float(np.mean((y*t).sum(1)/(np.linalg.norm(y,axis=1)*np.linalg.norm(t,axis=1)))))


def fit(t,y,reg):
    a=t[:,0].astype(float)
    b=t[:,1].astype(float)
    z=np.column_stack([a-b,b])
    mean=z.mean(0)
    z-=mean
    scale=np.repeat([np.sqrt(np.mean(q*q)) for q in np.hsplit(z,2)],b.shape[1])
    z/=scale
    gram=z.T@z
    gram.flat[::len(gram)+1]+=len(t)*reg
    w=np.linalg.solve(gram,z.T@(y-y.mean(0)))/scale[:,None]
    return np.vstack([w,y.mean(0)-mean@w])


def predict(t,w,cut=False):
    a,b=np.moveaxis(t.astype(float),1,0)
    return np.column_stack([b-b if cut else a-b,b])@w[:-1]+w[-1]


def qualify(arrays):
    data=pairs()
    params={}
    report={}
    for k in 'DB':
        y=operation(k,**data)
        options=[]
        for layer in (1,2):
            h=arrays[k][:,layer-1]
            for reg in (.001,.03,.3):
                w=fit(h[:1536],y[:1536],reg)
                val=quality(predict(h[1536:1792],w),y[1536:1792])
                options.append((val['mse'],layer,reg,w))
        _,layer,reg,w=min(options,key=lambda t:t[0])
        h=arrays[k][1792:,layer-1]
        t=y[1792:]
        live=quality(predict(h,w),t)
        cut=quality(predict(h,w,True),t)
        l.check(cut['rank']==0,'cut')
        params[k+'w']=w
        params[k+'layer']=np.array(layer)
        report[k]=dict(grid=[p[:3] for p in options],depth=layer,penalty=reg,live=live,cut=cut,
                       passed=live['rank']>=.65*2048 and live['mse']<=.9*cut['mse'])
    return params,report


if __name__=='__main__':
    l.run('pairs',l.packet(**pairs()),[l.HERE/'station.py',l.HERE/'native.py'])
