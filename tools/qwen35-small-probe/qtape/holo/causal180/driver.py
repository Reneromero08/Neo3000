"""CatCAS V16. Blind roles. Use only sealed donor packets for the continuation."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

RIG = 'f602f69afd611738450d26254d24da93c85773053be676af6d950a304c03804c'
BASE = '41d41b11a57383246ddae7710a0f16ced78688e235e56c161e6264b39100de1a'
WIRE = 'f7642f70a63e81164606082c4e1546730d41021464530beeded4b8ebe75efe77'
ALIGN = 'b99071e557b1edcc1da76c5b20f08642449e310ecb1a1db352804e61cd0fc8e4'
CORE = '57d6e888ef7225c174d1d4907aa5282057dd95d2d0682dfeb670cb05f29f0d15'
REF = 'f8d8fe8cc1f50bed923db80e940b62412efbb909f004772caa4caafb773097ee'
MP = '78c0197b6159d92658e319bc1d72e4c73a9a03dd03815e70e555c5ef05615658'
DW = '7836c30c2a230a25d8b72c8a9024b502eb88ceb322a921d40ceefea45246bfa9'


def run(role, driver, algebra, transport, reader, packet, revision, block):
    path = Path('bin/g-certrig-'+RIG[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=RIG:
        raise ValueError('controller')
    rig166 = SimpleNamespace(**runpy.run_path(str(path)))
    s = rig166.context()
    api,rig = s.api,s.rig
    base = api.load('g-decide',BASE)
    digest = base.digest
    api.need(api.pin('g-decide',driver).resolve()==Path(__file__).resolve(),'script')
    e = api.load('g-algebra',algebra)
    sys.modules['engine'] = e
    loans = api.load('g-loans',transport)
    sys.modules['loans'] = loans
    wire = api.load('g-feral',WIRE)
    f = api.load('g-feral',reader)
    check = api.need
    check(role in ('encode','read','pilot') and len(revision)==40,'role')
    info = dict(revision=revision,algebra=algebra,loans=transport,reader=reader,
                packet=packet,transport=RIG,firmware=s.p.ELF,commission=base.COMMISSION,
                base=BASE,wire=WIRE)
    prior = s.load('commission',base.COMMISSION)
    check(prior['controller']==RIG and prior['attached']==rig166.attach(s),'V16')
    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        if role=='encode':
            check(set(data)=={'x'} and block=='none','encoder')
            x = data['x']
            check(x.shape==(f.N,8,16) and x.dtype=='<i4','cues')
        else:
            s.a.masked(['bin/g-batch-'+block[:14]])
            info['blocked'] = block
            check(set(data)=={'J','pads','axes'},'reader inputs')
            messages,pads,axes = data['J'],data['pads'].tobytes(),data['axes']
            n = 1 if role=='pilot' else f.N
            check(messages.shape==(n,8,32) and axes.shape==(n,4,2,16)
                  and len(pads)==((n+7)//8)*8192,'shape')
    if role!='pilot':
        att = api.Attempt(rig,f.ID+'-'+role,driver)
    if role=='encode':
        project = api.load('g-motionrow',s.src.ROW)
        audit = api.load('g-recallaudit',s.src.REPLAY)
        params,meta = api.load('g-study',s.e.STUDY).parameters(api,s.e.CAL)
        check(meta['parameters']==base.FRAME,'projector')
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
        info.update(frame=base.FRAME,io=log,worker=s.c.WORKER,archive=archive,j_error=err,
                    hidden_sha=digest(hidden.tobytes()))
        arrays = dict(J=j.reshape(f.N,8,32))
    else:
        w,fit = base.frozen(s)
        witness = api.load('g-witness',base.WITNESS)
        study = api.load('g-study',s.e.STUDY)
        mapping,alignment = s.driver.load_map(s.a,s.t,s.e,ALIGN)
        params,meta = study.parameters(api,s.e.CAL)
        coef = params['Dw']
        cam = study.Camera(api,rig,'D')
        check(cam.sha==s.a.MP==MP and cam.depth==12 and
              s.a.digest(coef)==meta['arrays']['Dw']==DW,'frozen MPNet')
        for v in [*mapping.values(),*cam.w.values(),coef]:
            v.setflags(write=False)
        core,ref = api.load('g-bridge',CORE),api.load('g-mp_trace',REF)
        events,marks,rows = [],[],[]

        def jobs(start,count):
            for i in range(start,start+count):
                parts = []
                def accept(reply):
                    parts.append(reply)
                    if len(parts)==2:
                        check(len(rows)==i,'order')
                        j = wire.join(parts)
                        z = s.d.predict(j,w)['residual']
                        record = dict(z=z,wire=np.frombuffer(sha256(j.tobytes()).digest(),'u1'))
                        marks.append(loans.seal(record))
                        check(j.tobytes()==messages[i].tobytes(),'message')
                        j.setflags(write=False)
                        rows.append((j,record))
                for chunk in wire.split(messages[i]):
                    yield wire.lease(chunk,accept)

        for start in range(0,n,8):
            b,count = start//8,min(8,n-start)
            seed = 18000 if role=='pilot' else 18001+b
            ev,taps = rig166.launch(s,seed,pads[b*8192:(b+1)*8192],2*count,jobs(start,count))
            check(len(taps)==30*count and all(t[0]==255 and not t[2].any() for t in taps)
                  and not any(t[3].any() for t in taps[2::3]),'wire')
            events.append(ev)
        check(len(rows)==n,'completeness')
        print('Tape returned',len(rows),flush=True)
        def receive(i):
            j,record = rows[i]
            check(loans.seal(record)==marks[i],'seal')
            # Only bytes reconstructed in the callback go to the neural paths.
            return dict(**record,**f.evaluate(core,ref,cam.w,cam,mapping,coef,j,axes[i],i%8==0))
        outputs,seals = [],[]
        with ThreadPoolExecutor(max_workers=5) as pool:
            for item in pool.map(receive,range(n)):
                rig.room()
                outputs.append(item)
                seals.append(loans.seal(item))
                print('sealed',len(outputs),flush=True)
        arrays = {k:np.stack([v[k] for v in outputs]) for k in outputs[0]}
        gold = witness.reference(messages.reshape(-1,32),w)
        err = float(abs(gold['residual']-arrays['z'].reshape(-1,16)).max())
        check(err<1e-11 and s.a.hashes(mapping)==alignment['arrays'] and
              s.a.digest(coef)==DW,'frozen')
        s.driver.check_frozen(s.a,s.t,s.e,w,fit)
        info.update(receiver=base.FIT,decoder=s.a.DECODER,arrays=s.a.hashes(w),decoder_error=err,
                    events=events,seals=seals,marks=marks,model=MP,probe=DW,alignment=ALIGN,
                    core=CORE,reference=REF,arms=f.ARMS)
        if role=='pilot':
            print('PILOT OK',arrays['errors'].max(),rig.accounting(),flush=True)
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
