"""CatCAS contact 1. Freeze the encoded writes, implicit controls and signed baselines."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import numpy as np

PORT="017b5a8055f30400ffcbfb09ad39aab19fb325afbadb221bb875360871f35b63"
PROTOCOL="54937d454d395ccd57c9addeb4d534a29314eb5acb133c1a01eb148d1777c36f"
SOURCE="f21fa86fdbf198f743a637a827c4f8f72414556143065397580da013a7690461"
PILOT="7c019da872d597334a0a1d1d39f5499f9b5f2207236a71aa3bb2049b3f3c68c7"
REPLAY="d65e58bd1a93188dfa9d73e354d56d905884750327789d4c4a5cde5cbeb6713b"


def boot():
    f=Path("bin")/("g-addressport-"+PORT[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=PORT:
        raise ValueError("port")
    tap=SimpleNamespace(**runpy.run_path(str(f)))
    u=tap.contact()
    b=u.engine()
    c=b.capture()
    return tap,u,b,c,c.boot()


def main(role,controller):
    tap,u,b,c,env=boot()
    api,rig,driver,a,tr,t,e,d=env
    name=tap.ID
    c.need(role=="encode" and api.pin("g-addressenc",controller).resolve()==Path(__file__).resolve(),"role")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    pilot=json.loads(t.read(e,Path("relay")/(name+"-engineering.json"),PILOT))
    c.need(pilot["worker"]==tap.TAP and pilot["controller"]==PORT,"engineering")
    pr=api.load("g-addressprotocol",PROTOCOL)
    x=np.frombuffer(api.pin("g-addressx",SOURCE).read_bytes(),"<f8").reshape(pr.N,9,16)
    c.need(np.max(abs(np.linalg.norm(x,axis=-1)-1))<2e-14,"input")
    first=np.argmax((x[:,:2]*x[:,8:]).sum(2),axis=1)
    c.need(np.array_equal(x[:,8],x[np.arange(pr.N),first]),"query")
    row=api.load("g-motionrow",u.ROW)
    ref=api.load("g-recallaudit",REPLAY)
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    att=api.Attempt(rig,name+"-encode",controller)
    rig.open_archive()
    log=[]
    values=[]
    compact=[]
    with b.worker(api,rig,log) as f:
        old,truth=rig.session.pr.public()
        checks=rig.session.c.sensor(old[:4],"A")
        for i,z in enumerate(checks):
            c.need(f(z,0)[1].tobytes()==truth[i,1].tobytes(),"public")
        for i,obs in enumerate(x):
            cam=rig.session.c.sensor(obs,"A")
            record=[f(v,0)[1] for v in cam[2:5]]
            for swap in (0,1):
                order=[0,2+swap,1,3-swap,5,6,7]
                for j,v in enumerate(cam[order]):
                    f(v,j,1 if j==6 else 0)
                for j in (first[i],1-first[i]):
                    record.append(b.query(f,cam[j],0)[1])
            values.append(record)
            arm=[]
            for cell in range(4):
                for swap in (0,1):
                    k,idx,q=pr.schedule(obs[0],obs[1],first[i],cell,swap)
                    arm.append(pr.signed(k,obs[2:5][idx],q))
            compact.append(arm)
            if i%16==0:
                print("encoder frame",i,flush=True)
        for i,z in enumerate(checks):
            c.need(f(z,0)[1].tobytes()==truth[i,1].tobytes(),"late public")
    archive=rig.close_archive()
    h=np.array(values,"<f4").reshape(-1,1024)
    z=e.center(h,p)
    j=row.independent_rows(rig.session.w,z,p)
    oracle,dense=ref.replay(h,p)
    error=rig.session.errors(j,dense)
    c.need(c.digest(j)==c.digest(oracle) and error["max"]<2e-5,"J projection")
    j=j.reshape(pr.N,7,32)
    base=np.array(compact).reshape(pr.N,4,2,2,2,16)
    # Separate capabilities. The subsequent GDN run has no images or unmarked results.
    att.finish(port=PORT,pilot=PILOT,worker=b.WORKER,protocol=PROTOCOL,source=SOURCE,
               replay=REPLAY,emitter=u.ROW,io=log,archive=archive,public=8,frame=info["parameters"],
               projection=error,calibration=e.CAL,integer=c.digest(j),hidden=c.digest(h),
               writes=u.store(api,rig,name+"-writes",values=j[:,:3],keys=x[:,:2],first=first),
               control=u.store(api,rig,name+"-control",implicit=j[:,3:],base=base),
               vectors=u.store(api,rig,name+"-vectors",h=h))


if __name__=="__main__":
    main(*sys.argv[1:])
