"""Isolated donor roles and immutable use of the previously committed receiver."""
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

ALIGN = "b53f190d0ff9280d388b88ebf21f6d997573d150b22aa37aada6a40226bf286a"
ROOT = Path("relay")


def boot():
    path = Path("bin")/("g-cross_align-"+ALIGN[:14])
    raw = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(raw).hexdigest()!=ALIGN:
        raise ValueError("alignment code")
    a = ModuleType("align")
    exec(compile(raw,str(path),"exec"),a.__dict__)
    return a,*a.boot()


def record(a,t,e,name,key):
    d = json.loads(t.read(e,ROOT/(a.ID+"-"+name+".json"),key))
    a.need(d["id"]==a.ID+"-"+name and d["fit"]==a.FIT and d["package"]==a.PACKAGE,"identity")
    return d


def load_map(a,t,e,seal):
    r = record(a,t,e,"alignment",seal)
    a.need(r["controller"]==ALIGN and r["inputs"]==a.digest(a.anchors()) and
           r["mpnet"]["model"]==a.MP and r["calibration"]==e.CAL,"alignment")
    p = t.arrays(e,a.ID+"-map",r["mapping"])
    a.need(a.hashes(p)==r["arrays"] and set(p)=={"center","basis","emit","gain","mean"},"map")
    return p,r


def frozen(a,tr,t,e):
    p,r = t.load_fit(e,a.FIT)
    a.need(r["weights"]==a.PACKAGE and r["controller"]==tr.TRAINER and
           r["decoder"]==a.DECODER and sum(v.size for v in p.values())==r["count"]==43952,"weights")
    for v in p.values():
        v.setflags(write=False)
    return p,r


def check_frozen(a,t,e,p,r):
    a.need(a.hashes(p)==r["arrays"] and all(not v.flags.writeable for v in p.values()),"modified")
    new,after = t.load_fit(e,a.FIT)
    a.need(after==r and a.hashes(new)==a.hashes(p),"disk change")


def protect(a,role):
    mp = "bin/g-mpnet-"+a.MP[:14]
    files = ["relay/"+a.ID+k for k in ("-pairs.npz","-controls.npz","-map.npz")]
    if role=="qref":
        deny = [mp,*a.MASK,*files]
    elif role=="sender":
        deny = ["models",*a.MASK,*files[:2],"relay/neo-guarded-j-20261215-parameters.npz"]
    else:
        actual = list(Path("bin").glob("g-x_source-*"))
        a.need(len(actual)==1 and Path("runs").samefile(ROOT/(a.ID+"-receiver-store"))
               and not any(Path("runs").iterdir()),"private store or inputs")
        deny = ["models",mp,a.MASK[1],str(actual[0]),*files,
                "relay/neo-guarded-j-20261215-parameters.npz"]
        deny += ["relay/"+a.ID+k for k in ("-sender.json","-sender.trace","-hidden.npz",
                                           "-qref.json","-baseline.npz","-alignment.json")]
    a.masked(deny)
    return deny


def donor(a,t,e,api,rig,attempt,x,source,seal):
    p,meta = load_map(a,t,e,seal)
    study = api.load("g-study",e.STUDY)
    raw,h,capture = a.mpnet(api,rig,study,x)
    z = h-p["center"]
    hidden = e.store(rig,a.ID+"-hidden",raw=raw,h=h)
    reg = rig.register()
    link = rig.link()
    def project(seed,off=False):
        results = []
        for k in range(0,a.N,8):
            if k%128==0:
                rig.room()
                print("OP57",seed,off,k)
            results.append(link.multiply(z[k:k+8],p["basis"],p["emit"],seed,off))
        return np.vstack(results)
    live = project(17)
    repeat = project(0xdeadbeef)
    off = project(17,True)
    j = live+p["mean"]
    dense = z@p["basis"]@p["emit"]+p["mean"]
    error = rig.session.errors(j,dense)
    a.need(a.digest(live)==a.digest(repeat)==a.digest(e.project(rig.session.w,z,p)) and
           not off.any() and error["max"]<2e-5 and len(np.unique(j,axis=0))==a.N,"projection")
    attempt.finish(registry=reg,inputs=source,capture=capture,hidden=hidden,mapping=meta["mapping"],
                   shared=j.tolist(),integer=a.digest(live),repeat=a.digest(repeat),null=a.digest(off),
                   error=error,tape=study.trace(link,rig,attempt))


def main(role,alignment,payload,controller):
    a,tr,t,e,api,d = boot()
    a.need(api.pin("g-cross_run",controller).resolve()==Path(__file__).resolve() and
           role in ("qref","sender","preflight","receiver"),"entry")
    rig = api.Rig()
    masks = protect(a,role)
    if role in ("receiver","preflight"):
        p,r = frozen(a,tr,t,e)
        api.pin("g-o_wire",payload)
        if role=="preflight":
            print("MASKS_OK",len(masks),a.PACKAGE)
            return
    else:
        x = np.frombuffer(api.pin("g-x_source",payload).read_bytes(),"<f8").reshape(a.N,16)
        a.need(np.isfinite(x).all() and len(np.unique(x,axis=0))==a.N and
               abs(np.linalg.norm(x,axis=1)-1.).max()<1.e-12,"source")
    attempt = api.Attempt(rig,a.ID+"-"+role,controller)
    attempt.record.update(alignment=alignment,fit=a.FIT,package=a.PACKAGE,runtime=e.RUNTIME,
                          decoder=a.DECODER,receiver=a.TRIAL,masked=masks)
    if role=="qref":
        j,meta = a.qwen(api,e,rig,api.load("g-study",e.STUDY),x)
        attempt.finish(inputs=payload,qwen=meta,baseline=e.store(rig,a.ID+"-baseline",j=j))
    elif role=="sender":
        donor(a,t,e,api,rig,attempt,x,payload,alignment)
    else:
        # Execute the exact original OP55 -> decoder path, without re-fitting any component.
        tr.receiver(api,e,d,rig,attempt,p,payload)
        check_frozen(a,t,e,p,r)
        print("FROZEN_AFTER",a.PACKAGE)


if __name__=="__main__":
    main(*sys.argv[1:])
