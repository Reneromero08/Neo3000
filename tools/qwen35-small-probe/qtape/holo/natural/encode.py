"""CatCAS continuous input stage, reused receiver bindings and immutable packet helpers."""
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

ID="neo-infinity-164-20261215"
N=48
X="5360fa45f2bbf01ccc795d95e1a94068a6a5f2a36c2164ef9607bf57102a5367"
LAYOUT="bbb3e8ab8f2b3d8147b88ff680201c2dec51c497c31b77893e92beb709a11c8d"
CAP="162771c84938cce90f8e0b445310322d489a03cb50846c1c7f9b6defb2ba91b2"
ROW="fbaca4afd871a23aae3e1152abe7d134da25658e99dc37f8f9983aec78a618cd"
REPLAY="d65e58bd1a93188dfa9d73e354d56d905884750327789d4c4a5cde5cbeb6713b"


def module(prefix,digest):
    path=Path("bin")/("g-"+prefix+"-"+digest[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError("controller "+prefix)
    return SimpleNamespace(**runpy.run_path(str(path)))


def start():
    c=module("motioncap",CAP)
    env=c.boot()
    api,rig,driver,a,tr,t,e,d=env
    def save(tag,**arr):
        buf=io.BytesIO()
        np.savez(buf,**arr)
        data=buf.getvalue()
        path=Path("relay")/(ID+"-"+tag+".npz")
        rig.svc["durable_write"](path,data)
        api.need(api.sha(path.read_bytes())==api.sha(data),"archive")
        return api.sha(data)
    def receipt(role,h):
        obj=json.loads(t.read(e,Path("relay")/(ID+"-"+role+".json"),h))
        c.need(obj["id"]==ID+"-"+role,"receipt")
        return obj
    def bank(tag,h):
        return t.arrays(e,Path("relay")/(ID+"-"+tag+".npz"),h)
    return c,env,save,receipt,bank


def main(role,controller):
    c,env,save,_,_=start()
    api,rig,driver,a,tr,t,e,d=env
    c.need(role=="encode" and api.pin("g-ienc",controller).resolve()==Path(__file__).resolve(),"role")
    blocked=[a.MASK[0],"bin/g-mpnet-"+a.MP[:14],"bin/g-ilayout-"+LAYOUT[:14]]
    a.masked(blocked)
    obs=np.frombuffer(api.pin("g-iimage",X).read_bytes(),"<f8").reshape(N*96,16)
    c.need(np.isfinite(obs).all() and np.max(abs(np.linalg.norm(obs,axis=1)-1))<1e-12,"input")
    row=api.load("g-motionrow",ROW)
    ref=api.load("g-recallaudit",REPLAY)
    p,info=api.load("g-study",e.STUDY).parameters(api,e.CAL)
    att=api.Attempt(rig,ID+"-encode",controller)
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
            if i%256==0:
                print("encoded",i,flush=True)
        for i,z in enumerate(anchors):
            c.need(f(z[None])[1].tobytes()==truth[i,1].tobytes(),"late reference")
    archive=rig.close_archive()
    h=np.stack(vectors)
    j=row.independent_rows(rig.session.w,e.center(h,p),p)
    alt,dense=ref.replay(h,p)
    errors=rig.session.errors(j,dense)
    c.need(c.digest(j)==c.digest(alt) and errors["max"]<2.e-5 and np.max(abs(j))<2,"projection")
    att.finish(worker=c.WORKER,projector=ROW,oracle=REPLAY,
               source=X,frame=info["parameters"],calibration=e.CAL,archive=archive,masked=blocked,
               io=log,public=8,errors=errors,hidden=c.digest(h),projected=c.digest(j),
               vectors=save("vectors",h=h),values=save("values",j=j))


if __name__=="__main__":
    main(*sys.argv[1:])
