"""One-draw custodian. Never uploaded to CatCAS. Actions are explicit and exclusive."""
import sys
import secrets
import numpy as np
from functools import lru_cache
from station_launch import HERE,H,ROOT,git,rev,sha,file,check,encode,save,packet,run
import geometry182 as g
from geometry182 import data,meta
import pilot
import audit182 as audit
import score182 as evaluate
from calibration import frames,quantize,image

QUAL=[k+'.'+e for k in ('cal','pilot','pairs','dry') for e in ('json','npz')]+['fit.json']
D=['design.json']
F=['blind.json','blind.npz']
L=['late.json']
R=['relay.json','relay.npz']
K=['draw-key.json','late-key.json']
ALL=D+F+L+R+K+['result.json']


def sources():
    names='PLAN.md NATIVE.md PROTOCOL.md station_launch.py station.py calibration.py native.py qualify.py geometry182.py experiment.py pilot.py rehearsal.py audit182.py score182.py blind182.py'
    paths=[HERE/n for n in names.split()]
    return paths+[H/n for n in ('decision/study.py','decision/engine.py','decision/launch.py',
                   'decision/loans.py','qual181/capture.py','compact179/compact.py',
                   'certified/checkwire.py','certified/rig166.py','certified/port.py',
                   'guarded/study.py','jspace/capture.py','jspace/neural.py','guarded/mpnet.py')]


def bind(commit,yes):
    check(len(commit)==40 and not set(commit)-set('abcdef0123456789'),'revision')
    git('merge-base','--is-ancestor',commit,rev())
    paths=sources()+[file(k) for k in QUAL+yes]
    for path in paths:
        check(not path.is_symlink() and git('rev-parse',commit+':'+str(path.relative_to(ROOT)))==
              git('hash-object',str(path)),path.name)
    for key in set(ALL)-set(yes):
        check(not git('ls-tree',commit,'--',str(file(key).relative_to(ROOT))),'premature '+key)


def rng(v):
    return np.random.default_rng(int(v,16))


def cues():
    keys=meta('draw-key')
    sphere=quantize(rng(keys['sphere']).normal(size=(128,16)))
    x=np.vstack([sphere,image(keys['stroke'])[:16].reshape(-1,16)])
    full=np.vstack([x,np.roll(x,8,axis=1)])
    check(len(np.unique(np.vstack([full,frames()]),axis=0))==2560,'overlap')
    return full


def questions():
    keys=meta('late-key')
    q=rng(keys['query']).normal(size=(256,2,8))
    q[:,0]/=np.linalg.norm(q[:,0],axis=1,keepdims=True)
    q[:,1]-=q[:,0]*(q[:,0]*q[:,1]).sum(1,keepdims=True)
    q[:,1]/=np.linalg.norm(q[:,1],axis=1,keepdims=True)
    check(np.max(abs(q@q.transpose(0,2,1)-np.eye(2)))<1e-12,'orthogonal')
    u=rng(keys['private']).normal(size=(32,2,4,16))
    return q,(u/np.linalg.norm(u,axis=-1,keepdims=True)).repeat(2,axis=2)


@lru_cache(None)
def frozen():
    ps,w,r=g.fit()
    check(encode(r)==file('fit.json').read_bytes(),'fit digest')
    return ps,w,r


def pads(k,n):
    return np.frombuffer(rng(meta(k)['pads']).bytes(n*8192),'u1')


def sender():
    return dict(x=cues(),pads=pads('draw-key',8),**frozen()[0])


def receiver():
    ps,w,_=frozen()
    return dict(j=data('blind')['message'][:32],private=questions()[1],decoder=ps['N32decoder'],
                pads=pads('late-key',32),**w)


def key(index,fields):
    payload=encode({k:secrets.token_hex(32) for k in fields})
    save(K[index],payload)
    return sha(payload)


def check_draw(commit):
    d=meta('design')
    bind(d['code'],[])
    bind(commit,D)
    p=sender()
    check(d['key']==sha(file(K[0]).read_bytes()) and d['packet']==sha(packet(**p)),'draw')
    return p


def check_late(commit):
    d=meta('late')
    bind(d['forecasts'],D+F)
    bind(commit,D+F+L)
    p=receiver()
    check(d['key']==sha(file(K[1]).read_bytes()) and d['packet']==sha(packet(**p)),'late')
    return p,[meta('design')['packet']]


def check_sender():
    return audit.stage('blind',check_draw(meta('blind')['revision']),[])


def replay(seal):
    bind(seal,D+F+L+R)
    a=check_sender()
    b=audit.stage('relay',*check_late(meta('relay')['revision']))
    x=cues()/524288.
    q,u=questions()
    r=frozen()[2]
    t=evaluate.transfer(x,data('blind'),q,r)
    c=evaluate.chain(x[:256],data('relay'),u,all(v['passed'] for v in r['native'].values()))
    return dict(seal=seal,sender=a,relay=b,transfer=t,chain=c,
        intervention=all(v['intervention'] for v in t['cases'].values()),
        width=all(v['width'] for v in t['cases'].values()),
        dependent=all(v['dependent'] for v in c.values()),
        advantage=all(v['beats_math'] and v['dependent'] for v in c.values()),
        hashes={k:sha(file(k).read_bytes()) for k in QUAL+ALL[:-1]})


def main(role):
    if role=='draw':
        bind(rev(),[])
        check(np.__version__=='2.3.5' and not any(file(k).exists() for k in ALL),'spent')
        frozen()
        check(all(v['passed'] for v in meta('fit')['native'].values()),'qualification')
        check(data('dry')['message'].shape==(8,8,32),'rehearsal')
        h=key(0,['sphere','stroke','pads'])
        save(D[0],encode(dict(code=rev(),key=h,packet=sha(packet(**sender())))))
    elif role=='blind':
        run('blind',packet(**check_draw(rev())),pilot.modules())
        print(check_sender())
    elif role=='late':
        bind(rev(),D+F)
        check_sender()
        h=key(1,['query','private','pads'])
        save(L[0],encode(dict(forecasts=rev(),key=h,packet=sha(packet(**receiver())))))
    elif role=='relay':
        p,deny=check_late(rev())
        run('relay',packet(**p),pilot.modules(),deny)
        print(audit.stage('relay',p,deny))
    elif role in ('open','verify'):
        if role=='open':
            check(not file('result.json').exists(),'opened')
            r=replay(rev())
            save('result.json',encode(r))
        else:
            r=replay(meta('result')['seal'])
            check(file('result.json').read_bytes()==encode(r),'result')
        print({k:r[k] for k in ('seal','sender','relay','intervention','width','dependent','advantage')})
    else:
        raise ValueError(role)


if __name__=='__main__':
    main(*sys.argv[1:])
