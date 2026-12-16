"""Secondary evidence. Score all arms without calling score183 or selecting a model."""
from fractions import Fraction
import math
import numpy as np
from study183 import cues,late,data,meta,file,save,encode,sha,check
from independent import answers

ARMS='frozen gain own32 joint32 direct256 own256 unsupervised omit joint wrong unit'.split()


def vote(v,delta,minimum):
    wins=sum(float(t)>1.e-12 for t in delta)
    losses=sum(float(t)<-1.e-12 for t in delta)
    n=wins+losses
    p=float(1-Fraction(sum(math.comb(n,i) for i in range(wins)),2**n))
    gain=math.fsum(delta)/len(delta)
    check((wins,losses,p)==(v['win'],v['loss'],v['p']) and abs(gain-v['gain'])<1e-11
          and v['passed']==(gain>=minimum and p<.05/47),'exact test')


def interval(v,seed):
    # Independent subject or pair resampling within each original group.
    g=np.random.default_rng(seed)
    a=np.array(v).reshape(4,-1)
    draws=sum(t[g.integers(len(t),size=(20000,len(t)))].mean(1)/4 for t in a)
    return [float(np.mean(v)),*np.quantile(draws,[.005,.995]).tolist()]


def validate_transfer(r,x,q,a):
    labels=answers(x,q)
    check(np.all(labels) and np.array_equal(labels[:256],labels[256:,::-1]),'twins')
    intervals={}
    for k in 'ADB':
        t=r[k]['tests']
        squared={}
        correct={}
        for j,name in enumerate(ARMS):
            y=a[k+'pred'][:,:,j,:].reshape(-1,16)
            groups=r[k]['table'][name]
            loss=(x-y)**2
            signs=answers(y,q)==labels
            mse=(loss[:256]+loss[256:])*.5
            hits=signs.astype(float)
            hits=(hits[:256]+hits[256:])*.5
            squared[name]=mse.mean(1)
            correct[name]=hits.mean((1,2))
            for n,cell in enumerate([*groups['groups'],groups['total']]):
                rows=slice(n*64,n*64+64) if n<4 else slice(None)
                means=[h.mean() for h in np.hsplit(mse[rows],2)]
                rates=hits[rows].mean((0,2))
                np.testing.assert_allclose(cell['half_mse'],means,atol=1.e-12,rtol=0)
                np.testing.assert_array_equal(cell['half_sign'],rates)
                check(abs(np.mean(means)-cell['mse'])<1.e-12 and np.mean(rates)==cell['sign'],'panel')
        for c in ('gain','own256','unsupervised'):
            vote(t[c+'_mse'],(squared[c]-squared['joint'])/np.mean(squared[c]),.1 if c=='gain' else .02)
            vote(t[c+'_sign'],correct['joint']-correct[c],.02 if c=='gain' else .005)
        vote(t['wrong'],correct['joint']-correct['wrong'],.10)
        intervals[k]={c:dict(mse_saved=interval(squared[c]-squared['joint'],18341),
                             sign_gain=interval(correct['joint']-correct[c],18341))
                      for c in ('gain','own256','unsupervised','joint32')}
    return intervals


def validate_relay(r,x,u,a,ideal):
    perm={'D':np.eye(16)[:,(np.arange(16)-3)%16],'B':np.eye(16)[:,::-1]}
    private={k:u[:,j].reshape(256,-1) for j,k in enumerate('DB')}
    z=a['z'].reshape(256,16)
    out={}
    for k,h in ('DB','BD'):
        rotation=perm[k]@perm[h]
        offset=private[k]@perm[h]/2+private[h]*math.sqrt(.5)
        y=x@rotation/2+offset
        final=lambda key,i:a[key+'answer'][:,i].reshape(256,-1)
        preds=dict(live=final(k,0),private=offset,arithmetic=z@rotation/2+offset,
                   first_cut=final(k,1),second_cut=final(k,2),reverse=final(h,0),
                   omitted=a[k+'bridge'][:,:,:16].reshape(256,-1),
                   mutation=a[k+'mutation'].reshape(256,-1))
        losses={}
        row=r[k+h]
        for name,v in preds.items():
            e=np.square(v-y).sum(1)/16
            losses[name]=(e[::2]+e[1::2])/2
            truth=y[::2]-y[1::2]
            diff=v[::2]-v[1::2]
            ranks=((truth*diff>0)&(abs(diff)>1.e-12)).reshape(2,-1).mean(1)
            d=row['table'][name]
            check(abs(d['mse']-float(e.mean()))<1.e-12 and
                  abs(d['difference']-float(np.mean((diff-truth)**2)))<1.e-12 and
                  ranks.tolist()==d['rank'] and d['sign']==float((y*v>0).mean()),'baseline')
        for name,v in losses.items():
            if name=='live' or (name=='arithmetic' and ideal):
                continue
            vote(row['tests'][name],(v-losses['live'])/v.mean(),.10)
        # Exact split into initial error propagated by arithmetic and additional relay error.
        source=preds['arithmetic']-y
        extra=preds['live']-preds['arithmetic']
        terms=[float(np.mean(src)) for src in (source**2,extra**2,2*source*extra)]
        check(abs(sum(terms)-losses['live'].mean())<1.e-12,'decomposition')
        first=(z@perm[k]+private[k])*math.sqrt(.5)
        bridge=preds['omitted']
        second=(bridge@perm[h]+private[h])*math.sqrt(.5)
        out[k+h]=dict(source_extra_cross=terms,first_local=float(np.mean((first-bridge)**2)),
                      second_local=float(np.mean((second-preds['live'])**2)),
                      mse_saved={name:interval(losses[name]-losses['live'],18342)
                                 for name in ('arithmetic','private','mutation')})
    return out


def main():
    r=meta('result')
    x=cues()/524288.
    q,u=late()
    stats=validate_transfer(r['transfer'],x,q,data('blind'))
    results={k:validate_relay(r[k],x[:256],u,data(role),k=='ideal')
             for k,role in [('relay','relay'),('ideal','ideal-relay')]}
    report=dict(tests=47,panels=3*11*5,transfer=stats,**results,result=sha(file('result.json').read_bytes()))
    if not file('independent.json').exists():
        save('independent.json',encode(report))
    check(file('independent.json').read_bytes()==encode(report),'independent')
    print('Verified 165 panel summaries and 47 tests')


if __name__=='__main__':
    main()
