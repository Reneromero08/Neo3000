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


def run(role, driver, algebra, transport, packet, revision):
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
    check = e.check
    check(role in ('pilot','first','paid') and len(revision)==40, 'role')
    prior = s.load('commission',COMMISSION)
    check(prior['controller']==RIG and prior['attached']==rig166.attach(s), 'V16')
    if role=='pilot':
        frozen(s)
        x = np.eye(8,16,dtype='<i4')*524288
        seen = []
        event,rows = rig166.launch(s,17600,bytes([37])*8192,2,
                                   [loans.job(x,lambda a:seen.append(a.copy())),
                                    loans.job(-x,lambda a:seen.append(a.copy()))])
        check(np.array_equal(seen,[x,-x]) and not any(t[2].any() for t in rows),'pilot')
        print('PILOT OK',event['receipt'],flush=True)
        return

    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        check(set(data)==({'x','pads','cal'} if role=='first' else
                          {'reports','pads','first','seals'}),'envelope')
        pads = data['pads'].tobytes()
        if role=='first':
            x = data['x']
            cal = json.loads(data['cal'].tobytes())
            check(x.shape==(64,8,16) and x.dtype=='<i4','cue')
            w,fit = frozen(s)
            witness = api.load('g-witness',WITNESS)
            project = api.load('g-motionrow',s.src.ROW)
            audit = api.load('g-recallaudit',s.src.REPLAY)
            params,info = api.load('g-study',s.e.STUDY).parameters(api,s.e.CAL)
            check(info['parameters']==FRAME,'projector')
        else:
            reports = data['reports']
            check(reports.shape==(64,8,2,2),'paid')
            first = Path('relay')/(e.ID+'-first.npz')
            check(not first.is_symlink() and digest(first.read_bytes())==str(data['first']),'link')
            with np.load(first,allow_pickle=False) as prev:
                retained = {k:prev[k] for k in prev.files}
            for i,h in enumerate(data['seals']):
                check(loans.seal({k:v[i] for k,v in retained.items()})==h,'before')
    check(len(pads)==8*8192,'owners')
    start = time.monotonic()
    att = api.Attempt(rig,e.ID+'-'+role,driver)
    events,outputs,seals,times = [],[],[],[]
    info = dict(revision=revision,algebra=algebra,loans=transport,packet=packet,
                transport=RIG,firmware=s.p.ELF,commission=COMMISSION)
    def sweep(compute):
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
                yield loans.job(operand,seal)
        for b in range(8):
            seed = (17601 if role=='first' else 17611)+b
            event,rows = rig166.launch(s,seed,pads[b*8192:(b+1)*8192],8,jobs(8*b))
            check(len(rows)==24 and all(t[0]==255 and not t[2].any() for t in rows)
                  and not any(t[3].any() for t in rows[2::3]), 'route')
            events.append(event)
    if role=='first':
        log,encoder_ns,reader_ns,direct_ns = [],[],[],[]
        rig.open_archive()
        sensor = rig.session.c.sensor
        with s.c.worker(api,rig,False,log) as step:
            anchors,ref = rig.session.pr.public()
            def reference():
                for i,row in enumerate(sensor(anchors[:4],'A')):
                    check(step(row[None])[1].tobytes()==ref[i,1].tobytes(),'reference')
            def predict(i,cue):
                start_ns = time.monotonic_ns()
                v = np.ldexp(cue.astype(float),-19)
                h = np.stack([step(sensor(u[None],'A'))[1][0] for u in v])
                j = project.independent_rows(rig.session.w,s.e.center(h,params),params)
                stamp = time.monotonic_ns()
                encoder_ns.append(stamp-start_ns)
                y = s.d.predict(j,w)
                z,linear = y['residual'],y['linear']
                neural = e.neural(z,cal['j'])
                jp = e.plan(neural)
                next_ns = time.monotonic_ns()
                reader_ns.append(next_ns-stamp)
                direct = e.raw(cue)
                ap = e.plan(direct)
                direct_ns.append(time.monotonic_ns()-next_ns)
                hyp = e.hypotheses(cue,z,linear,cal)
                check(np.array_equal(np.stack((jp,ap),-1),e.choose(hyp)),'plans')
                return dict(hidden=h,message=j,z=z,base=linear,masks=e.choose(hyp),**hyp)
            reference()
            sweep(predict)
            reference()
        archive = rig.close_archive()
        s.driver.check_frozen(s.a,s.t,s.e,w,fit)
        hidden = np.vstack([r['hidden'] for r in outputs])
        messages = np.vstack([r['message'] for r in outputs])
        alt,dense = audit.replay(hidden,params)
        err = rig.session.errors(messages,dense)['max']
        check(s.c.digest(alt)==s.c.digest(messages) and err<2e-5 and log[0]['steps']==520,'J')
        ref = witness.reference(messages,w)
        delta = max(float(np.max(abs(ref[k]-np.vstack([r[v] for r in outputs]))))
                    for k,v in [('linear','base'),('residual','z')])
        check(delta<1e-11,'receiver witness')
        info.update(encoder_ns=encoder_ns,reader_ns=reader_ns,direct_ns=direct_ns,
                    receiver=FIT,frame=FRAME,decoder=s.a.DECODER,io=log,worker=s.c.WORKER,
                    arrays=s.a.hashes(w),archive=archive,j_error=err,decoder_error=delta)
    else:
        def answer(i,reply):
            hyp = {k:retained[k][i] for k in ('raw','j','linear','shuffled','q14')}
            return e.finish(hyp,retained['masks'][i],loans.unpack(reply))
        sweep(answer)
    check(len(outputs)==64 and [loans.seal(r) for r in outputs]==seals,'seal changed')
    buf = io.BytesIO()
    np.savez_compressed(buf,**{k:np.stack([r[k] for r in outputs]) for k in outputs[0]})
    raw = buf.getvalue()
    out = Path('relay')/(e.ID+'-'+role+'.npz')
    rig.svc['durable_write'](out,raw)
    check(out.read_bytes()==raw,'reread')
    att.finish(**info,events=events,seals=seals,times_ns=times,arrays_sha=digest(raw),
               seconds=time.monotonic()-start)


if __name__=='__main__':
    run(*sys.argv[1:])
