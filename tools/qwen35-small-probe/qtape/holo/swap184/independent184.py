"""Second scorer via SVD, factorized decoders, explicit permutation matrices and exact tails."""
from fractions import Fraction
from math import comb,fsum,sqrt
import numpy as np
from heads184 import g,qualify,check,sha,meta,file,save,encode,heads,MODELS,SPECS
from study184 import private,cues,audit

PERM={'S':np.eye(16)[:,(np.arange(16)-3)%16],'R':np.eye(16)[:,::-1]}


def close(a,b):
    np.testing.assert_allclose(a,b,atol=1.e-10,rtol=0)


def votes(row,v,minimum=None):
    wins=sum(1 for a in v if a>1.e-12)
    losses=sum(1 for a in v if a< -1.e-12)
    n=wins+losses
    prob=float(1-Fraction(sum(comb(n,j) for j in range(wins)),1<<n))
    gain=fsum(v)/len(v)
    passed=prob<.05/44 and (minimum is None or gain>=minimum)
    check(len(v)==128 and (row['win'],row['loss'],row['p'],row['passed'])==
          (wins,losses,prob,passed) and abs(gain-row['gain'])<1.e-10,'exact test')


def interval(delta):
    # Descriptive only. Stratify by input type and magnitude. Preserve pairs.
    rng=np.random.default_rng(18403)
    samples=sum(d[rng.integers(32,size=(20000,32))].mean(1)/4 for d in delta.reshape(4,32))
    return [float(delta.mean()),*np.quantile(samples,[.005,.995]).tolist()]


def features(t):
    y=t.reshape(-1,2,t.shape[-1]).astype(float)
    return np.hstack((y[:,0]-y[:,1],y[:,1]))


def affine(z,w):
    return np.column_stack([z,np.ones(len(z))])@w


def refit():
    # Fit one joint reconstruction of the inputs [x, u] per recipient.
    # Ridge is linear in the target. Every law-specific readout must agree
    # with composing that one reconstruction with the law.
    a=g.data('pairs')
    public=qualify.pairs()
    both=np.hstack((public['x'][:1536],public['u'][:1536]))
    target=both-both.mean(0)
    fits={}
    gaps={}
    original=heads()[0]
    for k in MODELS:
        z=features(a[k][:1536,0])
        m=z.mean(0)
        z-=m
        scale=np.repeat([np.linalg.norm(t)/sqrt(t.size) for t in np.hsplit(z,2)],z.shape[1]//2)
        u,s,vt=np.linalg.svd(z/scale,full_matrices=False)
        for name in SPECS:
            n=768 if name.startswith('equal') else len(s)
            reg=(.001 if k=='D' else .03) if name=='native' else int(name[-3:])/1000
            weight=s[:n]/(s[:n]**2+reg*len(z))
            w=(vt[:n].T*weight)@(u[:,:n].T@target)/scale[:,None]
            aug=np.vstack([w,both.mean(0)-m@w])
            fits[k+name]=aug
            for tag,p in PERM.items():
                merged=aug@np.vstack((p,np.eye(16)))/sqrt(2)
                err=abs(merged-original[k+tag+name]).max()
                check(err<1.e-9,'head factorization')
                gaps[k+tag+name]=float(err)
    return fits,gaps


def components(fits,q,arms):
    out={}
    losses={}
    for i,k in enumerate(MODELS):
        t=features(np.concatenate([a[k+'one'] for a in arms]))
        # Original carries i, crossed carries 1-i.
        u=np.concatenate([q[i],q[1-i]])
        z=np.vstack([a['z'].reshape(-1,16) for a in arms])
        for spec in SPECS:
            xhat,uhat=np.hsplit(affine(t,fits[k+spec]),2)
            dx=xhat-z
            du=uhat-u
            row=dict(message=float(np.mean(dx**2)),private=float(np.mean(du**2)))
            for tag,p in PERM.items():
                cross=float(np.mean((dx@p)*du))
                v=((xhat@p+uhat)/sqrt(2)-(z@p+u)/sqrt(2))**2
                losses[spec+k+tag]=v.reshape(2,128,32).mean((0,2))
                close(v.mean(),.5*(row['message']+row['private'])+cross)
                row[tag]=cross
            out[k+spec]=row
    return out,losses


def check_local(r,losses):
    stats={}
    for spec in SPECS:
        row=r['local'][spec]
        for tag in 'SR':
            d,b=[losses[spec+k+tag] for k in MODELS]
            for k,v in zip(MODELS,[d,b]):
                close(v.mean(),row['mse'][k+tag])
            votes(row['tests'][tag],(d-b)/d.mean(),.10)
            stats[spec+tag]=interval(d-b)
    for k in MODELS:
        d,b=[losses['native'+k+tag] for tag in 'SR']
        row=r['equivalence'][k]
        close([np.median(d/b),d.mean()/b.mean()],[row['median'],row['mean_ratio']])
        votes(row['lower'],d/b-.90)
        votes(row['upper'],1.10-d/b)
        stats[k+'_shift_minus_reverse']=interval(d-b)
    return stats


def check_orders(r,x,q,arms):
    errors={}
    diagnostics={}
    for i,arm in enumerate(arms):
        z=arm['z'].reshape(-1,16)
        for j,law in enumerate(('SR','RS')):
            k,h=('DB','BD')[i^j]
            name=('original_','crossed_')[i]+law
            row=r['relays'][name]
            first,last=map(PERM.get,law)
            rotation=first@last
            offset=q[j]@last*.5+q[1-j]*sqrt(.5)
            y=x@rotation*.5+offset
            def answer(model,n):
                return arm[model+'answer'][:,n].reshape(256,16)
            values=dict(live=answer(k,0),first_cut=answer(k,1),second_cut=answer(k,2),
                        omitted=arm[k+'bridge'][:,:,:16].reshape(-1,16),
                        mutation=arm[k+'mutation'].reshape(-1,16),private=offset,
                        arithmetic=z@rotation*.5+offset,reverse=answer(h,0))
            loss={}
            for key,v in values.items():
                diff=v[::2]-v[1::2]
                ref=y[::2]-y[1::2]
                e=np.square(y-v).sum(1)/16
                loss[key]=(e[::2]+e[1::2])/2
                cell=row['table'][key]
                close([e.mean(),np.mean((diff-ref)**2),np.mean(y*v>0)],
                      [cell['mse'],cell['difference'],cell['sign']])
                close(e.reshape(4,64).mean(1),cell['groups'])
                ranks=(abs(diff)>1.e-12)&(diff*ref>0)
                close(ranks.reshape(2,-1).mean(1),cell['rank'])
            for key in row['tests']:
                votes(row['tests'][key],(loss[key]-loss['live'])/loss[key].mean(),.10)
            errors[law+k+h]=loss['live']
            bridge=values['omitted']
            local1=(z@first+q[j])/sqrt(2)-bridge
            local2=(bridge@last+q[1-j])/sqrt(2)-values['live']
            diagnostics[name]=dict(first=float(np.mean(local1**2)),second=float(np.mean(local2**2)),
                savings={key:interval(loss[key]-loss['live']) for key in ('arithmetic','private','mutation')})
    for law in ('SR','RS'):
        d,b=errors[law+'BD'],errors[law+'DB']
        votes(r['order'][law],(d-b)/d.mean(),.02)
        diagnostics[law+'_BD_minus_DB']=interval(d-b)
    return diagnostics


def main():
    r=meta('result')
    q=[private()[:,i].reshape(-1,16) for i in range(2)]
    x=cues()[:256]/524288.
    arms=[audit.data(k) for k in ('relay','swap-relay')]
    fits,gaps=refit()
    terms,errors=components(fits,q,arms)
    local=check_local(r,errors)
    relay=check_orders(r,x,q,arms)
    data=encode(dict(result=sha(file('result.json').read_bytes()),tests=44,terms=terms,
                     gaps=gaps,local=local,relay=relay))
    if not file('independent.json').exists():
        save('independent.json',data)
    check(file('independent.json').read_bytes()==data,'independent')
    print('44 tests, 32 relay cells, 20 heads. Largest coefficient difference',max(gaps.values()))


if __name__=='__main__':
    main()
