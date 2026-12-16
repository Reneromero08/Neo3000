"""Independent enumeration of every orientation, erasure and budget."""
import sys
import numpy as np
import steward as s
import reader as f
import engine as e
from engine import check
import score as oracle


def panel(a,b,x,w,r,sl):
    a,b = ({k:v[sl] for k,v in d.items()} for d in (a,b))
    x,w,r = x[sl],w[sl],r[sl]
    truth = oracle.exact(x)
    check(np.array_equal(truth,a['raw']),'camera')
    y = np.take_along_axis(truth,w[...,None,None],axis=2).squeeze(2)
    masks = a['masks']
    report = {}
    risks = {}
    for key in (*f.ARMS,'best'):
        j = int(key=='best')
        p = a['raw' if j else key]
        pred,live = oracle.reference(p,r[...,j,:])
        check(np.allclose(pred,b[key],atol=2.e-15,rtol=0) and
              np.take_along_axis(live,w[...,None],axis=2).all(),'paid '+key)
        risks[key] = (b[key]-y)**2
        report[key] = oracle.metrics(b[key],y)
        report[key]['brier_before'] = float(((p.mean(2)-y)**2).mean())
    costs = {}
    for i,k in enumerate(('j','raw')):
        gains = oracle.losses(a[k])
        permitted = np.where(e.BITS.sum(1)<=e.BUDGET[:,None],gains,-1)
        pick = masks[...,i]
        chosen = np.take_along_axis(permitted,pick[...,None],axis=-1)[...,0]
        check(np.max(permitted.max(-1)-chosen)<2.e-14,'optimal purchase')
        costs[k] = int(e.BITS[pick].sum())
    cert = {}
    for k,tag in [('raw','certified'),('best','best_certified')]:
        v = b[tag]
        check(np.array_equal(v,np.where((b[k]==0)|(b[k]==1),b[k],-1))
              and ((v<0)|(v==y)).all(),'certificate')
        cert[k] = int((v>=0).sum())
    boot = np.random.default_rng(17702).integers(64,size=(20000,64))
    contrasts = {}
    for key,others in [('signed',('j','square','perm3','alone','ridge','best')),
                       ('full',('j','signed','raw','best','wrong','no_gate',
                                'fixed','gated','reverse','static_frame','ridge'))]:
        for other in others:
            contrasts[key+'_over_'+other] = oracle.compare(risks[other]-risks[key],boot)
    # Probabilities averaged over every potential future with purchases fixed.
    # Projection onto surviving worlds has risk = irreducible risk + squared bias.
    gains = oracle.losses(truth)
    var = truth.var(2).mean(-1)
    base,opt = [float(np.mean(var-np.take_along_axis(gains,masks[...,i,None],-1)[...,0]))
                for i in (0,1)]
    expected = dict(best=opt)
    for name in ('j','signed','full','raw'):
        d = a[name]-truth
        explained = np.take_along_axis(oracle.losses(d),masks[...,0,None],-1)[...,0]
        expected[name] = base+float(np.mean(d.mean(2)**2)+explained.mean())
    gold = truth[:,:,0,:48]
    sign = {}
    for k,z in [('j',a['z']),('signed',a['directions'][:,0]),('full',a['directions'][:,1])]:
        hit = (e.margins(z)[:,:,0,:48]>=0)==gold
        if k=='j':
            ref = hit
        sign[k] = [int(hit.sum()),int((hit&~ref).sum()),int((ref&~hit).sum())]
    return dict(arms=report,paired=contrasts,cost=costs,certified=cert,expected=expected,
                gate_count=int(a['gate'].sum()),legacy_count=int((a['third']>=.159).sum()),
                frame_count=int((a['mass']>0).sum()),signs=sign,questions=int(y.size))


def score():
    s.audit('first')
    s.audit('paid')
    keys = s.read('opening.json')
    cal = s.read('design.json')['calibration']
    check(cal==s.calibration(),'historical bank')
    a,b = s.arrays('first.npz'),s.arrays('paid.npz')
    x = s.image(keys['image'])
    seen = set(map(tuple,np.asarray(cal['values'])))
    rows = set(map(tuple,x.reshape(-1,16)))
    check(len(rows)==1024 and not rows.intersection(seen),'repeats')
    w = s.states(keys)[0]
    reports = s.reports(keys,a['masks'])
    out = {k:panel(a,b,x,w,reports,sl) for k,sl in
           [('iid',slice(64)),('trajectory',slice(64,None))]}
    def passed(k,pairs,margin):
        return all(d['mean']>=margin and d['p']<=.05/3 for d in
                   (out[k]['paired'][p] for p in pairs))
    out['replication'] = passed('iid',['signed_over_j','signed_over_perm3'],.005)
    out['temporal'] = passed('trajectory',['full_over_gated','full_over_reverse',
                                          'full_over_static_frame'],.001)
    out['beats_arithmetic'] = all(passed(k,['full_over_raw','full_over_best'],.01)
                                   for k in ('iid','trajectory'))
    out['files'] = {k:s.sha(s.path(k).read_bytes()) for k in s.DESIGN+s.FIRST+s.PAID+s.OPEN}
    return out


if __name__=='__main__':
    if sys.argv[1:]==['open']:
        s.bind(s.rev(),s.DESIGN+s.FIRST+s.PAID,s.OPEN)
        result = score()
        result['seal'] = s.rev()
        s.publish('results.json',s.encode(result))
    else:
        saved = s.read('results.json')
        s.bind(saved['seal'],s.DESIGN+s.FIRST+s.PAID,s.OPEN)
        result = score()
        result['seal'] = saved['seal']
        check(s.encode(result)==s.path('results.json').read_bytes(),'results')
    for key in ('iid','trajectory'):
        print(key,{k:round(v['brier'],6) for k,v in result[key]['arms'].items()})
    print('verified',s.sha(s.encode(result)))
