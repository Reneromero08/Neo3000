"""CatCAS input encoder. No queries, receipt choices or receiver package."""
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import numpy as np

TRANSPORT="8e82803e127076189b067482a222da12cbfa89d33a7a4990076a1706b1df9f5e"
STREAM="19df9d53e0c23bc80f73e81e633730e03f6ee64f875cc930d0d7a8206f547154"
X="d95196c15d76eefa6593e47df40c69199b34633a3140819fda2c081439cb2eac"
SCHEDULE="a35d609b59801dc1030995aadfde9379b9e2b6a68934644c26801f43c30a8a7f"
PILOT="68ff57f27507d118066fc5a26e51ae3f7ad2120f954c69d28ff9be828147321b"
COMMISSION="dc0193b9264c853a0355618b1f954e3e4d0caa448a758ee3694fbd18b705ebc0"
ROW="fbaca4afd871a23aae3e1152abe7d134da25658e99dc37f8f9983aec78a618cd"
REPLAY="d65e58bd1a93188dfa9d73e354d56d905884750327789d4c4a5cde5cbeb6713b"


def setup():
    f=Path("bin")/("g-uio-"+TRANSPORT[:14])
    if f.is_symlink() or sha256(f.read_bytes()).hexdigest()!=TRANSPORT:
        raise ValueError("transport")
    u=SimpleNamespace(**runpy.run_path(str(f)))
    n=u.native()
    c,env=n.boot()
    api,rig,driver,a,tr,t,e,d=env
    s=api.load("g-ustream",STREAM)
    def save(tag,**arr):
        buf=io.BytesIO()
        np.savez(buf,**arr)
        data=buf.getvalue()
        path=Path("relay")/(n.NAME+"-"+tag+".npz")
        rig.svc["durable_write"](path,data)
        api.need(api.sha(path.read_bytes())==api.sha(data),"archive")
        return api.sha(data)
    def receipt(role,h):
        obj=json.loads(t.read(e,Path("relay")/(n.NAME+"-"+role+".json"),h))
        c.need(obj["id"]==n.NAME+"-"+role,"receipt")
        return obj
    return u,n,c,env,s,save,receipt


def main(role,controller):
    u,n,c,env,s,save,receipt=setup()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role=="encode" and api.pin("g-uenc",controller).resolve()==Path(__file__).resolve(),"role")
    blocked=[a.MASK[0],"bin/g-mpnet-"+a.MP[:14],"bin/g-usched-"+SCHEDULE[:14]]
    a.masked(blocked)
    first=receipt("pilot",PILOT)
    second=receipt("commission",COMMISSION)
    c.need(first["worker"]==n.WORKER and first["gap"]<2e-5 and second["worker"]==u.GUEST and
           [x["receipt"]["error"] for x in second["events"]]==[0,0,7,2,9],"engineering")
    obs=np.frombuffer(api.pin("g-uimage",X).read_bytes(),"<f8").reshape(s.N*8,16)
    c.need(np.max(abs(np.linalg.norm(obs,axis=1)-1))<2e-14,"unit")
    row=api.load("g-motionrow",ROW)
    ref=api.load("g-recallaudit",REPLAY)
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    att=api.Attempt(rig,n.NAME+"-encode",controller)
    rig.open_archive()
    log=[]
    vectors=[]
    with c.worker(api,rig,False,log) as f:
        old,truth=rig.session.pr.public()
        anchors=rig.session.c.sensor(old[:4],"A")
        for i,z in enumerate(anchors):
            c.need(f(z[None])[1].tobytes()==truth[i,1].tobytes(),"reference")
        for i,z in enumerate(rig.session.c.sensor(obs,"A")):
            vectors.append(f(z[None])[1][0])
            if i%128==0:
                print("encoded",i,flush=True)
        for i,z in enumerate(anchors):
            c.need(f(z[None])[1].tobytes()==truth[i,1].tobytes(),"late reference")
    archive=rig.close_archive()
    h=np.stack(vectors)
    j=row.independent_rows(rig.session.w,e.center(h,p),p)
    alt,dense=ref.replay(h,p)
    errors=rig.session.errors(j,dense)
    c.need(c.digest(j)==c.digest(alt) and errors["max"]<2e-5 and np.max(abs(j))<2,"projection")
    att.finish(pilot=PILOT,commission=COMMISSION,worker=c.WORKER,projector=ROW,oracle=REPLAY,
               source=X,frame=info["parameters"],calibration=e.CAL,archive=archive,masked=blocked,
               io=log,public=8,errors=errors,hidden=c.digest(h),projected=c.digest(j),
               vectors=save("vectors",h=h),values=save("values",j=j.reshape(s.N,8,32)))


if __name__=="__main__":
    main(*sys.argv[1:])
