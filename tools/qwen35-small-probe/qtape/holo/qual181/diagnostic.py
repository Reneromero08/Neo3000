"""Local-only audit for the opened panel. Neither diagnostic probe enters transfer."""
import numpy as np
from launch181 import HERE,git,ROOT,sha,packet,old,check
from audit181 import arrays,meta


def measure(s,y):
    eligible=y[:,0]*y[:,1]<0
    right=s*y>0
    rank=np.diff(s,axis=1)*np.diff(y,axis=1)>0
    return dict(signs=right.sum((0,1)).tolist(),ranks=rank.sum((0,1)).tolist(),
                both=(right.all(1)&eligible).sum(0).tolist(),eligible=eligible.sum(0).tolist(),
                passes=bool(np.all(right.mean((0,1))>=.65) and np.all(rank.mean((0,1))>=.65)
                 and np.all((right.all(1)&eligible).sum(0)>=.55*eligible.sum(0))))


def ridge(features,y):
    preds=[]
    for k in range(2):
        X=features[:,:,k].reshape(256,-1)
        X=X-X[:128].mean(0)
        target=y[:64,:,k].reshape(-1)
        K=X[:128]@X[:128].T
        if K.trace()==0:
            preds.append(np.zeros(128)+target.mean())
            continue
        alpha=np.linalg.solve(K+.01*K.trace()/128*np.eye(128),target-target.mean())
        preds.append(X[128:]@(X[:128].T@alpha)+target.mean())
    return measure(np.stack(preds,axis=1).reshape(64,2,2),y[64:])


def anomaly(v):
    d=v[:,0]-v[:,1]
    power=(d*d).sum(1)
    den=power.sum()
    return dict(dominant=int((2*abs(d).max(1)>abs(d).sum(1)).sum()),
                energy=float(den),largest=float(power.max()/den) if den else None,
                peak_pair=int(power.argmax()) if den else None)


def diagnose():
    t=old()
    from score180 import contrast,arithmetic
    r=meta('diagnose')
    a=arrays('diagnose')
    check(r['revision']=='763c17cb973162603bdeed36261d0802b3bfa36b' and
          git('show',r['revision']+':'+str((HERE/'capture.py').relative_to(ROOT)))==
          (HERE/'capture.py').read_bytes(),'launch version')
    prior=t.arrays('read')['raw']
    prior_meta=t.load('read.json')
    q=t.late()[0]
    y=arithmetic(t.cues().reshape(-1,2,16).astype(float)/524288,q.reshape(-1,2,16))
    check(r['controller']==sha((HERE/'capture.py').read_bytes()) and
          r['packet']==sha(packet(x=t.cues(),J=t.arrays('encode')['J'],axes=q))
          and all(r[k]==prior_meta[k] for k in ('probe','alignment','model','core')),'binding')
    raw=a['raw'].reshape(32,4,4,2,4)
    err=float(abs(raw[:,[0,3]]-prior[:,[0,5]]).max())
    check(err<1e-6 and np.array_equal(raw[:,3,:,0],raw[:,3,:,1]),'reproduction')
    energy=(a['head'][:16]**2).mean((0,2))
    l,h=np.unravel_index(np.argmax(energy),energy.shape)
    check((l+4,h,np.argsort(energy[l])[5])==(r['layer'],r['head'],r['control']),'selection')
    stats={}
    for k,name in enumerate(('J','early','late','cut')):
        v=raw[:,k].reshape(128,2,4)
        state=a['terminal'][:,k].reshape(128,2,4,768)
        features=contrast(state.swapaxes(-1,-2)).swapaxes(-1,-2)
        stats[name]=dict(dw=measure(contrast(v),y),concentration=anomaly(v),
                         ridge_validation=ridge(features,y),
                         dw_validation=measure(contrast(v[64:]),y[64:]))
    head={}
    for tag,v in zip(('intact','top','control'),[raw[:,0],a['clamp'][:,0],a['clamp'][:,1]]):
        v=v.reshape(128,2,4)
        head[tag]=dict(discovery=anomaly(v[:64]),validation=anomaly(v[64:]),
                       scores=measure(contrast(v[64:]),y[64:]))
    return dict(error=err,stats=stats,head=head,layer=r['layer'],selected=r['head'],
                comparison=r['control'],median_layer_gap=np.median(a['layer_gap'],axis=(0,2,3)).tolist(),
                selected_power_fraction=float(energy[l,h]/energy.sum()))


if __name__=='__main__':
    print(diagnose())
