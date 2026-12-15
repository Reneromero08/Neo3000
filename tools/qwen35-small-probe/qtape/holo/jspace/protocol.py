from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

CAP = "af43e4f6a9477b74409cbf677f330e0b8b14daec53af1f1e0a6290ec0acd65f1"
CAL = "0471bf596342388f99883d9178b193427e1063ff8dbecea9a61a3850ef2bfae6"
FRAMES = "be042bfa717e3eb2f429caed3bc0eb8e2f9e4f9f8991389cabcd12ac1db1f5fe"
NN = "e342a4b032d13931d2c08b3a1f26a000fcdedf82d342931bb319f30a3d7d8dec"
LEVELS = (1,2,4)
WIDTHS = (8,16,32,64,128,256)

path = Path("bin")/("j-capture-"+CAP[:14])
if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=CAP:
    raise ValueError("capture")
c = type(sys)("capture")
SourceFileLoader("capture",str(path)).exec_module(c)
f = c.load("j-frames",FRAMES)
nn = c.load("j-neural",NN)


def record(role,sha):
    raw = (c.HOME/(c.ID+"-"+role+".json")).read_bytes()
    c.need(c.sha(raw)==sha,"record "+role)
    return json.loads(raw)


def public():
    cal = record("cal",CAL)
    x = c.training()
    buf = (c.HOME/(c.ID+"-public.f32")).read_bytes()
    c.need(c.digest(x)==cal["calibration"] and c.sha(buf)==cal["capture"]["hidden"],"calibration")
    return x,np.frombuffer(buf,"<f4").reshape(len(x),5,1024)


def adapter(p,name,x,cut):
    cam = nn.Camera(c,p,name)
    solo = next(cam.solo(x[:c.CAL],[cut]))
    return cam,f.Frame(solo)


def choose(p,rig):
    x,hidden = public()
    train = c.CAL
    rng = np.random.default_rng(70217)
    d = c.objects(rng,c.VAL)
    q = np.argsort(rng.random((c.VAL,8)),axis=1)[:,:2]
    truth = np.sign(np.take_along_axis(x[train:],q,1))
    b = nn.Camera(c,p,"B")
    proto = b.prototypes()
    a = [f.Frame(y[:train],True) for y in hidden.transpose(1,0,2)]
    grid = []
    for cut,solo in zip(LEVELS,b.solo(x,LEVELS),strict=True):
        fb = f.Frame(solo[:train])
        patch = nn.Patch(b,d,q,cut,fb.center,proto)
        patch.controls(d,solo[train:])
        for i,fa in enumerate(a):
            rig.room()
            u,v = fa.coords(32),fb.coords(32)
            r = f.rotation(u,v)
            z = fa.project(hidden[train:,i])[:,:32]/fa.radius(32)
            pred = patch.score(fb.restore(z @ r))[0]
            grid.append(dict(donor=c.LAYERS[i],receiver=cut,hits=int((pred*truth>0).sum()),
                             n=int(truth.size),error=float(np.mean(np.sum((u@r-v)**2,axis=1))),
                             bank=c.sha(fa.words.tobytes()),rotation=c.digest(r)))
        print("complete receiver cut",cut)
    grid.sort(key=lambda row:(row["donor"],row["receiver"]))
    return dict(grid=grid,selected=max(grid,key=lambda z:z["hits"]),
                geometric=min(grid,key=lambda z:z["error"]),cal=CAL)


def verify(p):
    for name in "BC":
        cam = nn.Camera(c,p,name)
        print(name,cam.sha,nn.conformance(cam.m,cam.w))
    rng = np.random.default_rng(1)
    x = rng.normal(size=(512,32))
    r = f.orthogonal_random(32)
    y = rng.permutation(x@r)
    estimate,report = f.wasserstein(x,y)
    c.need(np.max(abs(estimate-r))<.0001,"known map")
    print("synthetic",report)


def main(role,controller):
    p,rig,_,_ = c.host(controller,"j-protocol",__file__)
    if role=="check":
        verify(p)
        print(p.accounting(rig))
        return
    c.need(role=="select","select")
    start = time.monotonic()
    ticket = c.claim(rig,role)
    out = choose(p,rig)
    c.finish(rig,ticket,role,start,controller=controller,**out,**p.accounting(rig))


if __name__=="__main__":
    main(*sys.argv[1:])
