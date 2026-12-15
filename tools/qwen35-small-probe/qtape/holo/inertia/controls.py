"""Descriptive checks after opening. These controls are never fitted."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import cross_score as cs
from score import need
from cross_design import design
from review import write,read


def comparator(x,overwrite):
    m=np.zeros((*x.shape[:2],16,16))
    out=[]
    for v in x.transpose(2,0,1,3):
        k=v[...,None]
        m=.8*m
        m=m+.5*(k-m@k if overwrite else k)@k.swapaxes(-1,-2)
        out.append(m.reshape(*x.shape[:2],256))
    states=np.stack(out,axis=2)[:,:,3:]
    unit=states/np.linalg.norm(states,axis=-1,keepdims=True)
    raw=np.linalg.norm(states[:,1:]-states[:,:1],axis=-1)
    angle=2*np.arcsin(.5*np.linalg.norm(unit[:,1:]-unit[:,:1],axis=-1))
    return dict(raw=raw,angle=angle)


def measures(r):
    z=np.log(r)
    return np.exp([z[:,1,1]-z[:,0,0],z[:,1].mean(1)-z[:,0].mean(1),
                   z[:,:,1].mean(1)-z[:,:,0].mean(1)])


def calculate():
    x,labels=design(bytes.fromhex(read(cs.file("opening"))["key"]))
    grid=np.empty((24,2,2),int)
    grid[tuple(labels[:,:3].T)]=np.arange(96)
    records=read(cs.file(""))["rows"]
    q={k:np.array([r[k] for r in records]) for k in ("raw","angle")}
    result={}
    for label,data in (("decay",comparator(x,False)),("overwrite",comparator(x,True)),("qwen",q)):
        result[label]={}
        for name,d in data.items():
            y=d.mean(axis=1)[grid]
            r=measures(y[...,4]/y[...,0])
            final=measures(y[...,4])
            start=measures(y[...,0])
            def gm(a):
                return np.exp(np.mean(np.log(a),axis=1))
            need(np.allclose(gm(r),gm(final)/gm(start)),"ratio algebra")
            leave=np.exp((np.log(r).sum(1,keepdims=True)-np.log(r))/23)
            result[label][name]=dict(retention=gm(r).tolist(),final=gm(final).tolist(),
                                     start=gm(start).tolist(),loo_min=leave.min(1).tolist(),
                                     loo_max=leave.max(1).tolist())
    need(np.allclose(result["decay"]["raw"]["retention"],1.,atol=1e-12,rtol=0.),"linear sanity")
    return result


if __name__=="__main__":
    r=calculate()
    if sys.argv[1:]==["record"]:
        write(cs.file("controls"),r)
    need(read(cs.file("controls"))==r,"controls drift")
    for key,data in r.items():
        for name,x in data.items():
            print(key,name,*[np.round(x[k],5) for k in ("retention","final","start","loo_min")])
