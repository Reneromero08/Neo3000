"""Two single-use CatCAS roles. OP166 ABI, frozen four-block Qwen, frozen J heads."""
from hashlib import sha256
import io
import json
import os
import time
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

ID='neo-infinity-frames-174'
RIG='f602f69afd611738450d26254d24da93c85773053be676af6d950a304c03804c'
SCHEDULE='9ee78f20b2fae2078b55e0cff31d5efd5ef3f9bd28154e45890b8231afa94803'
FIT='relay/neo-janchors-20261215-fit.npz'
MP='bin/g-mpnet-78c0197b6159d9'


def check(ok,label):
    if not ok:
        raise ValueError(label)


def digest(r):
    return sha256(r).hexdigest()


def masks(role,p):
    common=[MP,'relay/neo-janchors-20261215.npz','relay/neo-jdonor-20261215-pairs.npz',
            'relay/neo-jdonor-20261215-controls.npz','relay/neo-jdonor-20261215-map.npz']
    if role=='live':
        return common+[FIT]
    check(role=='read','role')
    return common+['models','relay/neo-guarded-j-20261215-parameters.npz',
                   'bin/g-f174src-'+p['source'][:14],'bin/g-f174pad-'+p['pads'][:14],
                   *['relay/'+ID+'-'+t for t in ['live.json','taps.npz','trace.npz']]]


def cpu_stat(rig):
    return int(dict(v.split() for v in (rig.cg/'cpu.stat').read_text().splitlines())['usage_usec'])


def usage(rig,start):
    dt=time.monotonic()-start[0]
    total=(cpu_stat(rig)-start[1])*1.e-6
    return dict(cpus=sorted(os.sched_getaffinity(0)),elapsed=dt,cpu_seconds=total,cores=total/dt)


def save(rig,tag,**cols):
    check(all(np.isfinite(v).all() for v in cols.values()),'finite archive')
    h=io.BytesIO()
    np.savez_compressed(h,**cols)
    raw=h.getvalue()
    path=Path('relay')/(ID+'-'+tag+'.npz')
    rig.svc['durable_write'](path,raw)
    check(not path.is_symlink() and path.read_bytes()==raw,'verification')
    return digest(raw)


def combine(a):
    pairs=a.reshape(256,2,16)
    first=pairs[:,0]
    second=pairs[:,1,::-1]
    mean=.5*(first+second)
    return np.stack((first,second,mean,mean[:,::-1]),1)


def receive(s,ops,plan,tag,fields):
    a,t,e=s.a,s.t,s.e
    pkt=json.loads(s.api.pin('g-f174pair',tag).read_bytes())
    check(set(pkt)=={'id','live_seal','design','input'} and pkt['id']==ID
          and pkt['design']==fields['design'],'wire binding')
    raw=s.api.pin('g-f174in',pkt['input']).read_bytes()
    messages=np.frombuffer(raw,'<f8').reshape(512,32)
    check(np.isfinite(messages).all(),'message')
    w,fit=s.driver.frozen(a,s.tr,t,e)
    check(a.PACKAGE==plan['receiver'] and fit['count']==43952,'weights')
    s.driver.check_frozen(a,t,e,w,fit)
    oracle=s.api.load('g-witness',ops.WITNESS)
    att=s.api.Attempt(s.rig,ID+'-read',fields['driver'])
    y=s.d.predict(messages,w)
    reverse=s.d.predict(messages[::-1],w)
    other=oracle.reference(messages,w)
    data,err={},{}
    for name in ('residual','linear'):
        output=combine(y[name])
        err[name]=float(abs(other[name]-y[name]).max())
        check(err[name]<1.e-11 and np.array_equal(y[name],reverse[name][::-1]),'orientation')
        data[name]=output
    s.driver.check_frozen(a,t,e,w,fit)
    att.finish(**fields,packet=tag,wire=pkt['input'],rows=512,fit=a.FIT,receiver=a.PACKAGE,
               count=fit['count'],arrays=a.hashes(w),decoder=a.DECODER,witness=ops.WITNESS,reverse=True,
               errors=err,hashes=a.hashes(data),predictions=save(s.rig,'predictions',**data))


def live(s,transport,ops,plan,fields):
    api,rig,p,c=s.api,s.rig,s.p,s.c
    prior=s.load('commission',ops.COMMISSION)
    check(prior['controller']==RIG and prior['wirecode']==transport.WIRE and
          [item['receipt']['error'] for item in prior['events']]==[0,11,2,8] and
          transport.attach(s)==prior['attached'] and p.ELF==plan['kernel'],'commission')
    rows=p.split(api.pin('g-f174src',plan['source']).read_bytes())
    pads=api.pin('g-f174pad',plan['pads']).read_bytes()
    check(len(rows)==32 and len(pads)==65536 and all(np.array_equal(np.sort(z[2]),np.arange(32))
                                                   for z in rows),'operands')
    project=api.load('g-motionrow',s.src.ROW)
    other=api.load('g-recallaudit',s.src.REPLAY)
    params,info=api.load('g-study',s.e.STUDY).parameters(api,s.e.CAL)
    check(info['parameters']==plan['frame'],'projector')
    att=api.Attempt(rig,ID+'-live',fields['driver'])
    start=time.monotonic(),cpu_stat(rig)
    rig.open_archive()
    log,samples=[],[]
    sensor=rig.session.c.sensor
    with c.worker(api,rig,False,log) as step:
        anchors,ref=rig.session.pr.public()
        def reference():
            for i,row in enumerate(sensor(anchors[:4],'A')):
                check(step(row[None])[1].tobytes()==ref[i,1].tobytes(),'reference')
        def encode(x):
            check(x.dtype=='<i4' and x.shape[1:]==(16,),'pixel type')
            v=np.ldexp(x.astype(float),-24)
            h=np.stack([step(sensor(u[None],'A'))[1][0] for u in v])
            j=project.independent_rows(rig.session.w,s.e.center(h,params),params)
            check(np.isfinite(j).all(),'projection')
            samples.append((x,h,j))
            return j
        def launch(seed,pad,requests):
            return transport.launch(s,seed,pad,8,requests)
        reference()
        events,taps=ops.blocks(rows,pads,p,encode,launch)
        reference()
    archive=rig.close_archive()
    x,h,j=[np.concatenate(v) for v in zip(*samples,strict=True)]
    alt,dense=other.replay(h,params)
    errors=rig.session.errors(j,dense)
    check(c.digest(alt)==c.digest(j) and errors['max']<2.e-5 and
          log[0]['steps']==len(x)+8 and len(x)<=7168,'independent projection')
    xs,first,idx=np.unique(x,axis=0,return_index=True,return_inverse=True)
    idx=idx.ravel()
    check(all(c.digest(v[first][idx])==c.digest(v) for v in (x,h,j)),'determinism')
    att.finish(**fields,usage=usage(rig,start),events=events,attached=prior['attached'],commission=ops.COMMISSION,
               worker=c.WORKER,projector=s.src.ROW,oracle=s.src.REPLAY,calibration=s.e.CAL,
               frame=info['parameters'],source=plan['source'],owners=plan['pads'],
               io=log,archive=archive,errors=errors,inputs=c.digest(x),hidden=c.digest(h),
               projected=c.digest(j),trace=save(rig,'trace',x=xs,h=h[first],j=j[first],back=idx.astype('<i4')),
               taps=save(rig,'taps',**taps))


def main(role,driver,design,revision,*extra):
    check(len(revision)==40 and all(k in '0123456789abcdef' for k in revision),'commit')
    check((role=='live' and not extra) or (role=='read' and len(extra)==1),'role arguments')
    path=Path('bin')/('g-certrig-'+RIG[:14])
    check(not path.is_symlink() and digest(path.read_bytes())==RIG,'transport')
    transport=SimpleNamespace(**runpy.run_path(str(path)))
    s=transport.context()
    check(s.api.pin('g-f174',driver).resolve()==Path(__file__).resolve(),'driver')
    ops=s.api.load('g-ncross',SCHEDULE)
    plan=json.loads(s.api.pin('g-f174plan',design).read_bytes())
    check(plan['id']==ID and plan['driver']==driver and plan['schedule']==SCHEDULE
          and plan['receiver']==s.a.PACKAGE and plan['commission']==ops.COMMISSION,'design')
    blocked=masks(role,plan)
    s.a.masked(blocked)
    fields=dict(driver=driver,design=design,masked=blocked,transport=RIG,schedule=SCHEDULE)
    fields['design_commit' if role=='live' else 'pair_commit']=revision
    if role=='live':
        live(s,transport,ops,plan,fields)
    else:
        receive(s,ops,plan,extra[0],fields)


if __name__=='__main__':
    main(*sys.argv[1:])
