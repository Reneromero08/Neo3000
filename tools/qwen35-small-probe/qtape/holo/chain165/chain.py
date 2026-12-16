"""One-shot CatCAS role. Only numerical images cross from guest to Qwen."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

REMOTE="01a8b1b0cd90f585cca49820b9ad936d27c1d8f2e0eadc4052ed8eea9945e026"
PILOT="2a195f18e261cce8ddbe173307a214a0f4f6bcb52156b888fda2c681e4063907"


def remote():
    f=Path("bin")/("g-nremote-"+REMOTE[:14])
    if f.is_symlink() or sha256(f.read_bytes()).hexdigest()!=REMOTE:
        raise ValueError("transport")
    return SimpleNamespace(**runpy.run_path(str(f)))


def schedule(p,rows,forward):
    for k,x,change,worlds in rows:
        key_j,key_h=forward(k)
        for mode,v in enumerate(worlds):
            use_sketch=mode==4
            keys=key_h if use_sketch else key_j
            if mode==3:
                keys=keys[change]
            def step(i,reply,initial=x,sketch=use_sketch):
                # No table, target, routing index, past answer or reuse of a cached row.
                j,h=forward(initial if i==0 else reply)
                if i!=3:
                    return h if sketch else j
            yield keys,v,step


def main(role,controller):
    r=remote()
    g,src,w,p,c,env,save,receipt,load=r.setup()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role=="chain" and api.pin("g-nchain",controller).resolve()==Path(__file__).resolve(),"entry")
    blocked=[a.MASK[0],"bin/g-mpnet-"+a.MP[:14]]
    a.masked(blocked)
    pilot=receipt("commission",PILOT)
    c.need(pilot["controller"]==REMOTE and pilot["wirecode"]==r.WIRE and
           [ev["receipt"]["error"] for ev in pilot["events"]]==[0,11,2],"commission")
    linked=r.check_guest(g,p,api,rig)
    c.need(linked==pilot["attached"],"pilot link")
    rows=p.split(api.pin("g-ndraw",p.DRAW).read_bytes())
    pads=api.pin("g-npads",p.PADS).read_bytes()
    c.need(len(pads)==8192*16 and all(np.array_equal(np.sort(v[2]),np.arange(32)) for v in rows),"shape")
    row=api.load("g-motionrow",src.ROW)
    ref=api.load("g-recallaudit",src.REPLAY)
    params,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    camera=rig.session.c.sensor
    att=api.Attempt(rig,p.ID+"-chain",controller)
    rig.open_archive()
    events=[]
    log=[]
    tape=[]
    with c.worker(api,rig,False,log) as f:
        old,truth=rig.session.pr.public()
        anchors=camera(old[:4],"A")
        def anchors_ok():
            for i,z in enumerate(anchors):
                c.need(f(z[None])[1].tobytes()==truth[i,1].tobytes(),"reference")
        def forward(x):
            c.need(x.dtype=="<i4" and x.shape in [(32,16),(8,16)],"camera")
            z=camera(np.ldexp(x.astype(float),-24),"A")
            h=np.stack([f(v[None])[1][0] for v in z])
            j=row.independent_rows(rig.session.w,e.center(h,params),params)
            tape.append((x,h,j))
            return p.address(j),p.address(h.astype(float)@p.SKETCH)
        anchors_ok()
        for i in range(16):
            batch=schedule(p,rows[i*2:i*2+2],forward)
            events.append(r.launch(api,rig,p,w,16501+i,pads[8192*i:8192*(i+1)],12,batch))
            print("closed",12*(i+1),"loans",log[0]["steps"],"model calls",flush=True)
        anchors_ok()
    archive=rig.close_archive()
    x,h,j=[np.concatenate(col) for col in zip(*tape,strict=True)]
    c.need(x.shape==(7168,16) and h.shape==(7168,1024) and j.shape==(7168,32),"calls")
    alt,dense=ref.replay(h,params)
    errors=rig.session.errors(j,dense)
    c.need(c.digest(j)==c.digest(alt) and errors["max"]<2.e-5,"projection")
    # Only after closing both processes may identical evidence rows be deduplicated.
    inputs,first,back=np.unique(x,axis=0,return_index=True,return_inverse=True)
    back=back.ravel()
    c.need(all(c.digest(v[first][back])==c.digest(v) for v in (x,h,j)),"determinism")
    att.finish(commission=PILOT,transport=REMOTE,attached=linked,events=events,masked=blocked,
               worker=c.WORKER,archive=archive,io=log,public=8,projector=src.ROW,oracle=src.REPLAY,
               calibration=e.CAL,frame=info["parameters"],source=p.DRAW,owners=p.PADS,
               errors=errors,inputs=c.digest(x),hidden=c.digest(h),projected=c.digest(j),
               trace=save("trace",x=inputs,h=h[first],j=j[first],back=back.astype("<i4")))


if __name__=="__main__":
    main(*sys.argv[1:])
