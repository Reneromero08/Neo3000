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


def run(role, driver, algebra, transport, reader, packet, revision):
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
    check(role in ('pilot','first','paid') and len(revision)==40, 'role')
    prior = s.load('commission',COMMISSION)
    check(prior['controller']==RIG and prior['attached']==rig166.attach(s), 'V16')
    if role=='pilot':
        frozen(s)
        x = np.eye(8,16,dtype='<i4')*524288
        seen = []
        def probe(cue):
            seen.append(cue)
            return np.stack([-cue,cue,-cue,cue])
        event,rows = rig166.launch(s,17700,bytes([37])*8192,2,
                                   [f.lease(x,probe,lambda a:seen.append(a.copy())),
                                    loans.job(-x,lambda a:seen.append(a.copy()))])
        check(len(seen)==3 and np.array_equal(seen[0],x) and np.array_equal(seen[1],[-x,x,-x,x]) and np.array_equal(seen[2],-x) and not any(t[2].any() for t in rows),'pilot')
        print('PILOT OK',event['receipt'],flush=True)
        return

    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        check(set(data)==({'x','pads','cal'} if role=='first' else
                          {'reports','pads','first','seals'}),'envelope')
        pads = data['pads'].tobytes()
        if role=='first':
            x = data['x']
            bank = json.loads(data['cal'].tobytes())
            check(x.shape==(f.N,8,16) and x.dtype=='<i4','cue')
            w,fit = frozen(s)
            witness = api.load('g-witness',WITNESS)
            project = api.load('g-motionrow',s.src.ROW)
            audit = api.load('g-recallaudit',s.src.REPLAY)
            params,info = api.load('g-study',s.e.STUDY).parameters(api,s.e.CAL)
            check(info['parameters']==FRAME,'projector')
        else:
            reports = data['reports']
            check(reports.shape==(f.N,8,2,2),'paid')
            first = Path('relay')/(f.ID+'-first.npz')
            check(not first.is_symlink() and digest(first.read_bytes())==str(data['first']),'link')
            with np.load(first,allow_pickle=False) as prev:
                retained = {k:prev[k] for k in prev.files}
            for i,h in enumerate(data['seals']):
                check(loans.seal({k:v[i] for k,v in retained.items()})==h,'before')
    check(len(pads)==f.N//8*8192,'owners')
    start = time.monotonic()
    att = api.Attempt(rig,f.ID+'-'+role,driver)
    events,outputs,seals,times = [],[],[],[]
    info = dict(revision=revision,reader=reader,algebra=algebra,loans=transport,packet=packet,
                transport=RIG,firmware=s.p.ELF,commission=COMMISSION)
    def sweep(compute,select=None):
        def jobs(start_index):
            for i in range(start_index,start_index+8):
                operand = x[i] if role=='first' else loans.pack(reports[i])
                def seal(value, idx=i):
                    check(len(outputs)==idx,'duplicate or missing callback')
                    begin = time.monotonic_ns()
                    record = compute(idx,value)
                    seals.append(loans.seal(record))
                    outputs.append(record)
                    times.append(time.monotonic_ns()-begin)
                    print('sealed-live',idx,seals[-1],flush=True)
                if select is None:
                    yield loans.job(operand,seal)
                else:
                    yield f.lease(operand,select,seal)
        for b in range(f.N//8):
            seed = (17701 if role=='first' else 17721)+b
            event,rows = rig166.launch(s,seed,pads[b*8192:(b+1)*8192],8,jobs(8*b))
            check(len(rows)==(120 if select else 24) and all(t[0]==255 and not t[2].any() for t in rows)
                  and not any(t[3].any() for t in rows[2::3]), 'route')
            events.append(event)
    if role=='first':
        log,encoder_ns,reader_ns,direct_ns = [],[],[],[]
        rig.open_archive()
        sensor = rig.session.c.sensor
        active = {}
        with s.c.worker(api,rig,False,log) as step:
            anchors,ref = rig.session.pr.public()
            def reference():
                for i,row in enumerate(sensor(anchors[:4],'A')):
                    check(step(row[None])[1].tobytes()==ref[i,1].tobytes(),'reference')
            def select(cue):
                start_ns = time.monotonic_ns()
                v = np.ldexp(cue.astype(float),-19)
                h = np.stack([step(sensor(u[None],'A'))[1][0] for u in v])
                j = project.independent_rows(rig.session.w,s.e.center(h,params),params)
                stamp = time.monotonic_ns()
                encoder_ns.append(stamp-start_ns)
                y = s.d.predict(j,w)
                z,linear = y['residual'],y['linear']
                ix,_ = f.nearest(j,bank)
                active.update(cue=cue,h=h,j=j,z=z,linear=linear)
                reader_ns.append(time.monotonic_ns()-stamp)
                return f.table_rows(bank,ix)
            def predict(i,rows):
                t = time.monotonic_ns()
                a = active
                result = f.predict(a['cue'],a['j'],a['z'],a['linear'],bank,rows)
                reader_ns[i] += time.monotonic_ns()-t
                t = time.monotonic_ns()
                e.plan(e.raw(a['cue']))
                direct_ns.append(time.monotonic_ns()-t)
                return dict(hidden=a['h'],message=a['j'],z=a['z'],base=a['linear'],
                            row_digest=np.frombuffer(sha256(rows.tobytes()).digest(),'u1'),**result)
            reference()
            sweep(predict,select)
            reference()
        archive = rig.close_archive()
        s.driver.check_frozen(s.a,s.t,s.e,w,fit)
        hidden = np.vstack([r['hidden'] for r in outputs])
        messages = np.vstack([r['message'] for r in outputs])
        alt,dense = audit.replay(hidden,params)
        err = rig.session.errors(messages,dense)['max']
        check(s.c.digest(alt)==s.c.digest(messages) and err<2e-5 and log[0]['steps']==8*f.N+8,'J')
        ref = witness.reference(messages,w)
        delta = max(float(np.max(abs(ref[k]-np.vstack([r[v] for r in outputs]))))
                    for k,v in [('linear','base'),('residual','z')])
        check(delta<1e-11,'receiver witness')
        info.update(encoder_ns=encoder_ns,reader_ns=reader_ns,direct_ns=direct_ns,
                    receiver=FIT,frame=FRAME,decoder=s.a.DECODER,io=log,worker=s.c.WORKER,
                    arrays=s.a.hashes(w),archive=archive,j_error=err,decoder_error=delta)
    else:
        def answer(i,reply):
            hyp = {k:retained[k][i] for k in f.ARMS}
            return f.paid(hyp,retained['masks'][i],loans.unpack(reply))
        sweep(answer)
    check(len(outputs)==f.N and [loans.seal(r) for r in outputs]==seals,'seal changed')
    buf = io.BytesIO()
    np.savez_compressed(buf,**{k:np.stack([r[k] for r in outputs]) for k in outputs[0]})
    raw = buf.getvalue()
    out = Path('relay')/(f.ID+'-'+role+'.npz')
    rig.svc['durable_write'](out,raw)
    check(out.read_bytes()==raw,'reread')
    att.finish(**info,events=events,seals=seals,times_ns=times,arrays_sha=digest(raw),
               seconds=time.monotonic()-start)


if __name__=='__main__':
    run(*sys.argv[1:])
