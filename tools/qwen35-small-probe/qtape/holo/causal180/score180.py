"""One locked analysis. Independent unit is a pair of worlds, never a probe."""
import math
import sys
import numpy as np
import trial as t
from trial import check, e

OPS = ('direction','agreement')
TOL = 1.e-8
ALPHA = .05/9


def contrast(raw):
    # All tasks use one linear readout. No product or sign gating on neural scores.
    a,b,c,d = np.moveaxis(raw,-1,0)
    return np.stack([(a+b-c-d)/4,(a-b-c+d)/4],axis=-1)


def arithmetic(x,axes):
    a,b = np.moveaxis(x@axes.swapaxes(-1,-2),-1,0)
    return np.stack((a,a*b),axis=-1)


def tail(k,n):
    return sum(math.comb(n,i) for i in range(k,n+1))/2**n


def assess(v):
    win,loss = int((v>0).sum()),int((v<0).sum())
    return dict(gain=float(v.mean()),wins=win,losses=loss,p=tail(win,win+loss))


def interval(x):
    # Descriptive Wilson interval for successes per independent paired scene.
    n = len(x)
    p,z = float(np.mean(x)),1.959963984540054
    a = p+z*z/(2*n)
    d = z*math.sqrt((p*(1-p)+z*z/(4*n))/n)
    return [(a-d)/(1+z*z/n),(a+d)/(1+z*z/n)]


def signs(x):
    return np.where(abs(x)<=TOL,0,np.sign(x)).astype(int)


def score(raw,z,axes,x):
    n = e.N*4
    truth = arithmetic(x.reshape(n,2,16),axes)
    check(abs(truth).min()>1.e-12,'ambiguous sign')
    delta = truth[:,0]-truth[:,1]
    check(abs(delta).min()>1.e-12,'ambiguous order')
    y = np.sign(truth)
    discord = y[:,0]!=y[:,1]
    outputs = {k:contrast(raw[:,i].reshape(n,2,4)) for i,k in enumerate(e.ARMS)}
    outputs['decoder'] = arithmetic(z.reshape(n,2,16),axes)
    outputs['camera'] = truth
    rank,ans,table = {},{},{}
    for k,s in outputs.items():
        rank[k] = (signs(s[:,0]-s[:,1])==np.sign(delta)).astype(int)
        ans[k] = signs(s)
        by_op = {}
        for i,op in enumerate(OPS):
            a = rank[k][:,i]
            correct = ans[k][:,:,i]==y[:,:,i]
            both = correct.all(1)
            by_op[op] = dict(rank=int(a.sum()),ci95=interval(a),single=int(correct.sum()),
                             joint=int((both&discord[:,i]).sum()),eligible=int(discord[:,i].sum()),
                             reversals=int((ans[k][:,0,i]*ans[k][:,1,i]<0).sum()))
        table[k] = dict(**by_op,dual_rank=int(rank[k].all(1).sum()),
                        dual_sign=int((ans[k]==y).all((1,2)).sum()))
    check(np.array_equal(rank['restore'],rank['live']) and
          np.array_equal(ans['restore'],ans['live']) and
          np.array_equal(ans['replace_both'],ans['live'][:,::-1]) and not rank['cut'].any(),
          'numerical identity')
    tests,detail = {},{}
    for i,(op,hit,spared) in enumerate(zip(OPS,('replace_V','replace_K'),('replace_K','replace_V'))):
        a = rank['live'][:,i]
        tests[op+'_chance'] = assess(2*a-1)
        for other in ('static','scramble'):
            tests[op+'_'+other] = assess(a-rank[other][:,i])
        tests[op+'_specific'] = assess(rank[spared][:,i]-rank[hit][:,i])
        eligible = discord[:,i]&~discord[:,1-i]
        changed = (ans[hit]!=ans['live']).any(1)
        detail[op] = dict(pairs=int(eligible.sum()),target_only=int(
            (eligible&changed[:,i]&~changed[:,1-i]).sum()),
            off_target=int((eligible&changed[:,1-i]).sum()),
            spared_changes=int((rank[spared][:,i]!=a).sum()),
            target_drop=float(np.mean(a-rank[hit][:,i])),
            spared_rank=int(rank[spared][:,i].sum()))
    tests['both'] = assess(rank['live'].all(1).astype(int)-rank['static'].all(1).astype(int))
    check(len(tests)==9,'family')
    gates = dict(family=all(row['p']<ALPHA for row in tests.values()),
        gains=all(row['gain']>=.1 for k,row in tests.items() if not k.endswith('chance')),
        usefulness=all(table['live'][op]['rank']>=.65*n and table['live'][op]['eligible']>=32
                       and table['live'][op]['joint']>=.55*table['live'][op]['eligible']
                       and table['live'][op]['single']>=.65*2*n for op in OPS),
        specificity=all(v['spared_rank']>=.60*n and v['target_drop']>=.10 and
                        v['spared_changes']<=.10*n and v['pairs']>=16 and
                        v['target_only']>=.5*v['pairs'] and v['off_target']<=.10*v['pairs']
                        for v in detail.values()))
    return dict(n=n,accuracy=table,tests=tests,selectivity=detail,gates=gates,
                verdict='pass' if all(gates.values()) else 'reject')


def result(seal):
    t.bind(seal,t.DESIGN+t.ENC+t.QUERY+t.READ,t.KEYS+t.RESULT)
    t.audit('encode')
    traffic = t.audit('read')
    a = t.arrays('read')
    r = score(a['raw'],a['z'],t.late()[0].reshape(-1,2,16),np.ldexp(t.cues().astype(float),-19))
    r.update(predictions=seal,wire_bytes=traffic,
             files={k:t.sha(t.path(k).read_bytes()) for k in t.ALL if k not in t.RESULT})
    return r


if __name__=='__main__':
    if sys.argv[1:]==['open']:
        check(not t.path('results.json').exists(),'spent')
        r = result(t.rev())
        t.publish('results.json',t.encode(r))
    elif sys.argv[1:]==['verify']:
        r = t.load('results.json')
        check(t.encode(result(r['predictions']))==t.path('results.json').read_bytes(),'results')
    else:
        raise ValueError('open or verify')
    print(r['verdict'],r['gates'],r['accuracy']['live'])
