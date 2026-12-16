"""Opening and independent four-world reference. No service invocation."""
from math import comb
import itertools
import numpy as np
import engine as e
from engine import check
import study as s


def exact(x):
    # Physical flips and integer signs. Avoid the engine permutation tables,
    # margin code, sign products, erasure filter and Walsh formula.
    rows = []
    for v,h in itertools.product(range(2),repeat=2):
        t = x.reshape(-1,8,4,4)
        if h:
            t = np.flip(t,axis=-1)
        if v:
            t = np.flip(t,axis=-2)
        dot = (t.reshape(-1,8,1,16).astype('i8')*e.Q).sum(-1)
        b = dot>=0
        rows.append(np.concatenate((b[...,:48],b[...,48:64]==b[...,64:]),-1))
    return np.stack(rows,axis=2).astype(float)


def losses(p):
    # Expected reduction in conditional variance, enumerating all possible
    # partial reports and their joint probabilities given each of four worlds.
    ans = []
    for m in range(4):
        val = np.zeros(p.shape[:2])
        for a,b in itertools.product((-1,0,1),repeat=2):
            weights = []
            for v,h in itertools.product(range(2),repeat=2):
                prob = .25
                for j,(r,t) in enumerate([(a,h),(b,h^v)]):
                    if m & (1<<j):
                        prob *= .25 if r<0 else .75*(r==t)
                    else:
                        prob *= r<0
                weights.append(prob)
            if sum(weights):
                mean = np.average(p,axis=2,weights=weights)
                val += sum(weights)*((mean-p.mean(2))**2).mean(-1)
        ans.append(val)
    return np.stack(ans,-1)


def reference(p,r):
    live = []
    for v,h in itertools.product(range(2),repeat=2):
        live.append(((r[...,0]==-1)|(r[...,0]==h)) &
                    ((r[...,1]==-1)|(r[...,1]==(h^v))))
    keep = np.stack(live,-1)
    return (p*keep[...,None]).sum(-2)/keep.sum(-1,keepdims=True),keep


def compare(delta,ix):
    per = delta.reshape(64,-1).mean(1)
    n = int((per!=0).sum())
    k = int((per>0).sum())
    p = sum(comb(n,j) for j in range(k,n+1))/2**n
    return dict(mean=float(per.mean()),win=k,tie=64-n,loss=n-k,p=p,
                ci95=np.quantile(per[ix].mean(1),[.025,.975]).tolist())


def metrics(p,y):
    correct = ((p>.5)==y).astype(float)
    correct[p==.5] = .5
    take = np.maximum(p,1-p)>=.90
    bins = []
    for j in range(10):
        sel = np.minimum(9,(p*10).astype(int))==j
        if sel.any():
            bins.append([int(sel.sum()),float(p[sel].mean()),float(y[sel].mean())])
    return dict(brier=float(np.mean((p-y)**2)),accuracy=float(correct.mean()),
                coverage=int(take.sum()),errors=int((1-correct[take]).sum()),
                calibration=bins,ece=sum(n*abs(a-b) for n,a,b in bins)/y.size)


def evaluate(x,w,a,b,r):
    truth = exact(x)
    check(np.array_equal(a['raw'],truth),'integer camera')
    y = np.take_along_axis(truth,w[...,None,None],axis=2).squeeze(2)
    masks = a['masks']
    expected = {}
    for j,key in enumerate(('j','raw')):
        gain = losses(a[key])
        permitted = np.where(e.BITS.sum(1)<=e.BUDGET[:,None],gain,-1)
        selected = np.take_along_axis(gain,masks[...,j,None],axis=-1)[...,0]
        check(np.max(permitted.max(-1)-selected)<2e-14,'payment optimality')
        expected[key] = np.bincount(masks[...,j].ravel(),minlength=4).tolist()
    names = ('j','raw','q14','linear','shuffled','best')
    out = {}
    for k in names:
        j = int(k=='best')
        pc,live = reference(a['raw' if j else k],r[...,j,:])
        check(np.allclose(pc,b[k],rtol=0,atol=2e-15),'posterior '+k)
        check(np.take_along_axis(live,w[...,None],axis=2).all(),'lost actual world')
        out[k] = b[k]
    for k,tag in [('raw','certified'),('best','best_certified')]:
        check(np.array_equal(b[tag],np.where((b[k]==0)|(b[k]==1),b[k],-1))
              and ((b[tag]<0)|(b[tag]==y)).all(),'false certificate')
    for k in ('j','raw'):
        out[k+'_before'] = a[k].mean(2)
    # No information from unseen sensors, and no retraining in any ablation.
    for k in ('j','raw'):
        for j,label in enumerate(('A','B')):
            cut = r[...,0,:].copy()
            cut[...,1-j] = -1
            out[k+'_'+label] = reference(a[k],cut)[0]
    out['j_wrong'] = reference(a['j'],np.where(r[...,0,:]<0,-1,1-r[...,0,:]))[0]
    ix = np.random.default_rng(17602).integers(64,size=(20000,64))
    stats = {k:metrics(p,y) for k,p in out.items()}
    paired = {k:compare((p-y)**2-(b['j']-y)**2,ix) for k,p in out.items() if k!='j'}
    # Exact conditional squared regret with both policies, independent of realized gold.
    gain = losses(truth)
    opt = [np.take_along_axis(gain,masks[...,k,None],-1)[...,0] for k in (0,1)]
    bias = np.mean((b['raw']-b['j'])**2)
    return dict(forecasts=stats,baseline_minus_j=paired,purchases=expected,
                costs={k:a[1]+a[2]+2*a[3] for k,a in expected.items()},
                raw_plan_regret=float((opt[1]-opt[0]).mean()),
                matched_conditional_regret=float(bias),
                disagreement=int((masks[...,0]!=masks[...,1]).sum()),
                joint_only=int(((masks[...,0]==3)&(masks[...,1]==3))[:,2].sum()),
                tied_truth=int((truth.min(2)==truth.max(2)).sum()),
                matched_certs=int((b['certified']>=0).sum()),
                optimum_certs=int((b['best_certified']>=0).sum()),
                questions=int(y.size),scenes=len(y),unique=int(len(np.unique(x.reshape(-1,16),axis=0))))


def score():
    for role in ('first','paid'):
        s.audit(role)
    d = s.read('design.json')
    check(d['calibration']==s.calibration(),'historical calibration drift')
    keys = s.read('opening.json')
    a,b = s.arrays('first.npz'),s.arrays('paid.npz')
    result = evaluate(s.image(keys['image']),s.states(keys)[0],a,b,s.reports(keys,a['masks']))
    result.update(id=e.ID,files={f:s.sha(s.path(f).read_bytes()) for f in s.DESIGN+s.FIRST+s.PAID+s.OPEN})
    return result


if __name__=='__main__':
    from sys import argv
    if argv[1:]==['open']:
        s.bind(s.rev(),s.DESIGN+s.FIRST+s.PAID,s.OPEN)
        result = score()
        result['seal'] = s.rev()
        s.publish('results.json',s.encode(result))
    else:
        saved = s.read('results.json')
        s.bind(saved['seal'],s.DESIGN+s.FIRST+s.PAID,s.OPEN)
        result = score()
        result['seal'] = saved['seal']
        check(s.encode(result)==s.path('results.json').read_bytes(),'changed result')
    print(result['costs'],{k:round(v['brier'],6) for k,v in result['forecasts'].items()})
