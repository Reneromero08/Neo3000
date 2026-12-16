"""Fit only on public examples. Row vectors, RMS scale per model and width."""
import numpy as np
import json
from functools import lru_cache
from station_launch import HERE,H,ROOT,file,check,sha,packet,encode,save,git
import calibration
import qualify

WIDTHS=(16,32,64,128,256)
TAGS='ADB'
ROUTES=('own','direct','chain','joint','wrong')


def meta(role):
    return json.loads(file(role+'.json').read_bytes())


def data(role):
    r=meta(role)
    name=file(role+'.npz')
    check(sha(name.read_bytes())==r['arrays_sha'],'digest')
    check(r['id']=='neo-infinity-neutral-182-'+role and
          r['controller']==sha((HERE/'station.py').read_bytes()),'identity')
    if role in ('pairs','cal'):
        body=packet(**qualify.pairs()) if role=='pairs' else packet(x=calibration.frames())
        check(sha(body)==r['packet'],'calibration binding')
        check(r['extras']==([] if role=='cal' else [sha((HERE/'native.py').read_bytes())]),'pair code')
    res=r['resources']
    check(res['swap']==res['oom']==0 and all(int(res['memory_events'][k])==0
          for k in ('max','high','oom','oom_kill')),'memory')
    with np.load(name,allow_pickle=False) as d:
        out={k:d[k] for k in d.files}
    check(all(np.isfinite(a).all() for a in out.values()),'finite')
    return out


def ridge(a,y):
    # Constant penalty relative to total signal power, also in the full-width dual.
    mu=a.mean(0)
    x=a-mu
    t=y-y.mean(0)
    reg=.001*np.sum(x*x)
    if x.shape[1]>len(x):
        w=x.T@np.linalg.solve(x@x.T+reg*np.eye(len(x)),t)
    else:
        w=np.linalg.solve(x.T@x+reg*np.eye(x.shape[1]),x.T@t)
    return np.vstack([w,y.mean(0)-mu@w])


def rotate(a,b):
    u,_,v=np.linalg.svd(a.T@b,full_matrices=False)
    r=u@v
    check(np.max(abs(r.T@r-np.eye(len(r))))<1e-10,'rotation')
    return r


def camera(x,k):
    seed,width,scale=dict(A=(8021,1024,.02),D=(169730,768,.04),B=(8033,384,.04))[k]
    return (x@np.random.default_rng(seed).normal(0,scale,(16,width))).astype('<f4').astype(float)


def apply(x,w):
    return x@w[:-1]+w[-1]


def metrics(v,y):
    e=(v-y)**2
    return dict(mse=float(e.mean()),axis=e.mean(0).tolist(),
                half=[float(z.mean()) for z in np.hsplit(e,2)],
                cosine=float(np.mean((v*y).sum(1)/np.linalg.norm(y,axis=1)/np.linalg.norm(v,axis=1))))


def support(y,z):
    # Score two independent orthogonal directions per half on each validation row.
    g=np.random.default_rng(182311)
    a=g.normal(size=(len(y),2,8))
    a[:,0]/=np.linalg.norm(a[:,0],axis=1,keepdims=True)
    a[:,1]-=a[:,0]*(a[:,0]*a[:,1]).sum(1,keepdims=True)
    def judge(x):
        u,v=np.moveaxis(np.einsum('nhi,nki->nhk',x.reshape(-1,2,8),a),-1,0)
        return np.sign(np.stack([u,u*v],axis=2))
    return float((judge(y)==judge(z)).mean())


def fit_arm(views,x,start):
    tr=slice(start,start+768)
    va=slice(1536,1792)
    sp=slice(1792,None)
    train=x[tr]
    means={}
    bases={}
    codes={}
    parameters={}
    reports={}
    for k in TAGS:
        h=views[k].astype(float)
        mu=h[tr].mean(0)
        _,s,vt=np.linalg.svd(h[tr]-mu,full_matrices=False)
        check(s[255]>0,'rank')
        means[k]=mu
        bases[k]=vt[:256].T
        codes[k]=(h-mu)@bases[k]
        cam=camera(x,k)
        reports[k]={}
        for name,v in [('camera',cam),('hidden',h)]:
            reports[k][name]=metrics(apply(v[sp],ridge(v[tr],train)),x[sp])
        parameters[k+'mu']=mu
        parameters[k+'P']=bases[k]
    grid={}
    function={}
    for n in WIDTHS:
        p=str(n)
        a={}
        for k in TAGS:
            v=codes[k][:,:n]
            r=np.linalg.norm(v[tr])/np.sqrt(len(train))
            a[k]=v/r
            parameters[k+p+'scale']=np.array(r)
        centroid=a['A'][tr]
        for _ in range(8):
            rot={k:rotate(a[k][tr],centroid) for k in TAGS}
            centroid=sum(a[k][tr]@rot[k] for k in TAGS)/3
        # Hold the A-side decoder fixed across routes. Compare transfers into A.
        heads={k:ridge(a[k][tr],train) for k in TAGS}
        parameters[p+'decoder']=heads['A']
        scores=[]
        function[p]=[]
        for i,k in enumerate(TAGS):
            other='B' if k=='D' else 'D'
            direct=np.eye(n) if k=='A' else rotate(a[k][tr],a['A'][tr])
            via=rotate(a[k][tr],a[other][tr])@rotate(a[other][tr],a['A'][tr])
            joint=rot[k]@rot['A'].T
            wrong=rotate(a[k][tr],np.roll(a['A'][tr],131,axis=0))
            routes=[heads[k]]+[np.vstack([m@heads['A'][:-1],heads['A'][-1]])
                              for m in (direct,via,joint,wrong)]
            parameters[k+p+'R']=np.stack([direct,via,joint,wrong])
            parameters[k+p+'own']=heads[k]
            v=apply(a[k],routes[1])
            scores.append(support(x[va],v[va]))
            function[p].append([support(x[va],apply(a[k][va],w)) for w in routes[1:4]])
            reports[k][p]={name:metrics(apply(a[k][sp],w),x[sp]) for name,w in zip(ROUTES,routes)}
        grid[p]=scores
    return parameters,reports,grid,function


@lru_cache(maxsize=1)
def fit():
    x=calibration.frames()/524288.
    views=data('cal')
    check(meta('cal')['archive']['archive']=='be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f'
          and meta('cal')['io'][0]['steps']==2056,'HOLO')
    params={}
    report={}
    for arm,start in [('N',0),('T',768)]:
        ps,stage,grid,function=fit_arm(views,x,start)
        params.update({arm+k:v for k,v in ps.items()})
        report[arm]=dict(stage=stage,validation=grid,functional=function)
    score=report['N']['validation']
    best=max(WIDTHS,key=lambda n:(min(score[str(n)]),sum(score[str(n)]),-n))
    report['selected']=best
    table=report['N']['functional'][str(best)]
    report['route']={k:1+int(np.argmax(v)) for k,v in zip(TAGS,table)}
    # The anchor defines the space. A->D->A is a round-trip sanity control.
    report['route']['A']=1
    prior=ROOT/'lab/neo-infinity-qual-181-predict.npz'
    check(sha(prior.read_bytes())==json.loads(prior.with_suffix('.json').read_bytes())['arrays_sha'],'legacy')
    with np.load(prior,allow_pickle=False) as d:
        report['legacy']={k:metrics(d['z'][64:,i].reshape(-1,16),x[1792:]) for i,k in enumerate('AD')}
    check(meta('pairs')['models']==meta('cal')['models'],'models')
    heads,report['native']=qualify.qualify(data('pairs'))
    report['hashes']={k:sha(v.tobytes()) for k,v in {**params,**heads}.items()}
    return params,heads,report


if __name__=='__main__':
    ps,w,r=fit()
    if not file('fit.json').exists():
        save('fit.json',encode(r))
    check(file('fit.json').read_bytes()==encode(r),'refit')
    print(r['selected'],r['N']['validation'],r['native'])
    for tag in TAGS:
        print(tag,{k:np.round(v['half'] if 'half' in v else v['direct']['half'],5).tolist()
                   for k,v in r['N']['stage'][tag].items()})
