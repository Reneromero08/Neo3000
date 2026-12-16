"""Ordered losses and paired recipient/operation contrasts."""
from heads184 import MODELS,OPS,SPECS,op,local_losses,heads,check,np
import score183
ALPHA=.05/44


def test(delta,margin):
    v=score183.test(delta,margin)
    v['passed']=v['p']<ALPHA and v['gain']>=margin
    return v


def by_operation(a,swap):
    # score183 uses D for shift and B for reversal. Relabel at the boundary.
    items=['answer','mutation','bridge']
    out={'z':a['z']}
    for k,m in zip(MODELS,MODELS[::-1] if swap else MODELS):
        for item in items:
            out[k+item]=a[m+item]
    return out


def local(a,b,u):
    # Both operation heads see every first receiving state. Pair the same
    # object and private vector across networks, then average both vectors.
    first=local_losses(a,heads()[0],u)
    second=local_losses(b,heads()[0],u[:,::-1])
    x={k:((v+second[k])*.5).reshape(128,2).mean(1) for k,v in first.items()}
    result={}
    for spec in SPECS:
        v={k:x[spec+k] for k in ('DS','DR','BS','BR')}
        tests={}
        for tag in OPS:
            d,t=v['D'+tag],v['B'+tag]
            tests[tag]=test((d-t)/d.mean(),.10)
        result[spec]=dict(mse={k:float(t.mean()) for k,t in v.items()},tests=tests)
    eq={}
    for k in MODELS:
        ratio=x['native'+k+'S']/x['native'+k+'R']
        low=test(ratio-.90,-1.e30)
        high=test(1.10-ratio,-1.e30)
        rel=float(x['native'+k+'S'].mean()/x['native'+k+'R'].mean())
        eq[k]=dict(lower=low,upper=high,median=float(np.median(ratio)),mean_ratio=rel,
                   equivalent=low['passed'] and high['passed'] and .95<rel<1.05)
    return result,eq


def score(x,u,a,b):
    check(np.array_equal(a['z'],b['z']) and np.array_equal(a['in'],b['in']),'same code')
    table={}
    compare={}
    for name,v in [('original',a),('crossed',b)]:
        rows=score183.relay(x,u,by_operation(v,name=='crossed'),False)
        for direction,row in rows.items():
            for t in row['tests'].values():
                t['passed']=t['p']<ALPHA and t['gain']>=.10
            row['dependent']=min(row['table']['live']['rank'])>=.6 and all(
                t['passed'] for key,t in row['tests'].items() if key!='arithmetic')
            row['advantage']=row['dependent'] and row['tests']['arithmetic']['passed']
            law='SR' if direction=='DB' else 'RS'
            table[name+'_'+law]=row
    for tag,i in [('SR',0),('RS',1)]:
        y=op(tag[1],op(tag[0],x,u[:,i].reshape(-1,16)),u[:,1-i].reshape(-1,16))
        def loss(arm,key):
            return ((arm[key+'answer'][:,0].reshape(-1,16)-y)**2).reshape(128,32).mean(1)
        db,bd=(a,b) if i==0 else (b,a)
        d,t=loss(bd,'B'),loss(db,'D')
        compare[tag]=test((d-t)/d.mean(),.02)
    effects,eq=local(a,b,u)
    gates=dict(dependence=all(t['dependent'] for t in table.values()),
               advantage=all(t['advantage'] for t in table.values()),
               recipient=all(t['passed'] for v in effects.values() for t in v['tests'].values()),
               equivalent=all(v['equivalent'] for v in eq.values()),
               order=all(t['passed'] for t in compare.values()))
    return dict(relays=table,order=compare,local=effects,equivalence=eq,gates=gates)
