"""One-shot custodian. Role inputs and predictions are separately committed."""
import sys
import secrets
from functools import lru_cache
from heads184 import (HERE,Q,H,ROOT,heads,check,sha,git,rev,file,meta,save,encode,packet,
                      np,base,prev,g,MODELS,OPS)
from transport184 import audit,launch
import score184

ROLES=('blind','relay','swap-relay')
KEYS=['draw-key.json','late-key.json']
GROUPS=[['design.json'],['blind.json','blind.npz'],['late.json'],
        ['relay.json','relay.npz'],['swap-relay.json','swap-relay.npz']]
ALL=sum(GROUPS,[])+KEYS+['result.json']
PRIOR='ee70be65ac3c95b7094aeebb085b915972d2817b'


def bind(commit,n):
    check(len(commit)==40 and not set(commit)-set('abcdef0123456789'),'revision')
    git('merge-base','--is-ancestor',PRIOR,commit)
    git('merge-base','--is-ancestor',commit,rev())
    paths=[HERE/s for s in 'PLAN.md PROTOCOL.md heads184.py station184.py transport184.py score184.py study184.py tests184.py'.split()]
    paths+=[file('fit.json')]+[file(s) for s in sum(GROUPS[:n],[])]
    for p in paths:
        check(not p.is_symlink() and git('rev-parse',commit+':'+str(p.relative_to(ROOT)))==
              git('hash-object',str(p)),p.name)
    for k in sum(GROUPS[n:],[])+KEYS+['result.json']:
        check(not git('ls-tree',commit,'--',str(file(k).relative_to(ROOT))),'premature '+k)


def history():
    paths=base.sources()+[g.file(k) for k in base.QUAL+base.ALL]
    paths+=[Q/n for n in 'fit183.py wire183.py replay183.py study183.py score183.py station183.py'.split()]
    paths+=[prev.file(k) for k in ['fit.json',*prev.ALL]]
    for p in paths:
        check(not p.is_symlink() and git('rev-parse',PRIOR+':'+str(p.relative_to(ROOT)))==
              git('hash-object',str(p)),p.name)


def cues():
    k=meta('draw-key')
    x=np.vstack([base.quantize(base.rng(k['sphere']).normal(size=(128,16))),
                 base.image(k['stroke'])[:16].reshape(-1,16)])
    r=base.rng(k['radius'])
    idx=np.r_[64:128,192:256]
    scales=r.uniform(.55,.8,128)+.65*r.integers(2,size=128)
    x[idx]=np.rint(x[idx]*scales[:,None]).astype('<i4')
    full=np.vstack([x,np.roll(x,8,axis=1)])
    v=np.vstack([base.frames(),base.cues(),prev.cues(),full])
    check(len(np.unique(v,axis=0))==len(v),'overlap')
    return full


def private():
    x=base.rng(meta('late-key')['private']).normal(size=(32,2,4,16))
    return (x/np.linalg.norm(x,axis=-1,keepdims=True)).repeat(2,axis=2)


def new(index,fields):
    body=encode({name:secrets.token_hex(32) for name in fields.split()})
    save(KEYS[index],body)
    return sha(body)


@lru_cache(None)
def frozen():
    p,old=prev.frozen()
    w,r=heads()
    check(all(meta('fit')[k]==v for k,v in r.items()) and
          all(t['passed'] for t in r['native'].values()),'qualification')
    return p,old,w


def payload(role):
    p,old,w=frozen()
    if role=='blind':
        pads=base.rng(meta('draw-key')['pads']).bytes(8*8192)
        return dict(x=cues(),pads=np.frombuffer(pads,'u1'),**p)
    check(role in ROLES[1:],'relay')
    pads=base.rng(meta('late-key')[role]).bytes(32*8192)
    swap=role=='swap-relay'
    arm={}
    for k,tag in zip(MODELS,OPS[::-1] if swap else OPS):
        arm[k+'w']=w[k+tag+'native']
        arm[k+'layer']=old[k+'layer']
    u=private()
    return dict(j=audit.data('blind')['Acode'][:32],private=u[:,::-1].copy() if swap else u,
                swap=np.array(int(swap)),pads=np.frombuffer(pads,'u1'),decoder=p['decoder'],**arm)


def bound(role):
    sender=role=='blind'
    r=meta('design' if sender else 'late')
    p=payload(role)
    check(sha(file(KEYS[0 if sender else 1]).read_bytes())==r['key'] and
          r[role]==sha(packet(**p)),'inputs')
    return p,[] if sender else [meta('design')['blind']]


def replay(seal):
    chain=[meta('design')['code'],meta('blind')['revision'],meta('late')['forecasts'],
           meta('relay')['revision'],meta('swap-relay')['revision'],seal]
    for n,c in enumerate(chain):
        bind(c,n)
        if n:
            git('merge-base','--is-ancestor',chain[n-1],c)
    for k in KEYS:
        check(not git('log','--format=%H',seal,'--',str(file(k).relative_to(ROOT))),'early key')
    jobs={role:audit.stage(role,*bound(role)) for role in ROLES}
    owners={e['owner'] for role in ROLES for e in meta(role)['events']}
    check(len(owners)==72,'pads')
    a,b=[audit.data(role) for role in ROLES[1:]]
    report=score184.score(cues()[:256]/524288.,private(),a,b)
    return dict(history=chain,wire=jobs,**report,
                hashes={k:sha(file(k).read_bytes()) for k in ['fit.json']+ALL[:-1]})


def main(role):
    history()
    if role=='draw':
        bind(rev(),0)
        check(np.__version__=='2.3.5' and not any(file(k).exists() for k in ALL),'spent')
        frozen()
        h=new(0,'sphere stroke radius pads')
        save('design.json',encode(dict(code=rev(),key=h,blind=sha(packet(**payload('blind'))))))
    elif role=='late':
        bind(rev(),2)
        audit.stage('blind',*bound('blind'))
        h=new(1,'private relay swap-relay')
        fields={r:sha(packet(**payload(r))) for r in ROLES[1:]}
        save('late.json',encode(dict(forecasts=rev(),key=h,**fields)))
    elif role in ROLES:
        bind(rev(),[1,3,4][ROLES.index(role)])
        p,deny=bound(role)
        launch(role,p,deny)
        print(audit.stage(role,p,deny))
    elif role in ('open','verify'):
        r=replay(rev() if role=='open' else meta('result')['history'][-1])
        if role=='open':
            save('result.json',encode(r))
        check(file('result.json').read_bytes()==encode(r),'score')
        print(r['wire'],r['gates'])
    else:
        raise ValueError(role)


if __name__=='__main__':
    main(*sys.argv[1:])
