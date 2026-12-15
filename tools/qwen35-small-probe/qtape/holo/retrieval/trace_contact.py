"""New trial. Neutral prefix in slot 0, two successive donors in slot 1."""
import hashlib
import json
from pathlib import Path
import runpy
import secrets
import sys
from types import SimpleNamespace
import numpy as np

RX="97367067e47064f40fc8432cb79444be3d15e0f309f582aa30f4993686d478dc"
NAME="neo-q38-trace-20261215"
SOURCE="411688acb39a0c5d798fe04a9cf665b54ef1d63336e9154b4df8ee7da0c0965d"


def receiver():
    path=Path("bin")/("g-recallrx-"+RX[:14])
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=RX:
        raise ValueError("receiver")
    return SimpleNamespace(**runpy.run_path(str(path)))


def trial(c,b,f,item,extra):
    donors=item[:21].reshape(3,7,1024)
    q=item[21:]
    sig=[]; out=[]; traces=[]; witness=[]
    for i,seq in enumerate(donors):
        # Discard the returned donor hidden vectors. All emitted values start
        # from a byte-checked copy of slot 0 and only read slot 1's first state.
        sig.append(b.digest_bank(c,b.prefix(f,seq,min(1,i))))
        ends=[]
        for probe in q:
            result=b.query(f,probe,0,None if i==0 else 1)
            out.append(result[1])
            ends.append(b.digest_bank(c,result))
            if extra and i>0:
                donor=b.query(f,probe,1)
                c.need(c.digest(donor[0])==ends[-1][0] and
                       c.digest(donor[2])==ends[-1][2],"donor")
                witness.append(b.digest_bank(c,donor))
        traces.append(ends)
    c.need(all(len({row[j][2] for row in traces})==1 for j in range(3)),"convolution")
    return np.stack(out),dict(prefix=sig,terminal=traces,witness=witness)


def main(mode,controller):
    u=receiver().contact()
    b=u.engine()
    c=b.capture()
    api,rig,driver,a,tr,t,e,d=c.boot()
    c.need(mode=="native" and api.pin("g-tracecontact",controller).resolve()==Path(__file__).resolve(),"mode")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    pilot=json.loads(t.read(e,Path("relay")/(b.NAME+"-engineering.json"),u.PILOT))
    c.need(pilot["worker"]==b.WORKER and pilot["controller"]==u.ENGINE,"engineering")
    x=np.frombuffer(api.pin("g-tracex",SOURCE).read_bytes(),"<f8").reshape(192,24,16)
    c.need(np.isfinite(x).all() and np.max(abs(np.linalg.norm(x,axis=-1)-1.))<2e-14 and
           np.array_equal(x[:,8],x[:,17]) and np.array_equal(x[:,8],-x[:,15]),"image exchange")
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    row=api.load("g-motionrow",u.ROW)
    attempt=api.Attempt(rig,NAME+"-native",controller)
    log=[]; traces=[]; values=[]
    rig.open_archive()
    with b.worker(api,rig,log) as f:
        old,ref=rig.session.pr.public()
        checks=rig.session.c.sensor(old[:4],"A")
        for i,z in enumerate(checks):
            c.need(f(z,0)[1].tobytes()==ref[i,1].tobytes(),"public")
        for i,item in enumerate(x):
            value,trace=trial(c,b,f,rig.session.c.sensor(item,"A"),i%24==0)
            values.append(value)
            traces.append(trace)
            if i%24==0:
                print("context",i)
        for i,z in enumerate(checks):
            c.need(f(z,0)[1].tobytes()==ref[i,1].tobytes(),"late")
    archive=rig.close_archive()
    y=np.vstack(values)
    c.need(y.shape==(1728,1024) and np.isfinite(y).all(),"bank")
    order=np.random.default_rng(secrets.randbits(256)).permutation(len(y)).astype("<i8")
    z=e.center(y[order],p)
    j=row.independent_rows(rig.session.w,z,p)
    dense=z.astype(float)@p["basis"]@p["emit"]
    err=rig.session.errors(j,dense)
    c.need(err["max"]<2.e-5,"wire")
    hidden=u.store(api,rig,NAME+"-hidden",y=y)
    layout=u.store(api,rig,NAME+"-order",order=order)
    wire=u.store(api,rig,NAME+"-wire",j=j,dense=dense)
    attempt.finish(pilot=u.PILOT,worker=b.WORKER,engine=u.ENGINE,projector=u.ROW,
                   observations=SOURCE,archive=archive,calibration=e.CAL,frame=info["parameters"],
                   io=log,history=traces,public=8,order=layout,wire=wire,hidden=hidden,
                   j=c.digest(j),dense=c.digest(dense),error=err)


if __name__=="__main__":
    main(*sys.argv[1:])
