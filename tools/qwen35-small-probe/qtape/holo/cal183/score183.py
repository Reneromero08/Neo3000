"""Independent units are subjects (twins grouped) and pairs, never coordinates."""
import math
from fit183 import ARMS,np,TAGS,base,check
from qualify import operation
ALPHA=.05/47


def test(d,margin):
    check(d.ndim==1 and len(d) in (128,256) and np.isfinite(d).all(),'units')
    w=int((d>1e-12).sum())
    l=int((d< -1e-12).sum())
    p=sum(math.comb(w+l,i) for i in range(w,w+l+1))/2**(w+l)
    gain=float(d.mean())
    return dict(win=w,loss=l,gain=gain,p=p,passed=p<ALPHA and gain>=margin)


def transfer(x,q,a):
    ask=base.evaluate.questions
    truth=ask(x,q)
    check(np.all(abs(truth)>1.e-12) and np.array_equal(truth[0],truth[1,:,::-1]),'truth')
    results={}
    for k in TAGS:
        z=a[k+'pred'].reshape(512,len(ARMS),16)
        losses={}
        hits={}
        table={}
        for j,name in enumerate(ARMS):
            v=z[:,j]
            e=((x-v)**2).reshape(2,256,2,8).mean((0,3))
            u=ask(v,q)
            acc=((u*truth>0)&(abs(u)>1.e-12)).mean((0,3))
            losses[name]=e.mean(1)
            hits[name]=acc.mean(1)
            rad=np.linalg.norm(v,axis=1)
            def summary(sl):
                return dict(mse=float(e[sl].mean()),sign=float(acc[sl].mean()),
                            half_mse=e[sl].mean(0).tolist(),half_sign=acc[sl].mean(0).tolist(),
                            norm=float(rad.reshape(2,256)[:,sl].mean()))
            table[name]=dict(total=summary(slice(None)),groups=[summary(slice(i,i+64))
                                                               for i in range(0,256,64)])
        tests={}
        for control in ('gain','own256','unsupervised'):
            tests[control+'_mse']=test((losses[control]-losses['joint'])/losses[control].mean(),
                                       .10 if control=='gain' else .02)
            tests[control+'_sign']=test(hits['joint']-hits[control],.02 if control=='gain' else .005)
        tests['wrong']=test(hits['joint']-hits['wrong'],.10)
        def improves(c):
            return all(cur['mse']<old['mse'] and cur['sign']>old['sign'] for cur,old in
                       zip(table['joint']['groups'],table[c]['groups'],strict=True)) and all(
                       all(t>s if tag=='half_sign' else t<s for t,s in
                           zip(table['joint']['total'][tag],table[c]['total'][tag],strict=True))
                       for tag in ('half_sign','half_mse'))
        passed=all(tests[n]['passed'] for n in ('gain_mse','gain_sign','wrong')) and all(
            improves(c) for c in ('gain','frozen'))
        results[k]=dict(table=table,tests=tests,calibrated=passed,
            superior=passed and all(t['passed'] for t in tests.values()) and
                     all(improves(c) for c in ('own256','unsupervised')))
    return results


def relay(x,u,a,ideal):
    z=a['z'].reshape(256,16)
    if ideal:
        check(np.array_equal(x,z),'ideal')
    operands={k:u[:,i].reshape(-1,16) for i,k in enumerate('DB')}
    r={}
    for p,k in ('DB','BD'):
        def solve(t):
            return operation(k,operation(p,t,operands[p]),operands[k])
        y=solve(x)
        def answer(tag,i):
            return a[tag+'answer'][:,i].reshape(-1,16)
        v=dict(live=answer(p,0),first_cut=answer(p,1),second_cut=answer(p,2),
               mutation=a[p+'mutation'].reshape(-1,16),reverse=answer(k,0),
               private=solve(np.zeros_like(x)),omitted=a[p+'bridge'][:,:,:16].reshape(-1,16),
               arithmetic=solve(z))
        def diff(t):
            return t[::2]-t[1::2]
        loss={key:((pred-y)**2).reshape(128,32).mean(1) for key,pred in v.items()}
        check(abs(loss['arithmetic'].mean()-np.mean((z-x)**2)/4)<1.e-14,'arithmetic')
        tests={}
        table={}
        for name,t in v.items():
            if name!='live' and not (ideal and name=='arithmetic'):
                tests[name]=test((loss[name]-loss['live'])/loss[name].mean(),.10)
            ranks=(diff(y)*diff(t)>0)&(abs(diff(t))>1.e-12)
            table[name]=dict(mse=float(loss[name].mean()),difference=float(((diff(y)-diff(t))**2).mean()),
                sign=float((y*t>0).mean()),rank=ranks.reshape(2,-1).mean(1).tolist(),
                groups=loss[name].reshape(4,32).mean(1).tolist())
        dependent=all(t['passed'] for n,t in tests.items() if n!='arithmetic') and min(table['live']['rank'])>=.6
        r[p+k]=dict(table=table,tests=tests,dependent=dependent,
                    advantage=not ideal and dependent and tests['arithmetic']['passed'])
    return r
