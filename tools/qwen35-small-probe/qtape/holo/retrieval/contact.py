"""Run both exchanges, then de-identify the wire. No receiver package."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import secrets
import sys
from types import SimpleNamespace
import numpy as np

ENGINE="f050d4ccd1f20a5fb9aa9db255d662522ee859ae7ac57bd9ce6425a652a169b7"
ROW="fbaca4afd871a23aae3e1152abe7d134da25658e99dc37f8f9983aec78a618cd"
PILOT="a3a360ae7c583ff08b1f8ca308994bec990650963abae53fb409eca81c4c79da"
INPUTS="9353226d48a68434793fa340079b078e23df1bf1a1cec68bbe4acdf376178ae1"


def engine():
    p=Path("bin")/("g-recallengine-"+ENGINE[:14])
    if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=ENGINE:
        raise ValueError("engine")
    return SimpleNamespace(**runpy.run_path(str(p)))


def store(api,rig,name,**bank):
    buf=io.BytesIO()
    np.savez(buf,**bank)
    data=buf.getvalue()
    path=Path("relay")/(name+".npz")
    rig.svc["durable_write"](path,data)
    api.need(api.sha(path.read_bytes())==api.sha(data),"evidence")
    return api.sha(data)


def effect(s,t):
    a=s.astype(float)
    b=t.astype(float)
    gap=np.linalg.norm(a-b,axis=1)
    angle=2*np.arcsin(.5*np.linalg.norm(a/np.linalg.norm(a,axis=1)[:,None]-
                                        b/np.linalg.norm(b,axis=1)[:,None],axis=1))
    return np.stack((gap,angle)).tolist()


def trial(c,b,run,camera,obs,extra):
    u=camera(obs,"A")
    pair=u[:14].reshape(2,7,1024)
    q=u[14:]
    history=[]; trace=[]; witnesses=[]
    # Layout: two singletons, four prefix writes, twelve terminal observations.
    single=[run(x,0)[1] for x in pair[0,[1,3]]]
    for r in range(2):
        result=b.prefix(run,pair[r],r)
        history.append(result)
        if extra:
            witnesses.append(b.digest_bank(c,run(q[0],7)))
    c.need(all(c.digest(a[0])==c.digest(d[0]) for a,d in zip(*history)),"early leak")
    values=single+[history[r][1][pos] for r in range(2) for pos in (1,3)]
    final=[[],[]]
    for r in range(2):
        for probe in q:
            z=[b.query(run,probe,r),b.query(run,probe,r,1-r)]
            trace.append([b.digest_bank(c,y) for y in z])
            final[r].append(z)
            values.extend(y[1] for y in z)
        if extra:
            same=b.query(run,q[0],r,r)
            c.need(b.digest_bank(c,same)==trace[r*3][0]==witnesses[r],"ordinary/sham")
    for j in range(3):
        for r in range(2):
            c.need(trace[r*3+j][0][0]==trace[(1-r)*3+j][1][0] and
                   trace[r*3+j][0][2]==trace[r*3+j][1][2]==trace[(1-r)*3+j][0][2],"patch")
    states=[]
    for r in range(2):
        states.append(np.vstack([history[r][0][1:],*[z[0][0] for z in final[r]]]))
    return np.stack(values),dict(prefix=[b.digest_bank(c,y) for y in history],terminal=trace,
                                 witnesses=witnesses,distances=effect(*states))


def main(mode,controller):
    b=engine()
    c=b.capture()
    api,rig,driver,a,tr,t,e,d=c.boot()
    c.need(mode=="native" and api.pin("g-recallcontact",controller).resolve()==Path(__file__).resolve(),"role")
    pilot=json.loads(t.read(e,Path("relay")/(b.NAME+"-engineering.json"),PILOT))
    c.need(pilot["controller"]==ENGINE and pilot["worker"]==b.WORKER,"pilot")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    x=np.frombuffer(api.pin("g-recallx",INPUTS).read_bytes(),"<f8").reshape(256,17,16)
    c.need(np.isfinite(x).all() and np.max(abs(np.linalg.norm(x,axis=-1)-1))<2e-14 and
           np.array_equal(x[:,:7],x[:,[7,10,9,8,11,12,13]]),"observations")
    row=api.load("g-motionrow",ROW)
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    att=api.Attempt(rig,b.NAME+"-native",controller)
    log=[]; traces=[]; values=[]
    rig.open_archive()
    with b.worker(api,rig,log) as f:
        old,ref=rig.session.pr.public()
        checks=rig.session.c.sensor(old[:4],"A")
        for i,z in enumerate(checks):
            c.need(f(z,0)[1].tobytes()==ref[i,1].tobytes(),"reference")
        for i,obs in enumerate(x):
            v,r=trial(c,b,f,rig.session.c.sensor,obs,i%32==0)
            values.append(v)
            traces.append(r)
            if i%16==0:
                print("pair",i)
        for i,z in enumerate(checks):
            c.need(f(z,0)[1].tobytes()==ref[i,1].tobytes(),"late reference")
    archive=rig.close_archive()
    y=np.stack(values).reshape(-1,1024)
    c.need(y.shape==(4608,1024) and np.isfinite(y).all(),"hidden")
    order=np.random.default_rng(secrets.randbits(256)).permutation(len(y)).astype("<i8")
    z=e.center(y[order],p)
    j=row.independent_rows(rig.session.w,z,p)
    dense=z.astype(float)@p["basis"]@p["emit"]
    err=rig.session.errors(j,dense)
    c.need(err["max"]<2e-5,"J error")
    hidden=store(api,rig,b.NAME+"-hidden",y=y)
    layout=store(api,rig,b.NAME+"-order",order=order)
    # Dense rows are anonymous too. Both readouts are locked before opening.
    wire=store(api,rig,b.NAME+"-wire",j=j,dense=dense)
    att.finish(pilot=PILOT,worker=b.WORKER,engine=ENGINE,projector=ROW,observations=INPUTS,
               archive=archive,calibration=e.CAL,frame=info["parameters"],io=log,
               history=traces,public=8,order=layout,wire=wire,hidden=hidden,
               j=c.digest(j),dense=c.digest(dense),error=err)


if __name__=="__main__":
    main(*sys.argv[1:])
