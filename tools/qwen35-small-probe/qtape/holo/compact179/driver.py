"""Run one pinned role in a CatCAS transient unit. No access to key or gold."""
import io
import json
from pathlib import Path
import runpy
import sys
import time
from types import SimpleNamespace
from hashlib import sha256
import numpy as np

RIG = 'f602f69afd611738450d26254d24da93c85773053be676af6d950a304c03804c'
COMMISSION = 'd7a01766a22b0f18ae739982699f2438a9aae6de74e884cf8845f5f8bedc53db'
WITNESS = 'f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205'
FIT = '158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1'
FRAME = '925d774f7edf3f38d9447b4bede334e0814022579031b454b7d8f446ea01cecd'


def digest(data):
    return sha256(data).hexdigest()


def frozen(s):
    w,fit = s.driver.frozen(s.a,s.tr,s.t,s.e)
    s.api.need(s.a.PACKAGE==FIT and fit['count']==43952, 'receiver')
    s.driver.check_frozen(s.a,s.t,s.e,w,fit)
    return w,fit


def run(role, driver, algebra, transport, reader, packet, revision, block):
    path = Path('bin/g-certrig-'+RIG[:14])
    if path.is_symlink() or digest(path.read_bytes()) != RIG:
        raise ValueError('transport')
    rig166 = SimpleNamespace(**runpy.run_path(str(path)))
    s = rig166.context()
    api,rig = s.api,s.rig
    api.need(api.pin('g-decide',driver).resolve()==Path(__file__).resolve(),'script')
    e = api.load('g-algebra',algebra)
    sys.modules['engine'] = e
    loans = api.load('g-loans',transport)
    sys.modules['loans'] = loans
    f = api.load('g-feral',reader)
    check = e.check
    check(role in ('encode','read','pilot') and len(revision)==40,'role')
    info = dict(revision=revision,algebra=algebra,loans=transport,reader=reader,
                packet=packet,transport=RIG,firmware=s.p.ELF,commission=COMMISSION)
    if role!='encode':
        s.a.masked(['bin/g-batch-'+block[:14]])
        info['blocked'] = block
    prior = s.load('commission',COMMISSION)
    check(prior['controller']==RIG and prior['attached']==rig166.attach(s),'V16')
    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        if role=='encode':
            check(set(data)=={'x'} and block=='none','encoder')
            x = data['x']
            check(x.shape==(f.N,8,16) and x.dtype=='<i4','cues')
        else:
            check(set(data)=={'J','pads',*f.ALL},'reader inputs')
            messages,pads = data['J'],data['pads'].tobytes()
            bank = {k:data[k] for k in f.ALL}
            for v in bank.values():
                v.setflags(write=False)
            n = 1 if role=='pilot' else f.N
            check(messages.shape==(n,8,32) and len(pads)==(1+(n+7)//8)*8192,'shape')
    if role!='pilot':
        att = api.Attempt(rig,f.ID+'-'+role,driver)
    if role=='encode':
        project = api.load('g-motionrow',s.src.ROW)
        audit = api.load('g-recallaudit',s.src.REPLAY)
        params,meta = api.load('g-study',s.e.STUDY).parameters(api,s.e.CAL)
        check(meta['parameters']==FRAME,'projector')
        log = []
        rig.open_archive()
        sensor = rig.session.c.sensor
        with s.c.worker(api,rig,False,log) as step:
            anchors,ref = rig.session.pr.public()
            def reference():
                for i,row in enumerate(sensor(anchors[:4],'A')):
                    check(step(row[None])[1].tobytes()==ref[i,1].tobytes(),'reference')
            reference()
            hidden = np.stack([step(sensor(v[None],'A'))[1][0]
                               for v in np.ldexp(x.reshape(-1,16).astype(float),-19)])
            reference()
        archive = rig.close_archive()
        j = project.independent_rows(rig.session.w,s.e.center(hidden,params),params)
        alt,dense = audit.replay(hidden,params)
        err = rig.session.errors(j,dense)['max']
        check(s.c.digest(alt)==s.c.digest(j) and err<2e-5 and
              np.isfinite(j).all() and log[0]['steps']==8*f.N+8,'J')
        info.update(frame=FRAME,io=log,worker=s.c.WORKER,archive=archive,j_error=err,
                    hidden_sha=digest(hidden.tobytes()))
        arrays = dict(J=j.reshape(f.N,8,32))
    else:
        w,fit = frozen(s)
        witness = api.load('g-witness',WITNESS)
        events,seals,outputs,timing = [],[],[],[]
        hashes = {k:digest(v.tobytes()) for k,v in bank.items()}
        installed = []
        event,taps = rig166.launch(s,17918 if role=='pilot' else 17917,pads[:8192],16,
                                   f.install_jobs(bank,installed))
        check(len(taps)==240 and all(t[0]==255 and not t[2].any() for t in taps),'install')
        info.update(install=event)
        bank = f.install(installed,bank)
        pads = pads[8192:]
        def jobs(start,count):
            for i in range(start,start+count):
                parts = []
                def consume(part):
                    parts.append(part)
                    if len(parts)==2:
                        check(len(outputs)==i,'sequence')
                        j = f.join(parts)
                        tick = time.monotonic_ns()
                        z = s.d.predict(j,w)['residual']
                        directions,prob = f.read(j,z,bank)
                        timing.append(time.monotonic_ns()-tick)
                        record = dict(z=z,directions=directions,prob=prob,
                                      wire=np.frombuffer(sha256(j.tobytes()).digest(),'u1'))
                        seals.append(loans.seal(record))
                        outputs.append(record)
                        print('sealed-live',i,seals[-1],flush=True)
                        check(j.tobytes()==messages[i].tobytes(),'lossless')
                for chunk in f.split(messages[i]):
                    yield f.lease(chunk,consume)
        for start in range(0,n,8):
            b,count = start//8,min(8,n-start)
            seed = 17900 if role=='pilot' else 17901+b
            ev,taps = rig166.launch(s,seed,pads[b*8192:(b+1)*8192],2*count,jobs(start,count))
            check(len(taps)==30*count and all(t[0]==255 and not t[2].any() for t in taps)
                  and not any(t[3].any() for t in taps[2::3]),'read route')
            events.append(ev)
        check(len(outputs)==n and [loans.seal(o) for o in outputs]==seals,'seal')
        arrays = {k:np.stack([v[k] for v in outputs]) for k in outputs[0]}
        ref = witness.reference(messages.reshape(-1,32),w)
        err = float(np.max(abs(ref['residual']-arrays['z'].reshape(-1,16))))
        check(err<1e-11 and all(digest(bank[k].tobytes())==h for k,h in hashes.items()),'witness')
        s.driver.check_frozen(s.a,s.t,s.e,w,fit)
        info.update(receiver=FIT,decoder=s.a.DECODER,arrays=s.a.hashes(w),decoder_error=err,
                    events=events,seals=seals,bank=hashes,timing=timing)
        if role=='pilot':
            print('PILOT OK',seals[0],events[0]['receipt'],flush=True)
            return
    buf = io.BytesIO()
    np.savez(buf,**arrays)
    raw = buf.getvalue()
    out = Path('relay')/(f.ID+'-'+role+'.npz')
    rig.svc['durable_write'](out,raw)
    check(out.read_bytes()==raw,'publication')
    att.finish(**info,arrays_sha=digest(raw))


if __name__=='__main__':
    run(*sys.argv[1:])
