"""CatCAS live trial. The guest chooses all payloads, refusals and cache hits."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
import time
from types import SimpleNamespace
import numpy as np

RIG="f602f69afd611738450d26254d24da93c85773053be676af6d950a304c03804c"
COMMISSION="d7a01766a22b0f18ae739982699f2438a9aae6de74e884cf8845f5f8bedc53db"


def transport():
    f=Path("bin")/("g-certrig-"+RIG[:14])
    if f.is_symlink() or sha256(f.read_bytes()).hexdigest()!=RIG:
        raise ValueError("rig")
    return SimpleNamespace(**runpy.run_path(str(f)))


def schedule(p,rows,start,project):
    for scene in (start,start+1):
        k,first,change,tables,stress,cues,probes=rows[scene]
        keys=p.address(project(k))
        def query(x):
            return p.address(project(x))
        for mode in ((2,3) if scene%2==0 else (3,2)):
            yield mode,keys,k,first,tables,query
        yield 0,keys[change],k[change],first,tables[:1,change],query
        yield 1,p.address(project(stress)),stress,cues,probes,query


def main(role,controller):
    r=transport()
    s=r.context()
    api,rig,p,c,spec=s.api,s.rig,s.p,s.c,s.src
    check=p.check
    check(role=="chain" and api.pin("g-certlive",controller).resolve()==Path(__file__).resolve(),"entry")
    deny=[s.a.MASK[0],"bin/g-mpnet-"+s.a.MP[:14]]
    s.a.masked(deny)
    pilot=s.load("commission",COMMISSION)
    check(pilot["controller"]==RIG and pilot["wirecode"]==r.WIRE and
          [v["receipt"]["error"] for v in pilot["events"]]==[0,11,2,8] and
          pilot["attached"]==r.attach(s),"physical gate")
    rows=p.split(api.pin("g-certdraw",p.DRAW).read_bytes())
    pads=api.pin("g-certpads",p.PADS).read_bytes()
    check(len(pads)==16*8192 and all(np.array_equal(np.sort(z[2]),np.arange(32)) for z in rows),"shape")
    row=api.load("g-motionrow",spec.ROW)
    other=api.load("g-recallaudit",spec.REPLAY)
    params,info=api.load("g-study",s.e.STUDY).parameters(api,s.e.CAL)
    att=api.Attempt(rig,p.ID+"-chain",controller)
    rig.open_archive()
    camera=rig.session.c.sensor
    log=[]
    events=[]
    samples=[]
    taps=[]
    terminals=[]
    with c.worker(api,rig,False,log) as f:
        old,truth=rig.session.pr.public()
        anchors=camera(old[:4],"A")
        def references():
            for i,z in enumerate(anchors):
                check(f(z[None])[1].tobytes()==truth[i,1].tobytes(),"reference")
        def project(x):
            check(x.dtype=="<i4" and x.shape[1:]==(16,) and 1<=len(x)<=32,"camera rows")
            z=np.ldexp(x.astype(float),-24)
            h=np.stack([f(camera(v[None],"A"))[1][0] for v in z])
            j=row.independent_rows(rig.session.w,s.e.center(h,params),params)
            check(np.isfinite(j).all(),"nonfinite J")
            samples.append((x,h,j))
            return j
        references()
        for i in range(16):
            jobs=schedule(p,rows,2*i,project)
            mark=time.monotonic()
            event,seen=r.launch(s,16601+i,pads[i*8192:(i+1)*8192],8,jobs)
            check(len(seen)==72,"loan length")
            events.append(event)
            taps.extend(seen)
            for _,_,status,x in seen[2::3]:
                allow=status==0
                y=np.zeros((8,32),"<f8")
                if allow.any():
                    y[allow]=project(x[allow])
                terminals.append(y)
            print("returned",8*(i+1),"loans",log[0]["steps"],"calls",round(time.monotonic()-mark,3),flush=True)
        references()
    archive=rig.close_archive()
    # Compact evidence only after learner and guest process exit.
    x,h,j=[np.concatenate(col) for col in zip(*samples,strict=True)]
    check(log[0]["steps"]==len(x)+8 and len(x)<=14336,"call count")
    check(h.shape==(len(x),1024) and j.shape==(len(x),32),"trace")
    alt,dense=other.replay(h,params)
    errors=rig.session.errors(j,dense)
    check(c.digest(j)==c.digest(alt) and errors["max"]<2.e-5,"J audit")
    xs,first,back=np.unique(x,axis=0,return_index=True,return_inverse=True)
    back=back.ravel()
    check(all(c.digest(v[first][back])==c.digest(v) for v in (x,h,j)),"determinism")
    att.finish(commission=COMMISSION,transport=RIG,attached=pilot["attached"],events=events,
               masked=deny,worker=c.WORKER,archive=archive,io=log,public=8,
               projector=spec.ROW,oracle=spec.REPLAY,calibration=s.e.CAL,frame=info["parameters"],
               source=p.DRAW,owners=p.PADS,errors=errors,inputs=c.digest(x),hidden=c.digest(h),
               projected=c.digest(j),trace=s.save("trace",x=xs,h=h[first],j=j[first],back=back.astype("<i4")),
               taps=s.save("taps",**p.columns(taps),terminal=np.stack(terminals)))


if __name__=="__main__":
    main(*sys.argv[1:])
