"""Opening and frozen analysis. No model or guest."""
from math import comb
import sys
import numpy as np
import custodian178 as s
from custodian178 import c,check,fit
import score as oracle

PAIRS = [('feral',k) for k in ('ridge','kernel','expanded','frozen','permuted')]+[
         ('kernel','ridge'),('kernel','expanded')]


def compare(diff,boot):
    d = diff.reshape(64,-1).mean(1)
    win,loss = int((d>0).sum()),int((d<0).sum())
    n = win+loss
    p = min(1.,2*sum(comb(n,i) for i in range(max(win,loss),n+1))/2**n)
    gain = float(d.mean())
    return dict(gain=gain,win=win,loss=loss,tie=64-n,p=p,p_adj=min(1.,14*p),
                ci95=np.quantile(d[boot].mean(1),[.025,.975]).tolist(),
                passes=bool(abs(gain)>=.002 and 14*p<=.05 and gain*(win-loss)>0))


def panel(x,dirs,prob):
    truth = oracle.exact(x)[:,:,0]
    metrics,risks = {},{}
    check(prob.shape==(64,len(c.ALL),8,64) and ((0<=prob)&(prob<=1)).all(),'forecasts')
    for i,name in enumerate(c.ALL):
        p = prob[:,i]
        v = dirs[:,i]
        signs = fit.e.margins(v)[:,:,0]>=0
        hit = signs==truth
        metrics[name] = dict(**oracle.metrics(p,truth),hits=int(hit.sum()),
                 planes=int(hit[:,:,:48].sum()),agreements=int(hit[:,:,48:].sum()),
                 cosine=float((c.unit(v)*c.unit(x.astype(float))).sum(-1).mean()))
        risks[name] = (p-truth)**2
    boot = np.random.default_rng(178).integers(64,size=(20000,64))
    pairs = {k+'_'+l:compare(risks[l]-risks[k],boot) for k,l in PAIRS}
    return dict(metrics=metrics,pairs=pairs,questions=int(truth.size))


def score():
    for role in ('encode','read'):
        s.audit(role)
    models,choices = fit.fit()
    check(s.load('fit.json')['selection']==choices and
          all(np.array_equal(models[k],v) for k,v in s.arrays('fit').items()),'rebuild')
    x = s.images(s.load('opening.json'))
    train,dev,cal = fit.history()
    old = np.vstack([train[1],dev[2],cal[2]])
    check(len(np.unique(np.vstack([old,x.reshape(-1,16)]),axis=0))==
          1024+len(np.unique(old,axis=0)),'repeated image')
    a = s.arrays('read')
    out = {name:panel(x[t],a['directions'][t],a['prob'][t])
           for name,t in [('two',slice(64)),('three',slice(64,None))]}
    def wins(k,l):
        return all(v['passes'] and v['gain']>0 for v in
                   (out[p]['pairs'][k+'_'+l] for p in ('two','three')))
    out['feral_superior'] = all(wins('feral',k) for k in ('ridge','expanded','kernel'))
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
    for name in ('two','three'):
        print(name,{k:round(v['brier'],7) for k,v in out[name]['metrics'].items()})
    print('verified',s.sha(s.encode(out)))
