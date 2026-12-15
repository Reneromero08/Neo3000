"""Change only receiver ingress and its native score. Reuse the frozen shared frame."""
from concurrent.futures import ThreadPoolExecutor
from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

PROTOCOL = "0d92c18755f1aa7f4986cf854aece9c5c5ed38c5848a8412ef6fda114f95c631"
path = Path("bin")/("j-protocol-"+PROTOCOL[:14])
if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=PROTOCOL:
    raise ValueError("protocol")
pr = type(sys)("protocol")
SourceFileLoader("protocol",str(path)).exec_module(pr)
c,f,nn = pr.c,pr.f,pr.nn
QUERY = "185d54c6410544eea4d8f7da41dd257c9e507a12872f2a85267592e123eac749"
SELECT = "4086385bc0a8c4b5c074b7b08192483d92c2835a3fe90cdde1056fd2e43220f7"
br = c.load("j-bridge","6919bcf1db9f1ba7c07b969df2459c38956a2da2e09d0cc59d22637ad76824cc")


def isolation():
    for name in ("runs","models","bin/e-goals-06bf3bb994e6c0",
                 c.HOME/(c.ID+"-entry-sender.json")):
        try:
            with Path(name).open("rb") as source:
                source.read(1)
        except PermissionError:
            continue
        raise ValueError("isolation")


def project(q,changes,proto):
    direction = proto[0][q.ravel()]
    def score(delta):
        return (delta*direction).sum(1).reshape(c.N,2)
    swap = changes.reshape(c.N,2,384)[:,::-1].reshape(-1,384)
    fixed = (changes @ f.unit(proto[0].mean(0))).reshape(c.N,2)
    return score(changes),score(swap),fixed


def evaluate(name,cam,frame,view,x,cut,q,d,live,shift,disabled,rig):
    proto = cam.prototypes()
    queries = cam.sensor(1.5*np.eye(16)[q.ravel()])
    inverse_targets = cam.sensor(x).astype(float)
    y = br.ridge(view,inverse_targets,np.vstack((live,shift,disabled)))
    c.need(y.shape==(3*c.N,384) and np.isfinite(y).all(),"reconstruction")
    codes = dict(zip(("early","shift","disabled"),np.split(y,3),strict=True))

    def early(item):
        label,obj = item
        rig.room()
        pair = np.stack((np.repeat(obj.astype("f"),2,axis=0),queries),axis=1)
        result = nn.blocks(cam.w,nn.embed(cam.w,pair))[:,1].astype(float)
        return label,project(q,result-proto[1][q.ravel()],proto)

    bucket = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for label,(same,cross,fixed) in pool.map(early,codes.items()):
            bucket[label] = same
            if label=="early":
                bucket.update(cross=cross,fixed=fixed)
    patch = nn.Patch(cam,d,q,cut,frame.center,proto)
    late = frame.restore(live)
    bucket["late"],bucket["late_cross"] = patch.score(late)
    bucket["linear"] = np.take_along_axis(br.ridge(view,x,live),q,axis=1)
    c.need(all(v.shape==(c.N,2) and np.isfinite(v).all() for v in bucket.values()),"scores")
    print("finished",name,flush=True)
    return {key:v.tolist() for key,v in bucket.items()},c.digest(y)


def main(role,controller,wire):
    p,rig,_,_ = c.host(controller,"j-entry_receive",__file__)
    isolation()
    c.need(role=="entry-receiver","receiver")
    chosen = pr.record("select",SELECT)["selected"]
    k,cut = c.LAYERS.index(chosen["donor"]),chosen["receiver"]
    start = time.monotonic()
    x,y = pr.public()
    fa = f.Frame(y[:c.CAL,k],True)
    c.need(c.sha(fa.words.tobytes())==chosen["bank"],"calibration")
    frames,cams = {},{}
    views = [fa.coords(32)]
    for name in "BC":
        rig.room()
        cam = cams[name] = nn.Camera(c,p,name)
        frame = frames[name] = f.Frame(next(cam.solo(x,[cut]))[:c.CAL])
        views.append(frame.coords(32))
    c.need(c.digest(f.rotation(*views[:2]))==chosen["rotation"],"B rotation")
    ticket = c.claim(rig,role)
    inputs = json.loads(c.pin("e-query",QUERY).read_bytes())
    q,d = np.asarray(inputs["q"]),np.asarray(inputs["decoy"])
    c.need(q.shape==(128,2) and q.min()>=0 and q.max()<8 and np.all(q[:,0]!=q[:,1])
           and d.shape==(128,16),"questions")
    raw = np.frombuffer(c.pin("e-wire",wire).read_bytes(),"<f8").reshape(c.N,64)
    c.need(np.isfinite(raw).all() and not raw[:,32:].any(),"message")
    space = br.Space(f,views,raw[:,:32],fa.radius(32))
    shifted = br.next_subject(f,space.common)
    disabled = raw[:,32:]/fa.radius(32) @ space.maps[0]
    outputs,hashes,recon = {},{},{}
    for i,name in enumerate("BC",1):
        hashes[name] = c.digest(space.common)
        rot = space.maps[i].T
        outputs[name],recon[name] = evaluate(name,cams[name],frames[name],views[i],x[:c.CAL],
            cut,q,d,space.j[name],shifted @ rot,disabled @ rot,rig)
    c.need(hashes["B"]==hashes["C"],"J identity")
    bypass = np.take_along_axis(br.ridge(views[0],x[:c.CAL],space.z),q,1)
    c.finish(rig,ticket,role,start,controller=controller,wire=wire,query=QUERY,selection=SELECT,
             common=hashes,maps=[c.digest(m) for m in space.maps],gauge_error=space.gauge_error,
             models={k:m.sha for k,m in cams.items()},reconstruction=recon,arms=outputs,
             donor=bypass.tolist(),**p.accounting(rig))


if __name__=="__main__":
    main(*sys.argv[1:])
