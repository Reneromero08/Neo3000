"""Isolated recipient, followed only after sealing by the native reference stage."""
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
SELECT = "4086385bc0a8c4b5c074b7b08192483d92c2835a3fe90cdde1056fd2e43220f7"
QUERY = "929279a7190de82fae97f526598a709b22a87dd9019ffc6220f0dc855ff7710c"
BRIDGE = "6919bcf1db9f1ba7c07b969df2459c38956a2da2e09d0cc59d22637ad76824cc"
FORBIDDEN = "bin/j-goals-5966a061fba6cd"
br = c.load("j-bridge",BRIDGE)


def isolation():
    for name in ("runs","models",FORBIDDEN,c.HOME/(c.ID+"-sender.json")):
        try:
            with Path(name).open("rb") as source:
                source.read(1)
        except PermissionError:
            continue
        raise ValueError("source visible")


def prepare(p,rig):
    x,y = pr.public()
    chosen = pr.record("select",SELECT)["selected"]
    k = c.LAYERS.index(chosen["donor"])
    cut = chosen["receiver"]
    fa = f.Frame(y[:c.CAL,k],True)
    c.need(c.sha(fa.words.tobytes())==chosen["bank"],"donor")
    cams,frames = {},{"A":fa}
    views = [fa.coords(32)]
    for name in "BC":
        rig.room()
        cam = cams[name] = nn.Camera(c,p,name)
        solo = next(cam.solo(x,[cut]))
        frame = frames[name] = f.Frame(solo[:c.CAL])
        views.append(frame.coords(32))
    c.need(c.digest(f.rotation(*views[:2]))==chosen["rotation"],"rotation")
    return x[:c.CAL],cut,cams,frames,views


def seal_arm(bucket,name,score):
    score = np.asarray(score)
    c.need(name not in bucket and score.shape==(c.N,2) and np.isfinite(score).all(),"arm "+name)
    bucket[name] = score.tolist()


def transfer(ctx,rig,space,raw,off,d,q):
    x,cut,cams,frames,views = ctx
    a = frames["A"]
    codes,ot = space.codes(f,views)
    codes["B"]["disabled"] = off/a.radius(32) @ space.ab
    for dim in pr.WIDTHS:
        if dim!=32:
            rot = f.rotation(a.coords(dim),frames["B"].coords(dim))
            codes["B"]["paired"+str(dim)] = raw[:,:dim]/a.radius(dim) @ rot
    out,checks,shas = {},{},{}
    for key,states in codes.items():
        cam,frame = cams[key],frames[key]
        print("preparing",key,flush=True)
        proto = cam.prototypes()
        patch = nn.Patch(cam,d,q,cut,frame.center,proto)
        live = frame.restore(states["paired32"])
        checks[key],decoy = patch.controls(d,live)
        shas[key] = c.digest(space.common)
        bucket = out[key] = {}
        seal_arm(bucket,"decoy",decoy)

        def one(item):
            name,z = item
            rig.room()
            effect = patch.finish(frame.restore(z))-patch.null
            swapped = effect.reshape(c.N,2,384)[:,::-1].reshape(-1,384)
            # Additional diagnostic uses the same read direction on every axis.
            fixed = (effect @ f.unit(proto[0].mean(0))).reshape(c.N,2)
            return name,patch.margins(effect),patch.margins(swapped),fixed

        with ThreadPoolExecutor(max_workers=4) as pool:
            for name,margin,other,fixed in pool.map(one,states.items()):
                seal_arm(bucket,name,margin)
                if name in ("paired32","J"):
                    seal_arm(bucket,name+"_cross",other)
                    seal_arm(bucket,name+"_fixed",fixed)
        if key=="B":
            c.need(not np.any(bucket["disabled"]),"disabled leakage")
        print("finished",key,len(states),"interventions",flush=True)
    c.need(shas["B"]==shas["C"],"message drift")
    bypass = {}
    for key,v,code in [("A",views[0],space.z),("B",views[1],codes["B"]["paired32"])]:
        est = br.ridge(v,x,code)
        seal_arm(bypass,key,np.take_along_axis(est,q,1))
    return dict(arms=out,checks=checks,identical_J=shas,unsupervised=ot,ridge=bypass)


def native(ctx,rig,space,g,d,q):
    x,cut,cams,frames,views = ctx
    out,retrieval = {},{}
    for j,key in enumerate("BC",1):
        rig.room()
        cam,frame = cams[key],frames[key]
        single = next(cam.solo(g,[cut]))
        code = frame.project(single)[:,:32]/frame.radius(32)
        retrieval[key] = br.diagnose(f,views,space,j,code)
        proto = cam.prototypes()
        patch = nn.Patch(cam,d,q,cut,frame.center,proto)
        bucket = out[key] = {}
        for name,state in [("self_full",single),("self32",frame.restore(code))]:
            margin,cross = patch.score(state)
            seal_arm(bucket,name,margin)
            seal_arm(bucket,name+"_cross",cross)
        for label,gain in [("native",1.5),("weaker",.5)]:
            v,base = proto if gain==1.5 else cam.prototypes(gain)
            rows = cam.pair(np.repeat(g,2,0),q.ravel(),gain=gain)[:,1].astype(float)
            margin = ((rows-base[q.ravel()])*v[q.ravel()]).sum(1).reshape(c.N,2)
            seal_arm(bucket,label,margin)
        print("sealed in memory",key,flush=True)
    return dict(arms=out,retrieval=retrieval)


def main(role,controller,wire=None,subjects=None,prediction=None):
    p,rig,_,_ = c.host(controller,"j-receiver",__file__)
    isolation()
    start = time.monotonic()
    ctx = prepare(p,rig)
    x,cut,cams,frames,views = ctx
    if role=="check":
        space = br.Space(f,views,frames["A"].raw[:c.N],frames["A"].radius(32))
        _,reports = space.codes(f,views)
        print("preflight",cut,reports,p.accounting(rig))
        return
    c.need(role in ("receiver","native"),"role")
    if role=="native":
        sealed = pr.record("receiver",prediction)
        c.need(sealed["wire"]==wire and sealed["controller"]==controller,"phase order")
    else:
        c.need(subjects is None and prediction is None,"extra data")
    ticket = c.claim(rig,role)
    inputs = json.loads(c.pin("j-query",QUERY).read_bytes())
    q,d = np.asarray(inputs["q"]),np.asarray(inputs["decoy"])
    c.need(d.shape==(c.N,16) and q.shape==(c.N,2) and np.all(q[:,0]!=q[:,1])
           and q.min()>=0 and q.max()<8,"query axes")
    values = np.frombuffer(c.pin("j-wire",wire).read_bytes(),"<f8").reshape(c.N,288)
    raw,off = values[:,:256],values[:,256:]
    c.need(np.isfinite(values).all() and not off.any(),"packet")
    space = br.Space(f,views,raw,frames["A"].radius(32))
    if role=="receiver":
        result = transfer(ctx,rig,space,raw,off,d,q)
    else:
        c.need(c.digest(space.common)==sealed["identical_J"]["B"],"transport drift")
        g = np.asarray(json.loads(c.pin("j-native",subjects).read_bytes()))
        c.need(g.shape==(c.N,16) and np.isfinite(g).all(),"subjects")
        result = native(ctx,rig,space,g,d,q)
    c.finish(rig,ticket,role,start,controller=controller,selection=SELECT,query=QUERY,
             wire=wire,subjects=subjects,prediction=prediction,gauge_error=space.gauge_error,
             common=c.digest(space.common),models={k:m.sha for k,m in cams.items()},
             **result,**p.accounting(rig))


if __name__=="__main__":
    main(*sys.argv[1:])
