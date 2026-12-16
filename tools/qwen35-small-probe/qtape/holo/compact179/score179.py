"""One frozen opening. Exact fidelity and predictive quality are distinct."""
import sys
import numpy as np
import custody179 as s
from custody179 import c,check,fit
import score as oracle
import engine as e


def panel(x,d,p):
    y = oracle.exact(x)[:,:,0]
    check(p.shape==(64,len(c.ALL),8,64) and ((0<=p)&(p<=1)).all(),'forecast')
    boot = np.random.default_rng(179).integers(64,size=(30000,64))
    scores = {}
    for i,k in enumerate(c.ALL):
        q = p[:,i]
        hit = e.margins(d[:,i])[:,:,0]>=0
        loss = ((q-y)**2).mean((1,2))
        error = (hit!=y).mean((1,2))
        if not i:
            ref = hit
            orig = loss,error
        def paired(delta):
            dist = delta[boot].mean(1)
            return dict(mean=float(delta.mean()),wins=int((delta<0).sum()),ties=int((delta==0).sum()),
                        ci=np.quantile(dist,[.025,.975]).tolist(),upper=float(np.quantile(dist,.975)))
        db,de = paired(loss-orig[0]),paired(error-orig[1])
        scores[k] = dict(brier=float(loss.mean()),correct=int((hit==y).sum()),error=float(error.mean()),
             flips=int((hit!=ref).sum()),changed=int((q!=p[:,0]).sum()),
             max_abs=float(abs(q-p[:,0]).max()),mean_abs=float(abs(q-p[:,0]).mean()),
             max_coordinate=float(abs(d[:,i]-d[:,0]).max()),loss_change=db,error_change=de,
             no_observed_loss=bool(db['mean']<=0 and de['mean']<=0),
             upper_at_most_zero=bool(db['upper']<=0 and de['upper']<=0))
    return scores


def score():
    for role in ('encode','read'):
        s.audit(role)
    x = s.images(s.load('opening.json'))
    j = s.arrays('encode')['J']
    train,dev,_ = fit.data()
    old = np.vstack([train,dev])
    both = np.vstack([old,fit.unit(j.reshape(-1,32))])
    check(len(np.unique(both,axis=0))==len(np.unique(old,axis=0))+1024 and
          len(np.unique(x.reshape(-1,16),axis=0))==1024,'fresh')
    a = s.arrays('read')
    out = {k:panel(x[t],a['directions'][t],a['prob'][t])
           for k,t in [('two',slice(64)),('three',slice(64,None))]}
    bank = s.arrays('fit')
    full,_ = c.expand('teacher',bank['teacher'])
    exact,_ = c.expand('exact',bank['exact'])
    check(full.tobytes()==exact.tobytes() and bank['exact'][-96:].tobytes()==bank['teacher'][-96:].tobytes(),'dictionary')
    out['sizes'] = c.SIZES
    out['quality_pass'] = {k:all(out[stratum][k]['upper_at_most_zero'] for stratum in ('two','three'))
                           for k in ('half','refined')}
    out['files'] = {k:s.sha(s.path(k).read_bytes()) for k in s.FIT+s.DESIGN+s.ENC+s.READ+s.OPEN}
    return out


if __name__=='__main__':
    opening = sys.argv[1:]==['open']
    seal = s.rev() if opening else s.load('results.json')['seal']
    s.bind(seal,s.FIT+s.DESIGN+s.ENC+s.READ,s.OPEN+s.RESULT)
    out = score()
    out['seal'] = seal
    if opening:
        s.publish('results.json',s.encode(out))
    check(s.encode(out)==s.path('results.json').read_bytes(),'result')
    for k in c.ALL:
        print(k,c.SIZES[k],[(round(out[p][k]['brier'],6),out[p][k]['correct'],out[p][k]['flips']) for p in ('two','three')])
    print('verified',s.sha(s.encode(out)))
