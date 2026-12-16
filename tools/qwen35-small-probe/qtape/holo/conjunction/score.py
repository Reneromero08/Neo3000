"""Score the fixed 172 protocol. No model or service required."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import operate as op
import panel
from panel import ID,c,LAB

TOL=1.e-8


def sha(data):
    return sha256(data).hexdigest()


def sign(x):
    return np.where(abs(x)>TOL,np.sign(x),0)


def received():
    meta=(LAB/(ID+'.json')).read_bytes()
    r=json.loads(meta)
    raw=(LAB/(ID+'.npz')).read_bytes()
    c.check(r['id']==ID and r['driver']==sha(Path(op.__file__).read_bytes()) and
            r['mpnet']==op.WEIGHTS and r['fit']==op.FIT and r['decoder']==op.RECEIVER and
            r['input']==op.WIRE and r['block']==op.BLOCK and r['output']==sha(raw) and
            r['masked']==list(op.MASKED) and tuple(r['tags'])==op.TAGS,'provenance')
    with np.load(io.BytesIO(raw),allow_pickle=False) as f:
        data={k:f[k] for k in f}
    c.check(set(data)=={'scores','residual','linear'} and
            all(a.dtype==np.float64 and np.isfinite(a).all() for a in data.values()),'payload')
    c.check(data['scores'].shape==(10108,len(op.TAGS)) and
            all(data[k].shape==(246,16) for k in ('residual','linear')),'shape')
    return r,data,sha(meta)


def verify_receiver(wire,data):
    # Check every unique message against the previous pinned predictions.
    _,estimates=panel.directions.panels()
    j=c.arrays('taps',c.read('live.json')['taps'])['terminal'].reshape(32,6,8,32)[:,:2].transpose(0,2,1,3)
    rows,ids=np.unique(np.stack([wire[:,:32],wire[:,48:80]],1).reshape(-1,32),axis=0,return_inverse=True)
    ids=ids.reshape(-1,2)
    probe=np.stack([wire[:,32:48],wire[:,80:]],1)
    errors={}
    for name,k in [('residual','direct'),('linear','linear')]:
        pred,ok=estimates[name]
        known=dict(zip(map(bytes,j[ok]),pred[ok]))
        expected=np.stack([known[bytes(z)] for z in rows])
        errors[name]=float(abs(data[name]-expected).max())
        dots=np.einsum('bik,bik->bi',expected[ids],probe)
        product=dots[:,0]*dots[:,1]
        errors[k+'_score']=float(abs(product-data['scores'][:,op.TAGS.index(k)]).max())
    # Independent reconstruction of the shallow camera using closed-form tanh.
    obj=data['residual'][ids]
    mat=np.random.default_rng(169730).normal(0,.04,(16,768))
    def sensor(x):
        z=(x/np.linalg.norm(x,axis=1)[:,None])@mat
        return z.astype('f4').astype('f8').reshape(len(x),12,64)
    def distance(a,b):
        return (a*b).sum(-1)/(np.linalg.norm(a,axis=-1)*np.linalg.norm(b,axis=-1))
    x,u,y,v=map(sensor,(obj[:,0],probe[:,0],obj[:,1],probe[:,1]))
    reduced=(y*np.tanh(distance(x,u))[:,:,None]).reshape(len(x),-1)
    errors['camera']=float(abs(distance(reduced,v.reshape(len(x),-1))-data['scores'][:,op.TAGS.index('camera')]).max())
    return errors


def evaluate(scores,permutation,t,scenes,keep,controls):
    c.check(len(scores)==4*keep.sum() and np.array_equal(np.sort(permutation),np.arange(len(scores))),
            'permutation')
    answers=t[:,0,:,None]*t[:,1,None,:]
    c.check(joint_balanced(answers,keep),'asymmetric eligibility')
    target=answers[keep]
    n=len(target)
    s=scenes[keep]
    inv=np.argsort(permutation)
    arms={k:scores[inv,i].reshape(n,2,2) for i,k in enumerate(op.TAGS)}
    arms['component_product']=arms['left']*arms['right']
    expected={'left':np.broadcast_to(t[keep,0,:,None],target.shape),
              'right':np.broadcast_to(t[keep,1,None,:],target.shape)}
    run={}
    point={}
    ix=np.random.default_rng(172018).integers(32,size=(50000,32))
    ns=np.bincount(s,minlength=32)
    all_ns=np.bincount(scenes,minlength=32)
    c.check(ns.min()>0,'empty scene')
    def stat(values,on_full=False):
        y=values.reshape(n,4)
        by=np.bincount(s,weights=y.sum(1),minlength=32)
        den=(all_ns if on_full else ns)*4
        samples=by[ix].sum(1)/den[ix].sum(1)
        return dict(points=float(by.sum()),total=int(den.sum()),rate=float(by.sum()/den.sum()),
                    ci95=np.quantile(samples,[.025,.975]).tolist())
    for k,a in arms.items():
        wanted=expected.get(k,target)
        ok=sign(a)==wanted
        ties=sign(a)==0
        point[k]=ok+.5*ties
        run[k]=dict(all=stat(point[k],True),available=stat(point[k]),strict=int(ok.sum()),
                    ties=int(ties.sum()),perfect=int(ok.all((1,2)).sum()))
    # Old direct controls computed each factor separately. Retain their original rule.
    exact={}
    for k,p in controls.items():
        y=p[:,0,:,None]*p[:,1,None,:]
        hit=y==answers
        exact[k]=dict(all=int(hit.sum()),available=int(hit[keep].sum()),
                      perfect=int(hit.all((1,2)).sum()),all_factors=int((t==p).all((1,2)).sum()))
    diffs={k:stat(point['active']-point[k]) for k in
           ('cut_left','cut_right','camera','pre5','component_product','direct','linear','swapped')}
    both=(sign(arms['left'])==expected['left'])&(sign(arms['right'])==expected['right'])
    correct=sign(arms['active'])==target
    perfect=correct.all((1,2))
    full=both.all((1,2))
    reversed_both=((sign(arms['left'])==-expected['left'])&(sign(arms['right'])==-expected['right'])).all((1,2))
    factors=dict(both=int(both.sum()),all_correct=int(full.sum()),
                 joint_and_factors=int((perfect&full).sum()),perfect_despite_reversal=int((perfect&reversed_both).sum()),
                 component_conflicts=int((sign(arms['component_product'])!=sign(arms['active'])).sum()),
                 order_changes=int((sign(arms['active'])!=sign(arms['swapped'])).sum()))
    # For each physical row cut the information route. Check for zero numerical leakage.
    zero=all(not np.any(arms[k]) for k in ('cut_left','cut_right'))
    effects={}
    for k in ('pre5','camera','component_product','direct','swapped'):
        other=sign(arms[k])==target
        effects[k]=dict(corrected=int((correct&~other).sum()),lost=int((~correct&other).sum()))
    direction=(run['active']['available']['rate']>=.55 and all(diffs[k]['ci95'][0]>0
               for k in ('cut_left','cut_right')) and
               all(run[k]['available']['ci95'][0]>.5 for k in ('left','right')))
    incremental=all(diffs[k]['ci95'][0]>0 for k in ('camera','pre5','component_product','direct','linear'))
    return dict(scores=run,controls_171=exact,gains=diffs,orientation=factors,effects=effects,
                ordered_cells=int(len(answers)*4),admitted=n*4,cut_zero=zero,directional=direction,
                incremental=incremental,active_by_scene=np.bincount(s,weights=point['active'].sum((1,2))).tolist())


def joint_balanced(answers,keep):
    return panel.joint.balanced(answers,np.broadcast_to(keep[:,None,None],answers.shape))


def analyse():
    r,data,h=received()
    wire,perm,t,scenes,keep,controls=panel.build()
    c.check(sha(wire.tobytes())==op.WIRE,'transport')
    errors=verify_receiver(wire,data)
    result=evaluate(data['scores'],perm,t,scenes,keep,controls)
    workers=r['workers']
    checks={k:max(d['checks'][k] for d in workers) for k in workers[0]['checks']}
    numeric=(max(errors[k] for k in errors if k!='camera')<1.e-11 and errors['camera']<1.e-8
             and max(checks.values())<1.e-8 and max(v['compact'] for v in workers)<1.e-8
             and max(v['cut_gap'] for v in workers)==0 and result['cut_zero'])
    resources=(r['peak']<6<<30 and r['swap']==0 and
               all(int(r['memory_events'][k])==0 for k in ('max','oom','oom_kill')) and
               [d['cpu'] for d in workers]==list(range(6)) and sum(d['rows'] for d in workers)==len(wire))
    ok=bool(numeric and resources and result['directional'] and result['incremental'])
    return dict(id=ID,receipt=h,source=panel.PRIOR,numerical=numeric,resources=resources,reference_errors=errors,
                audits=checks,verdict='accept' if ok else 'reject',**result)


if __name__=='__main__':
    result=analyse()
    dest=LAB/(ID+'-results.json')
    if dest.exists():
        c.check(result==json.loads(dest.read_bytes()),'replay')
    else:
        with dest.open('x') as f:
            json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
            f.write('\n')
    print(result['verdict'],result['directional'],result['incremental'],result['scores']['active'])
