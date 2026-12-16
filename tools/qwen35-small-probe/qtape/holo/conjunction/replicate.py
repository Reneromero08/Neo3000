"""Local custody and exact-law adjudication for the prospective half-turn test."""
import io
import json
from math import comb
from pathlib import Path
import secrets
import sys

import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'paired')]
import transfer as tr
import analyse
from analyse import c
from custody import check,sha
import frames

NAME=tr.ID
SOURCE='916964883a07a51bc867b34c35664ef1a22b121d4bf4e453e012c3c456abe5e0'
FILES=[HERE/n for n in ('replicate.py','transfer.py','frames.py','REPLICATION.md','test_replication.py')]
FILES += [HERE.parent/'horizon'/'cones.py',c.HERE/'analyse.py',c.HERE/'catcas.py',c.HERE/'custody.py',
          c.LAB/'neo-infinity-frames-173.json']
PHASES=[['design.json','owners.bin'],['live.json','trace.npz','taps.npz'],['pair.json'],
        ['read.json','predictions.npz'],['seeds.json','opening.json']]


def path(k):
    return c.LAB/(NAME+'-'+k)


def record(tag):
    return json.loads(c.data(path(tag+'.json')))


def save(tag,obj):
    c.publish(path(tag+'.json'),(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())


def bank(tag,pin):
    raw=c.data(path(tag+'.npz'))
    check(sha(raw)==pin,'digest '+tag)
    with np.load(io.BytesIO(raw),allow_pickle=False) as f:
        result={n:f[n] for n in f}
    check(all(np.isfinite(v).all() for v in result.values()),'finite '+tag)
    return result


def check_code(rev):
    c.pinned(rev,FILES+c.PREVIOUS)
    c.pinned(c.BASE,c.PREVIOUS)
    check(sha(c.data(FILES[-1]))==SOURCE and sha(c.data(c.HERE/'catcas.py'))==tr.SCHEDULE
          and c.runner.RIG==tr.RIG,'lineage')


def absent(rev,tags):
    files=[str(path(k).relative_to(c.ROOT)) for k in tags]
    if files:
        check(not c.git('ls-tree','--name-only',rev,'--',*files),'premature disclosure')


def stage(rev,n):
    design=record('design')
    root=design['code']
    check_code(root)
    absent(root,sum(PHASES,[]))
    c.git('merge-base','--is-ancestor',root,rev)
    c.pinned(rev,[path(k) for k in sum(PHASES[:n],[])])
    absent(rev,sum(PHASES[n:],[]))
    if n>=2:
        c.pinned(record('live')['design_commit'],[path(k) for k in PHASES[0]])
        absent(record('live')['design_commit'],sum(PHASES[1:],[]))
        c.git('merge-base','--is-ancestor',record('live')['design_commit'],rev)
    if n>=3:
        previous=record('pair')['live_seal']
        c.git('merge-base','--is-ancestor',previous,rev)
        c.pinned(previous,[path(k) for k in sum(PHASES[:2],[])])
        absent(previous,sum(PHASES[2:],[]))
    if n>=4:
        previous=record('read')['pair_commit']
        c.git('merge-base','--is-ancestor',previous,rev)
        c.pinned(previous,[path(k) for k in sum(PHASES[:3],[])])
        absent(previous,sum(PHASES[3:],[]))


def source(key):
    check(len(key)==32,'key')
    return c.d.sample(bytes.fromhex(sha(b'NEO-174-frame-source\x00'+key)))


def plan(rev,keys,raw,pads):
    old=c.read('design.json')
    check(set(keys)=={'scene','probe','shuffle'} and len(set(keys.values()))==3 and
          all(len(k)==32 for k in keys.values()) and len(pads)==65536 and
          len(set(pads[i:i+8192] for i in range(0,len(pads),8192)))==8,'draw')
    return dict(id=NAME,code=rev,driver=sha(c.data(HERE/'transfer.py')),source=sha(raw),pads=sha(pads),
                commitments={k:sha(v) for k,v in keys.items()},receiver=old['receiver'],kernel=c.p.ELF,
                frame=old['frame'],schedule=tr.SCHEDULE,commission=c.runner.COMMISSION,prior=SOURCE,
                files={f.name:sha(c.data(f)) for f in FILES},numpy=np.__version__,scenes=32)


def draw():
    rev=c.head()
    check_code(rev)
    absent(rev,sum(PHASES,[]))
    check(not any(path(k).exists() for k in sum(PHASES,[])),'spent')
    # These exact bytes are the final durable local seed record. They stay out of
    # Git and off the remote host until both predictions and code are sealed.
    keys={k:secrets.token_bytes(32) for k in ('scene','probe','shuffle')}
    pads=secrets.token_bytes(65536)
    raw,_=source(keys['scene'])
    save('seeds',{k:v.hex() for k,v in keys.items()})
    c.publish(path('owners.bin'),pads)
    save('design',plan(rev,keys,raw,pads))


def key(tag):
    v=bytes.fromhex(record('seeds')[tag])
    check(sha(v)==record('design')['commitments'][tag],'commitment')
    return v


def operands():
    v,_=source(key('scene'))
    check(sha(v)==record('design')['source'],'source')
    return v


def verify_role(role):
    r=record(role)
    design=record('design')
    check(r['id']==NAME+'-'+role and r['driver']==r['controller']==design['driver']
          and r['design']==sha(c.data(path('design.json'))) and r['transport']==tr.RIG
          and r['schedule']==tr.SCHEDULE and r['masked']==tr.masks(role,design),'role')
    z=r['resources']
    check(z['boots']==(18 if role=='live' else 0) and z['minimum_available']>6<<30 and
          0<z['peak']<z['high_bytes']==6<<30 and z['max_bytes']==8<<30 and
          z['oom']==z['swap']==0 and all(int(z['memory_events'][k])==0
          for k in ('high','max','oom','oom_kill')),'resource gate')
    return r


def sender(raw):
    r=verify_role('live')
    old=c.read('live.json')
    pads=c.data(path('owners.bin'))
    design=record('design')
    check(all(r[k]==old[k] for k in ('attached','worker','projector','oracle','calibration',
          'frame','archive','commission','guest')) and r['source']==design['source']==sha(raw)
          and r['owners']==design['pads']==sha(pads) and r['errors']['max']<2.e-5,'lineage')
    trace,taps=(bank(k,r[k]) for k in ('trace','taps'))
    idx=trace['back']
    m=len(trace['x'])
    n=len(idx)
    check(set(trace)=={'x','h','j','back'} and n<=7168 and idx.dtype=='<i4' and idx.shape==(n,)
          and np.array_equal(np.unique(idx),np.arange(m)) and len(np.unique(trace['x'],axis=0))==m
          and r['io']==[dict(mode='holo',cells=262144,reads=23464,sent=1537627008,steps=n+8)],'Qwen')
    for k,tag,w,dtype in [('x','inputs',16,'<i4'),('h','hidden',1024,'<f4'),('j','projected',32,'<f8')]:
        v=trace[k]
        check(v.shape==(m,w) and v.dtype==dtype and sha(v[idx].tobytes())==r[tag],tag)
    end=taps['terminal']
    check(end.shape==(192,8,32) and end.dtype=='<f8','terminal')
    t,traffic=c.replay(raw,pads,r['events'],trace,taps)
    return t,end,trace,traffic


def grid(t,end,shuffle):
    ok=t['status'][2::3].reshape(32,6,8)[:,2:4]==0
    q=t['reply'][2::3].reshape(32,6,8,16)[:,2:4]
    j=end.reshape(32,6,8,32)[:,2:4]
    check(np.array_equal(ok[:,0],ok[:,1]) and np.array_equal(q[:,0],frames.flip(q[:,1]))
          and not j[~ok].any() and not q[~ok].any() and np.all((j[ok]!=0).any(1)),'Q24 pair')
    ix=np.random.default_rng(int.from_bytes(shuffle,'little')).permutation(256)
    wire=j.transpose(0,2,1,3).reshape(256,2,32)[ix].astype('<f8').tobytes()
    return wire,ix,ok[:,0]


def binding(seal,wire):
    return dict(id=NAME,live_seal=seal,design=sha(c.data(path('design.json'))),input=sha(wire))


def packet():
    return grid(*sender(operands())[:2],key('shuffle'))[0]


def prediction():
    r=verify_role('read')
    old=c.read('direct.json')
    check(r['wire']==record('pair')['input'] and r['packet']==sha(c.data(path('pair.json')))
          and r['rows']==512 and r['count']==43952 and r['receiver']==old['package']
          and r['witness']==old['reference']==c.runner.WITNESS and r['reverse']
          and all(r[k]==old[k] for k in ('fit','arrays','decoder','guest'))
          and set(r['errors'])=={'linear','residual'} and max(r['errors'].values())<1.e-11,'receiver')
    out=bank('predictions',r['predictions'])
    check(set(out)=={'linear','residual'} and {k:sha(v.tobytes()) for k,v in out.items()}==r['hashes'],
          'output digests')
    for v in out.values():
        check(v.shape==(256,4,16) and v.dtype=='<f8' and np.array_equal(.5*(v[:,0]+v[:,1]),v[:,2])
              and np.array_equal(v[:,2,::-1],v[:,3]),'registration')
    return out


def verify_draw():
    keys={k:key(k) for k in ('scene','shuffle','probe')}
    raw,labels=source(keys['scene'])
    check(plan(record('design')['code'],keys,raw,c.data(path('owners.bin')))==record('design'),'design')
    return raw,labels


def open_record():
    rev=c.head()
    stage(rev,4)
    verify_draw()
    check(binding(record('pair')['live_seal'],packet())==record('pair'),'sealed wire')
    prediction()
    save('opening',dict(seal=rev,seeds=sha(c.data(path('seeds.json')))))


def probes():
    o=record('opening')
    stage(o['seal'],4)
    c.pinned(c.head(),[path(n) for n in PHASES[4]])
    check(o['seeds']==sha(c.data(path('seeds.json'))),'seeds')
    rng=np.random.default_rng(int.from_bytes(key('probe'),'little'))
    v=rng.standard_normal((32,8,64,16))
    return v/np.linalg.norm(v,axis=-1,keepdims=True)


def stats(v,ix):
    check(v.shape[:2]==(32,8) and np.isfinite(v).all(),'scenes')
    a=v.reshape(32,-1).mean(1)
    return dict(n=int(v.size),points=float(v.sum()),mean=float(a.mean()),
                ci95=np.quantile(a[ix].mean(1),[.025,.975]).tolist())


def contrast(d,ix):
    by=d.reshape(32,-1).mean(1)
    n=int(np.count_nonzero(by))
    wins=int((by>0).sum())
    p=sum(comb(n,k) for k in range(wins,n+1))/2**n
    return dict(**stats(d,ix),win=wins,loss=n-wins,tie=32-n,p=p)


def empirical(x,y,q,mask):
    tx=np.einsum('...di,...i->...d',q,x)
    ty=np.einsum('...di,...i->...d',q,y)
    ties=(tx==0)|(abs(ty)<=1.e-8)
    credit=np.where(ties,.5,(ty>0)==(tx>0))*mask[...,None]
    return credit,dict(truth=int((tx==0).sum()),answered_ties=int((ties&mask[...,None]).sum()))


def compare(x,ok,head,raw,q,ix):
    a,b,v,rev=head.transpose(2,0,1,3)
    check(np.array_equal(rev,frames.flip(v)) and np.array_equal(v,.5*(a+b)),'alignment')
    other=np.roll(b,-1,axis=1)
    common=ok&np.roll(ok,-1,axis=1)
    variants=dict(first=a,second=b,mean=v,misregistered=.5*(a+frames.flip(b)),next=.5*(a+other),
                  raw=raw,matched=raw,zero=np.zeros_like(x))
    laws,late,risk,ties={},{},{},{}
    for k,z in variants.items():
        valid={'raw':np.ones_like(ok),'next':common}.get(k,ok)
        laws[k]=frames.law(x,z,valid)
        late[k],ties[k]=empirical(x,z,q,valid)
        risk[k]=frames.energy(x,z,valid) if valid.any() else None
    gains=dict(first=.04,second=.04,misregistered=.08,next=.08)
    def panel(vals):
        est={k:stats(w,ix) for k,w in vals.items()}
        effects={k:contrast(vals['mean']-vals[k],ix) for k in gains}
        z=(vals['mean']-vals['next']).reshape(32,8,-1).mean(-1)*common
        n=common.sum(1)
        take=n[ix].sum(1)
        diff=z.sum(1)[ix].sum(1)
        both=dict(n=int(n.sum()),mean=float(z.sum()/n.sum()) if n.sum() else None,
                  ci95=np.quantile(diff/take,[.025,.975]).tolist() if take.min()>0 else None)
        return dict(scores=est,gains=effects,next_shared=both)
    law=panel(laws)
    mean=law['scores']['mean']
    gates=dict(coverage=bool(ok.mean()>=.90),level=mean['mean']>=.75,lower=mean['ci95'][0]>.70)
    for k,min_gain in gains.items():
        e=law['gains'][k]
        gates[k]=e['mean']>=min_gain and e['ci95'][0]>0 and e['p']<.0125
    improvement=frames.exact_identity(x,a,b,ok) if ok.any() else None
    if ok.any():
        check(abs(.5*(risk['first']['both']+risk['second']['both'])-risk['mean']['both']
                  -improvement)<1.e-13,'MSE rounding')
    delta=x-frames.flip(x)
    order=c.legacy.pair(a,frames.flip(b),delta,ok,ok)['both']
    sym=c.legacy.pair(v,rev,delta,ok,ok)['both']
    odd=c.legacy.pair(.5*(a-frames.flip(a)),.5*(frames.flip(b)-b),delta,ok,ok)['both']
    check(order==odd,'even component')
    return dict(gates=gates,law=law,late=panel(late),ties=ties,energy=risk,quadratic_gain=improvement,
                original_order=order,registered_order=sym,odd_only_order=odd)


def adjudicate():
    frames.cones.selfcheck()
    q=probes()
    raw,labels=verify_draw()
    t,end,trace,traffic=sender(raw)
    wire,ix,ok=grid(t,end,key('shuffle'))
    check(binding(record('pair')['live_seal'],wire)==record('pair'),'message')
    banked=prediction()
    report,target,compact,_=analyse.physical(c.p.split(raw),labels,t,end,trace)
    x=target[:,2]
    check(np.array_equal(x,frames.flip(target[:,3])) and report['words']==73728,'geometry')
    indices=np.random.default_rng(174019).integers(32,size=(50000,32))
    heads={k:compare(x,ok,y[np.argsort(ix)].reshape(32,8,4,16),compact[:,2],q,indices)
           for k,y in banked.items()}
    check(heads['linear']['law']['scores']['raw']==heads['residual']['law']['scores']['raw'],'control')
    r=record('live')
    files={n:dict(bytes=path(n).stat().st_size,sha=sha(c.data(path(n)))) for n in sum(PHASES,[])}
    check(r['usage']['cpus']==list(range(6)) and 0<r['usage']['cores']<6.1,'cpu set')
    valid=all(report['gates'].values()) and all(heads['residual']['gates'].values())
    return dict(id=NAME,opening=record('opening')['seal'],files=files,completed=int(ok.sum()),
                evidence_bytes=sum(v['bytes'] for v in files.values()),probe_hash=sha(q.tobytes()),
                packet_bytes=len(wire),serial=traffic,physical=report,io=r['io'],usage=r['usage'],
                resources={k:record(k)['resources'] for k in ('live','read')},
                heads=heads,verdict='accept' if valid else 'reject')


def run(cmd):
    if cmd=='draw':
        draw()
    elif cmd=='emit-source':
        stage(c.head(),1)
        sys.stdout.buffer.write(operands())
    elif cmd=='pair':
        stage(c.head(),2)
        save('pair',binding(c.head(),packet()))
    elif cmd=='emit-pair':
        stage(c.head(),3)
        v=packet()
        check(record('pair')==binding(record('pair')['live_seal'],v),'wire')
        sys.stdout.buffer.write(v)
    elif cmd=='open':
        open_record()
    elif cmd=='analyse':
        obj=adjudicate()
        if path('results.json').exists():
            check(obj==record('results'),'replay')
        else:
            save('results',obj)
        print(obj['verdict'],obj['completed'],obj['heads']['residual']['gates'])
    else:
        raise ValueError('command')


if __name__=='__main__':
    run(*sys.argv[1:])
