"""CatCAS services. No blind seeds or targets in any role."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import runpy
import sys
import time
import numpy as np

CAPTURE='d8254e6684c361'
N=96


def digest(b):
    return sha256(b).hexdigest()


def run(role,revision,packet,controller,cap,receiver,algebra,transport,*deny):
    p=Path('bin/g-q181-'+CAPTURE)
    if p.is_symlink() or not cap.startswith(CAPTURE) or digest(p.read_bytes())!=cap:
        raise ValueError('capture')
    c=SimpleNamespace(**runpy.run_path(str(p)))
    s,rig166,pre=c.context()
    api,rig=s.api,s.rig
    check=api.need
    check(api.pin('g-q181',controller).resolve()==Path(__file__).resolve(),'script')
    e=api.load('g-q181',algebra)
    sys.modules['engine']=e
    loans=api.load('g-q181',transport)
    sys.modules['loans']=loans
    f=api.load('g-q181',receiver)
    wire=api.load('g-feral',pre.WIRE)
    base=api.load('g-decide',pre.BASE)
    info=dict(revision=revision,packet=packet,cap=cap,receiver=receiver,transport=transport,
              algebra=algebra,firmware=s.p.ELF,wire=pre.WIRE,rig=pre.RIG,denied=deny)
    check(role in ('recheck','encode','predict','pilot'),'role')
    if role=='encode':
        s.a.masked([*s.a.MASK])
    else:
        check(len(deny)==1,'cue mask')
        s.a.masked(['bin/g-batch-'+deny[0][:14]])
    with np.load(api.pin('g-batch',packet),allow_pickle=False) as data:
        if role=='encode':
            check(set(data)=={'x'},'unexpected sender data')
            x=data['x']
            check(x.dtype=='<i4' and x.shape==(N,8,16),'cues')
        else:
            check(set(data)=={'j','late','pads','blob'},'reader data')
            js,late,pads,blob=(data[k] for k in ('j','late','pads','blob'))
            n=2 if role=='pilot' else 32 if role=='recheck' else N
            check(js.shape==(n,2,8,32) and late.shape==(n,8,32) and
                  pads.nbytes==8192*(n//2),'packets')
            weights=f.unpack(blob.tobytes())
            info.update(weights=digest(blob.tobytes()),arms=f.ARMS)
    if role!='pilot':
        attempt=api.Attempt(rig,c.ID+'-'+role,controller)
    if role=='encode':
        project=api.load('g-motionrow',s.src.ROW)
        audit=api.load('g-recallaudit',s.src.REPLAY)
        study=api.load('g-study',s.e.STUDY)
        params,meta=study.parameters(api,s.e.CAL)
        check(meta['parameters']==base.FRAME,'projector')
        log=[]
        rig.open_archive()
        sensor=rig.session.c.sensor
        cues=np.ldexp(x.reshape(-1,16).astype(float),-19)
        with s.c.worker(api,rig,False,log) as step:
            anchors,ref=rig.session.pr.public()
            def reference():
                for i,row in enumerate(sensor(anchors[:4],'A')):
                    check(step(row[None])[1].tobytes()==ref[i,1].tobytes(),'reference')
            reference()
            hidden=np.stack([step(sensor(v[None],'A'))[1][0] for v in cues])
            reference()
        archive=rig.close_archive()
        qj=project.independent_rows(rig.session.w,s.e.center(hidden,params),params)
        alt,dense=audit.replay(hidden,params)
        err=float(abs(qj-dense).max())
        check(s.c.digest(alt)==s.c.digest(qj) and err<2e-5 and log[0]['steps']==8*N+8,'Qwen')
        print('Qwen sealed',digest(qj.tobytes()),flush=True)
        mp,align=s.driver.load_map(s.a,s.t,s.e,pre.ALIGN)
        raw,h,source=s.a.mpnet(api,rig,study,cues)
        check(source['model']==pre.MP and s.a.hashes(mp)==align['arrays'],'alignment')
        z=h-mp['center']
        mj=project.independent_rows(rig.session.w,z,mp)+mp['mean']
        error=float(abs(mj-(z@mp['basis']@mp['emit']+mp['mean'])).max())
        check(error<2e-5 and all(len(np.unique(a,axis=0))==8*N for a in (qj,mj)),'projection')
        info.update(mp=source,alignment=pre.ALIGN,mp_error=error,q_error=err,frame=base.FRAME,
                    worker=s.c.WORKER,io=log,archive=archive,hidden=digest(hidden.tobytes()))
        arrays=dict(j=np.stack([qj.reshape(N,8,32),mj.reshape(N,8,32)],axis=1))
    else:
        prior=s.load('commission',base.COMMISSION)
        check(prior['controller']==pre.RIG and prior['attached']==rig166.attach(s),'V16')
        w,fit=base.frozen(s)
        witness=api.load('g-witness',base.WITNESS)
        rows,events,timing,marks=[],[],[],[]
        def jobs(start):
            for i in (start,start+1):
                chunks=[]
                def accept(part):
                    chunks.append(part)
                    if len(chunks)!=6:
                        return
                    # Both messages were received before the continuous instructions.
                    a,b,q=[wire.join(chunks[k:k+2]) for k in (0,2,4)]
                    tick=time.monotonic_ns()
                    results=[]
                    for j in (a,b):
                        dec=s.d.predict(j,w)
                        z=dec['residual']
                        pred=f.read(z,q,weights)
                        rotated=s.d.predict(np.roll(j,7,axis=1),w)['residual']
                        pred.update(z=z,linear=dec['linear'],
                                    rotation=f.read(rotated,q,weights)['margins'][0])
                        results.append(pred)
                    record={k:np.stack([v[k] for v in results]) for k in results[0]}
                    record['wire']=np.frombuffer(sha256(a.tobytes()+b.tobytes()+q.tobytes()).digest(),'u1')
                    marks.append(loans.seal(record))
                    timing.append(time.monotonic_ns()-tick)
                    rows.append(record)
                    check(len(rows)==i+1 and np.stack([a,b]).tobytes()==js[i].tobytes()
                          and q.tobytes()==late[i].tobytes(),'wire')
                for matrix in (*js[i],late[i]):
                    for chunk in wire.split(matrix):
                        yield wire.lease(chunk,accept)
        start_seed={'pilot':18100,'recheck':18201,'predict':18121}[role]
        for k in range(n//2):
            event,taps=rig166.launch(s,start_seed+k,pads[k*8192:(k+1)*8192].tobytes(),12,jobs(k*2))
            check(len(taps)==180 and all(t[0]==255 and not t[2].any() for t in taps)
                  and not any(t[3].any() for t in taps[2::3]),'tape')
            events.append(event)
            print('returned',k+1,flush=True)
        check(len(rows)==n and marks==[loans.seal(row) for row in rows],'seal')
        arrays={k:np.stack([r[k] for r in rows]) for k in rows[0]}
        ref=witness.reference(js.reshape(-1,32),w)
        err=max(float(abs(ref[k]-arrays['z' if k=='residual' else k].reshape(-1,16)).max())
                for k in ('residual','linear'))
        check(err<1e-11 and digest(b''.join(p.tobytes() for p in weights))==info['weights'],'witness')
        s.driver.check_frozen(s.a,s.t,s.e,w,fit)
        info.update(events=events,seals=marks,timing=timing,frozen=base.FIT,decoder=s.a.DECODER,
                    weight_hashes=s.a.hashes(w),error=err)
        if role=='pilot':
            print('PILOT OK',err,rig.accounting(),flush=True)
            return
    c.publish(s,attempt,arrays,**info)


if __name__=='__main__':
    run(*sys.argv[1:])
