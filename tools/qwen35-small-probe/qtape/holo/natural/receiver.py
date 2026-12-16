"""Two processes. Only the mix process knows order. Only the decoder holds the fit."""
from hashlib import sha256
from pathlib import Path
import runpy
import secrets
import sys
from types import SimpleNamespace
import numpy as np

GUEST="ab7f3ab62450d963c91df96d223365b9f3d82d6890dc46bbe71035427a8236b7"
REF="f19f34c590f9e9c39bcbe9332518bb2454d05f4372dcc4328735813544236205"
LAYOUT={"single":(48,32),**{f"v{j}_{n}":(48,2,3,n) for j in (0,1) for n in (4,8,16,32)},"zero":(1,)}
ROWS=sum(int(np.prod(shape)) for shape in LAYOUT.values())


def masks(src,role):
    base=["models","bin/g-iimage-"+src.X[:14],"relay/neo-guarded-j-20261215-parameters.npz",
          "relay/"+src.ID+"-vectors.npz"]
    if role=="mix":
        return base+["relay/neo-janchors-20261215-fit.npz"]
    if role!="decode":
        raise ValueError("role")
    return (base+["bin/g-ilayout-"+src.LAYOUT[:14]]
            +["relay/"+src.ID+"-"+k+".npz" for k in ("values","taps","order")]
            +["relay/"+src.ID+"-"+k+".json" for k in ("encode","tape")])


def arrange(scenes,taps):
    rows={"single":scenes[:,2],"zero":np.zeros((1,32))}
    for name in LAYOUT:
        if name.startswith("v"):
            rows[name]=np.ldexp(taps[name].astype(float),-24)
    if any(rows[k].shape!=shape+(32,) for k,shape in LAYOUT.items()):
        raise ValueError("row shapes")
    return np.concatenate([rows[k].reshape(-1,32) for k in LAYOUT])


def main(role,controller,*pins):
    path=Path("bin")/("g-ig-"+GUEST[:14])
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=GUEST:
        raise ValueError("linkage")
    g=SimpleNamespace(**runpy.run_path(str(path)))
    src,w=g.inputs()
    c,env,save,receipt,_=src.start()
    api,rig,driver,a,tr,t,e,d=env
    c.need(api.pin("g-iread",controller).resolve()==Path(__file__).resolve(),"role")
    blocked=masks(src,role)
    a.masked(blocked)
    def bank(tag,h):
        return t.arrays(e,src.ID+"-"+tag,h)
    if role=="mix":
        enc,tape=pins
        z=receipt("encode",enc)
        measured=receipt("tape",tape)
        c.need(z["controller"]==g.ENC and measured["controller"]==GUEST and
               measured["encode"]==enc and measured["module"]==g.ELF and measured["layout"]==src.LAYOUT,
               "sealed inputs")
        indices=np.frombuffer(api.pin("g-ilayout",src.LAYOUT).read_bytes(),"<u4")
        scenes=bank("values",z["values"])["j"][indices].reshape(src.N,3,32,32)
        rows=arrange(scenes,bank("taps",measured["taps"]))
        c.need(rows.shape==(ROWS,32) and np.isfinite(rows).all(),"input")
        att=api.Attempt(rig,src.ID+"-mix",controller)
        order=np.random.default_rng(secrets.randbits(256)).permutation(ROWS).astype("<i8")
        att.finish(masked=blocked,encode=enc,tape=tape,rows=ROWS,
                   order=save("order",order=order),wire=save("wire",j=rows[order]))
        return
    mixed,=pins
    msg=receipt("mix",mixed)
    c.need(msg["controller"]==controller,"mix")
    p,fit=driver.frozen(a,tr,t,e)
    driver.check_frozen(a,t,e,p,fit)
    ref=api.load("g-witness",REF)
    z=bank("wire",msg["wire"])
    x=z["j"]
    c.need(set(z)=={"j"} and x.shape==(ROWS,32) and np.isfinite(x).all(),"wire")
    att=api.Attempt(rig,src.ID+"-decode",controller)
    x.setflags(write=False)
    alt=ref.reference(x,p)
    y=d.predict(x,p)
    reverse=d.predict(x[::-1],p)
    out={}
    errors={}
    for head in ("linear","residual"):
        v=y[head]
        errors[head]=float(abs(v-alt[head]).max())
        c.need(v.shape==(ROWS,16) and np.isfinite(v).all() and errors[head]<1e-11 and
               c.digest(v)==c.digest(reverse[head][::-1]),"readout")
        out[head]=v
    driver.check_frozen(a,t,e,p,fit)
    att.finish(masked=blocked,mix=mixed,wire=msg["wire"],package=a.PACKAGE,fit=a.FIT,
               count=fit["count"],arrays=a.hashes(p),decoder=a.DECODER,reference=REF,
               errors=errors,reverse=True,rows=len(x),outputs=save("outputs",**out),
               hashes={k:c.digest(v) for k,v in out.items()})


if __name__=="__main__":
    main(*sys.argv[1:])
