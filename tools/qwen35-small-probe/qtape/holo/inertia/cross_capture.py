"""One fresh model contact. No readout, calibration, labels or source questions."""
import hashlib
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import numpy as np

NAME="neo-q38-cross-20261215"
SOURCE="7e2ec29413ccd4bf1532dfccce3a7c6cdc25d4922f643e0d458584672031206c"
CAP="162771c84938cce90f8e0b445310322d489a03cb50846c1c7f9b6defb2ba91b2"


def distances(c,st):
    z=st[:,3:].astype(float)
    norms=np.linalg.norm(z,axis=-1)
    y=z/norms[...,None]
    raw=np.linalg.norm(z[1:]-z[:1],axis=-1)
    chord=np.linalg.norm(y[1:]-y[:1],axis=-1)
    theta=2*np.arcsin(.5*chord)
    c.need(np.all(np.isfinite(theta)) and np.min(raw)>0 and np.min(theta)>0,"no response")
    dots=np.einsum("std,td->st",z[1:],z[0])
    return dict(angle=theta.tolist(),raw=raw.tolist(),norms=norms.tolist(),dots=dots.tolist())


def main(role,controller):
    f=Path("bin")/("g-motioncap-"+CAP[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=CAP:
        raise ValueError("tap")
    c=SimpleNamespace(**runpy.run_path(str(f)))
    api,rig,run,a,tr,t,e,d=c.boot()
    c.need(role=="cross" and api.pin("g-crossing",controller).resolve()==Path(__file__).resolve(),"entry")
    a.masked([a.MASK[0],"bin/g-mpnet-"+a.MP[:14]])
    x=np.frombuffer(api.pin("g-crossingx",SOURCE).read_bytes(),"<f8").reshape(96,3,8,16)
    c.need(np.isfinite(x).all() and abs(np.linalg.norm(x,axis=-1)-1).max()<1e-12,"input")
    att=api.Attempt(rig,NAME,controller)
    rig.open_archive()
    log=[]; rows=[]
    with c.worker(api,rig,False,log) as forward:
        for i,item in enumerate(x):
            inputs=rig.session.c.sensor(item,"A")
            st,h,act=[np.stack(col) for col in zip(*(forward(y) for y in inputs))]
            for values in (st,h,act):
                c.compact(values)
            c.need(all(c.digest(u)==c.digest(act[0,7]) for u in act[:,7]),"convolution")
            rows.append(dict(distances(c,st),state=c.digest(st),hidden=c.digest(h),signal=c.digest(act),
                             through=[[c.digest(y[:4]) for y in values] for values in (st,h,act)]))
            if not i%12:
                print("row",i)
    att.finish(archive=rig.close_archive(),worker=c.WORKER,inputs=SOURCE,
               io=log,rows=rows,observations=2304)


if __name__=="__main__":
    main(*sys.argv[1:])
