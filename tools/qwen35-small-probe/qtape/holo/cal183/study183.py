"""Single-draw custodian. No seeds or scoring code enter the remote services."""
import sys
import secrets
from functools import lru_cache
from fit183 import (base,fit,encode,sha,check,rev,git,file,meta,save,packet,np,
                    HERE,ROOT,g,spent)
from wire183 import launch,stage,data
import score183

GROUPS=[['design.json'],['blind.json','blind.npz'],['late.json'],
        ['relay.json','relay.npz'],['ideal-relay.json','ideal-relay.npz']]
KEYS=['draw-key.json','late-key.json']
ALL=sum(GROUPS,[])+KEYS+['result.json']


def bind(commit,n):
    check(len(commit)==40 and not set(commit)-set('abcdef0123456789'),'commit')
    git('merge-base','--is-ancestor',commit,rev())
    names='PLAN.md PROTOCOL.md fit183.py station183.py wire183.py score183.py study183.py test183.py'
    paths=[HERE/name for name in names.split()]+base.sources()
    paths+=[g.file(k) for k in base.QUAL+base.ALL]
    paths+=[file(k) for k in ['fit.json']+sum(GROUPS[:n],[])]
    for path in paths:
        check(not path.is_symlink() and git('rev-parse',commit+':'+str(path.relative_to(ROOT)))==
              git('hash-object',str(path)),path.name)
    for k in sum(GROUPS[n:],[])+KEYS+['result.json']:
        check(not git('ls-tree',commit,'--',str(file(k).relative_to(ROOT))),'premature '+k)


def new(index,items):
    body=encode({name:secrets.token_hex(32) for name in items.split()})
    save(KEYS[index],body)
    return sha(body)


def cues():
    k=meta('draw-key')
    x=np.vstack([base.quantize(base.rng(k['sphere']).normal(size=(128,16))),
                 base.image(k['stroke'])[:16].reshape(-1,16)])
    r=base.rng(k['radius'])
    idx=np.r_[64:128,192:256]
    scales=r.uniform(.55,.8,128)+.65*r.integers(2,size=128)
    x[idx]=np.rint(x[idx]*scales[:,None]).astype('<i4')
    full=np.vstack([x,np.roll(x,8,axis=1)])
    prior=np.vstack([base.frames(),base.cues()])
    check(len(np.unique(np.vstack([full,prior]),axis=0))==len(prior)+512,'overlap')
    return full


def late():
    k=meta('late-key')
    q=base.rng(k['query']).normal(size=(256,2,8))
    q[:,0]/=np.linalg.norm(q[:,0],axis=1,keepdims=True)
    q[:,1]-=q[:,0]*(q[:,0]*q[:,1]).sum(1,keepdims=True)
    q[:,1]/=np.linalg.norm(q[:,1],axis=1,keepdims=True)
    check(np.max(abs(q@q.transpose(0,2,1)-np.eye(2)))<1.e-12,'axes')
    u=base.rng(k['private']).normal(size=(32,2,4,16))
    return q,(u/np.linalg.norm(u,axis=-1,keepdims=True)).repeat(2,axis=2)


def pads(index,tag,n):
    return np.frombuffer(base.rng(meta(KEYS[index][:-5])[tag]).bytes(n*8192),'u1')


@lru_cache(None)
def frozen():
    p,w,report=fit()
    saved=meta('fit')
    check(all(report[k]==saved[k] for k in ('hashes','gains')),'fit')
    check(all(v['passed'] for v in g.meta('fit')['native'].values()),'native')
    return p,w


def sender():
    return dict(x=cues(),pads=pads(0,'pads',8),**frozen()[0])


def receiver(ideal):
    p,w=frozen()
    j=data('blind')['Acode'][:32]
    head=p['decoder']
    if ideal:
        j=np.pad((cues()[:256]/524288.).reshape(32,8,16),((0,0),(0,0),(0,16)))
        head=np.eye(33,16)
    return dict(j=j,private=late()[1],decoder=head,ideal=np.array(int(ideal)),
                pads=pads(1,'ideal' if ideal else 'relay',32),**w)


def inputs(role):
    if role=='blind':
        p=sender()
        check(meta('design')['key']==sha(file(KEYS[0]).read_bytes()) and
              meta('design')['packet']==sha(packet(**p)),'draw')
        return p,[]
    p=receiver(role=='ideal-relay')
    check(meta('late')['key']==sha(file(KEYS[1]).read_bytes()) and
          meta('late')[role]==sha(packet(**p)),'late')
    return p,[meta('design')['packet']]


def closed(role):
    return stage(role,*inputs(role))


def replay(seal):
    chain=[meta('design')['code'],meta('blind')['revision'],meta('late')['forecasts'],
           meta('relay')['revision'],meta('ideal-relay')['revision'],seal]
    for n,c in enumerate(chain):
        bind(c,n)
        if n:
            git('merge-base','--is-ancestor',chain[n-1],c)
    for k in KEYS:
        check(not git('log','--format=%H',seal,'--',str(file(k).relative_to(ROOT))),'key')
    jobs={role:closed(role) for role in ('blind','relay','ideal-relay')}
    owners=[e['owner'] for role in jobs for e in meta(role)['events']]
    check(len(set(owners))==72,'independent owners')
    x=cues()/524288.
    q,u=late()
    t=score183.transfer(x,q,data('blind'))
    r=score183.relay(x[:256],u,data('relay'),False)
    i=score183.relay(x[:256],u,data('ideal-relay'),True)
    gates={k:all(a[k] for a in t.values()) for k in ('calibrated','superior')}
    gates.update(dependent=all(a['dependent'] for a in r.values()),
                 advantage=all(a['advantage'] for a in r.values()),
                 ideal=all(a['dependent'] for a in i.values()))
    return dict(history=chain,wire=jobs,transfer=t,relay=r,ideal=i,gates=gates,
                hashes={k:sha(file(k).read_bytes()) for k in ['fit.json']+ALL[:-1]})


def main(role):
    if role=='draw':
        bind(rev(),0)
        check(np.__version__=='2.3.5' and not any(file(k).exists() for k in ALL),'spent')
        frozen()
        h=new(0,'sphere stroke radius pads')
        save('design.json',encode(dict(code=rev(),key=h,packet=sha(packet(**sender())))))
    elif role=='late':
        bind(rev(),2)
        closed('blind')
        h=new(1,'query private relay ideal')
        fields={r:sha(packet(**receiver(r!='relay'))) for r in ('relay','ideal-relay')}
        save('late.json',encode(dict(forecasts=rev(),key=h,**fields)))
    elif role in ('blind','relay','ideal-relay'):
        bind(rev(),{'blind':1,'relay':3,'ideal-relay':4}[role])
        launch(role,*inputs(role))
        print(closed(role))
    elif role in ('open','verify'):
        r=replay(rev() if role=='open' else meta('result')['history'][-1])
        if role=='open':
            save('result.json',encode(r))
        check(encode(r)==file('result.json').read_bytes(),'scores')
        print(r['wire'],r['gates'])
    else:
        raise ValueError(role)


if __name__=='__main__':
    main(*sys.argv[1:])
