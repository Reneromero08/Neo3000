"""Three one-use CatCAS roles. Only 'read' can take the measured GDN taps as input."""
import hashlib
import json
from pathlib import Path
import runpy
import secrets
import sys
from types import SimpleNamespace

import numpy as np

MEM="54b349e7a05d04f73426832c036bc7a01b9d6698e57f282851f97f85665ee29d"
REF="f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"


def memory():
    p=Path("bin")/("g-addressmem-"+MEM[:14])
    if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=MEM:
        raise ValueError("memory")
    return SimpleNamespace(**runpy.run_path(str(p)))


def masks(name,source,role):
    names=["models","relay/neo-guarded-j-20261215-parameters.npz","bin/g-addressx-"+source[:14]]
    if role!="decode":
        names+=["relay/neo-janchors-20261215-fit.npz"]
    files={"read":["writes","vectors","control"],
           "mix":["vectors","reads"],
           "decode":["vectors","writes","control","reads","routed","order"]}[role]
    return names+["relay/"+name+"-"+f+".npz" for f in files]


def read(pr,bank):
    actual=bank["taps"]
    if actual.shape!=(pr.N,4,2,2,16,35):
        raise ValueError("taps")
    out=np.empty((pr.N,4,2,2,3,32))
    stats=np.empty((pr.N,4,2,2,2,3))
    for i,cell,sw in np.ndindex(pr.N,4,2):
        k,_,probes=pr.schedule(*bank["keys"][i],bank["first"][i],cell,sw)
        for j,q in enumerate(probes):
            item=(i,cell,sw,j)
            y=actual[item]
            (direct,joint),s=pr.route(k,q,y)
            (_,flat),sf=pr.route(k,q,np.repeat(y[8:9],16,axis=0))
            out[item]=direct,joint,flat
            stats[item]=s,sf
    return dict(routed=out,stats=stats)


def clocks(k,values,q):
    """Three compact matrices with deliberately different, non-learned clocks."""
    m=np.zeros((3,35,16))
    rate=np.array([1.,.8,.5])[:,None,None]
    for j,(key,v) in enumerate(zip(k,values,strict=True)):
        m*=rate
        target=np.r_[v,np.eye(3)[j]]
        m+=.5*(target-m@key)[:,:,None]*key
    m*=rate
    for cue in q:
        m*=rate
        y=m@cue
        address=np.flatnonzero(np.linalg.norm(k-cue,axis=1)<1.e-6)[-1]
        coefficients=np.linalg.pinv(y[:,32:32+len(k)],rcond=1.e-5)
        yield coefficients[address]@y[:,:32]


def assemble(pr,writes,control,routed):
    fixed=np.empty((pr.N,4,2,2,32))
    for i,cell,sw in np.ndindex(pr.N,4,2):
        k,idx,q=pr.schedule(*writes["keys"][i],writes["first"][i],cell,sw)
        fixed[i,cell,sw]=np.stack(list(clocks(k,writes["values"][i,idx],q)))
    return np.concatenate([z.reshape(-1,32) for z in
        (writes["values"],control["implicit"],routed["routed"],fixed)])


def main(role,controller,*pins):
    m=memory()
    enc=m.encoder()
    tap,u,b,c,env=enc.boot()
    api,rig,driver,a,tr,t,e,d=env
    name=tap.ID
    c.need(role in ("read","mix","decode") and
           api.pin("g-addressread",controller).resolve()==Path(__file__).resolve(),"role")
    pr=api.load("g-addressprotocol",enc.PROTOCOL)
    protected=masks(name,enc.SOURCE,role)
    a.masked(protected)

    def receipt(k,h,expected):
        obj=json.loads(t.read(e,Path("relay")/(name+"-"+k+".json"),h))
        c.need(obj["controller"]==expected and obj["id"]==name+"-"+k,"parent")
        return obj

    def bank(k,h):
        return t.arrays(e,name+"-"+k,h)

    def save(k,**kw):
        return u.store(api,rig,name+"-"+k,**kw)

    def attempt():
        return api.Attempt(rig,name+"-"+role,controller)

    if role=="read":
        native,=pins
        r=receipt("memory",native,MEM)
        c.need(r["passed"] and r["protocol"]==enc.PROTOCOL,"state audit")
        data=bank("reads",r["reads"])
        att=attempt()
        out=read(pr,data)
        c.need(all(np.isfinite(z).all() for z in out.values()),"response")
        att.finish(masked=protected,memory=native,encode=r["encode"],routed=save("routed",**out))
    elif role=="mix":
        decoded,=pins
        r=receipt("read",decoded,controller)
        n=receipt("encode",r["encode"],m.ENC)
        att=attempt()
        records=assemble(pr,bank("writes",n["writes"]),bank("control",n["control"]),
                         bank("routed",r["routed"]))
        c.need(records.shape==(pr.N*71,32) and np.isfinite(records).all(),"wire shape")
        order=np.random.default_rng(secrets.randbits(256)).permutation(len(records)).astype("<i8")
        att.finish(masked=protected,read=decoded,order=save("order",order=order),
                   wire=save("wire",j=records[order]))
    else:
        mixed,=pins
        r=receipt("mix",mixed,controller)
        p,fit=driver.frozen(a,tr,t,e)
        driver.check_frozen(a,t,e,p,fit)
        ref=api.load("g-witness",REF)
        att=attempt()
        data=bank("wire",r["wire"])
        x=data["j"]
        c.need(set(data)=={"j"} and x.shape==(pr.N*71,32) and np.isfinite(x).all(),"anonymous")
        x.setflags(write=False)
        rig.room()
        out={}
        errors={}
        y=d.predict(x,p)
        audit=ref.reference(x,p)
        reverse=d.predict(x[::-1],p)
        for key in ("residual","linear"):
            v=y[key]
            errors[key]=float(abs(v-audit[key]).max())
            c.need(v.shape==(len(x),16) and np.isfinite(v).all() and errors[key]<1e-11 and
                   c.digest(v)==c.digest(reverse[key][::-1]),"decoder audit")
            out[key]=v
        driver.check_frozen(a,t,e,p,fit)
        att.finish(masked=protected,mix=mixed,wire=r["wire"],package=a.PACKAGE,fit=a.FIT,
                   count=fit["count"],arrays=a.hashes(p),decoder=a.DECODER,reference=REF,
                   errors=errors,reverse=True,rows=len(x),outputs=save("outputs",**out),
                   hashes={k:c.digest(v) for k,v in out.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
