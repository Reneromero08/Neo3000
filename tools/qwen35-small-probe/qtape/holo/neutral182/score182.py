"""Paired confirmatory outcomes. Descriptive comparisons do not select a claim."""
import numpy as np
from math import comb
from geometry182 import TAGS,ROUTES,WIDTHS,metrics
from station_launch import check
from qualify import operation

ALPHA=.05/29


def test(d,threshold):
    n=len(d)
    check(d.shape==(n,) and np.isfinite(d).all(),'test')
    win=int((d>1e-12).sum())
    loss=int((d< -1e-12).sum())
    m=win+loss
    p=sum(comb(m,i) for i in range(win,m+1))/2**m
    return dict(win=win,loss=loss,gain=float(np.mean(d)),p=p,
                passed=bool(p<ALPHA and np.mean(d)>=threshold))


def questions(z,q):
    v=z.reshape(2,256,2,8)
    a,b=np.moveaxis(np.einsum('tnhi,nki->tnhk',v,q),-1,0)
    return np.stack([a,a*b],axis=-1)


def transfer(x,a,q,r):
    y=questions(x,q)
    check(abs(y).min()>1.e-12 and np.array_equal(y[0],y[1,:,::-1]),'queries')
    ref={}
    table={}
    for arm in 'NT':
        for sender in TAGS:
            for width in WIDTHS:
                name=arm+sender+str(width)
                table[name]={}
                for j,route in enumerate(ROUTES):
                    z=a[name][:,j].reshape(-1,16)
                    m=questions(z,q)
                    right=(np.sign(y)==np.sign(m))&(abs(m)>1.e-12)
                    v=right.mean(0)
                    ref[name,j]=v
                    def summarize(start):
                        i=slice(start,start+128)
                        t=z.reshape(2,256,16)[:,i].reshape(-1,16)
                        u=x.reshape(2,256,16)[:,i].reshape(-1,16)
                        return dict(accuracy=float(v[i].mean()),half=v[i].mean((0,2)).tolist(),
                                    op=v[i].mean((0,1)).tolist(),errors=metrics(t,u))
                    table[name][route]=dict(sphere=summarize(0),stroke=summarize(128),
                                             accuracy=float(v.mean()))
    cases={}
    index=np.random.default_rng(182411).integers(256,size=(20000,256))
    for k in TAGS:
        key=k+str(r['selected'])
        j=r['route'][k]
        a0=ref['N'+key,j]
        tail=ref['T'+key,j]
        mean=lambda t:t.mean((1,2))
        acc=mean(a0)
        tests=dict(tail=test((a0-tail)[:,1].mean(1),.05),
                   overall=test(acc-mean(tail),.02),chance=test(acc-.5,.10),
                   wrong=test(acc-mean(ref['N'+key,4]),.10),
                   width=test(acc-mean(ref['N'+k+'32',1]),.01))
        gap=(a0[:,0]-a0[:,1]).mean(1)
        bounds=np.quantile(gap[index].mean(1),[.005,.995]).tolist()
        row=table['N'+key][ROUTES[j]]
        floor=min(min(row[n]['half']) for n in ('sphere','stroke'))
        cases[k]=dict(tests=tests,gap=float(gap.mean()),ci99=bounds,
                      tolerance=max(map(abs,bounds))<.05,minimum_half=floor,
                      intervention=floor>=.6 and all(tests[t]['passed'] for t in tests if t!='width'),
                      width=tests['width']['passed'])
    return dict(cases=cases,table=table)


def chain(x,a,private,qualified):
    u={k:v.reshape(-1,16) for k,v in zip('DB',private.transpose(1,0,2,3))}
    z=a['z'].reshape(-1,16)
    prior=np.zeros_like(x)
    result={}
    for k,s in ('DB','BD'):
        def calculate(v):
            return operation(s,operation(k,v,u[k]),u[s])
        goal=calculate(x)
        def unpack(p,j):
            return a[p+'answer'][:,j].reshape(-1,16)
        def delta(v):
            return v[::2]-v[1::2]
        def loss(v):
            return ((goal-v)**2).reshape(128,-1).mean(1)
        pred=unpack(k,0)
        live=loss(pred)
        # The training frames have a nonzero empirical mean.
        import calibration
        train=calibration.frames()[:768].mean(0)/524288.
        controls=dict(first_cut=unpack(k,1),second_cut=unpack(k,2),
                      mutation=a[k+'mutation'].reshape(-1,16),
                      reverse=unpack(s,0),private=calculate(prior),
                      omitted=a[k+'bridge'][:,:,:16].reshape(-1,16),
                      arithmetic=calculate(z),train_mean=calculate(np.broadcast_to(train,x.shape)))
        losses={t:loss(v) for t,v in controls.items()}
        tests={t:test((e-live)/e.mean(),.10) for t,e in losses.items() if t!='train_mean'}
        rows={}
        for tag,values in dict(live=pred,**controls).items():
            correct=(np.sign(delta(values))==np.sign(delta(goal)))&(abs(delta(values))>1e-12)
            rows[tag]=dict(mse=float(loss(values).mean()),rank=correct.reshape(2,-1).mean(1).tolist(),
                           absolute_sign=float((values*goal>0).mean()))
        gate=all(v['passed'] for t,v in tests.items() if t!='arithmetic')
        result[k+s]=dict(table=rows,tests=tests,dependent=qualified and gate and min(rows['live']['rank'])>=.6,
                         beats_math=tests['arithmetic']['passed'])
    return result
