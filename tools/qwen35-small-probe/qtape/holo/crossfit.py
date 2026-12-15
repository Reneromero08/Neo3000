"""New isolated intervention. Predict each encoder's own local input coordinates
from its hidden state. No sensor targets, test images or labels cross A to B.
"""
import hashlib
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

STUDY = "neo-relay-recover-20261215"
COMMIT = "05558810f643ab1284e94b8f2e91efaf639951e3d953396234afe92d7462f3fc"
INPUT = "7b3c18bbe33c1100570923c85576b5293a20298096b1a2b53a866eda51792896"
PREVIOUS = "3184297cdf4f29314df6ba2a03ccc133da8e50a00a0bec8de01ef9360ce9b8e8"
MODES = ("native", "recovered")


def basis(c, g, z, h):
    # Fixed, label-free ridge. Absorb train-only centering into downstream scale.
    ordinary = c.principal(h,16)[:8]
    local = c.principal(z,8)
    inverse = g.Regression(h,z @ local.T)
    bank = (inverse.w/inverse.scale[:,None]).T
    return c.finite(np.vstack((ordinary,bank)), (16,h.shape[1]))


def send(c, g, frames, run, rig, codec):
    n, _, m = c.SPLIT
    x = c.finite(frames,(n+m,64))
    z = c.sensor(x[:n], x) @ np.random.default_rng(80631).normal(0,.02,(64,1024))
    h = c.finite(run(z), (n+m,1024))
    hidden = (h-h[:n].mean(0)).astype("<f4")
    bank = codec["bf16"](basis(c,g,z[:n],h[:n]))
    rows = codec["floats"](bank).reshape(16,1024)
    train = hidden[:n].astype(float) @ rows.astype(float).T
    out = dict(bank=c.digest(bank), hidden=c.bind(h), channels={})
    # Generate both candidate messages from the identical hidden state and loan.
    pair = [c.finite(np.stack([rig.measure(v, bank, disabled=k) for v in hidden[n:]]), (m,16))
            for k in (False,True)]
    c.check(not np.any(pair[1]), "writes-off")
    for j,name in enumerate(MODES):
        cols = slice(8*j,8*j+8)
        a = train[:,cols]
        on,off = (c.scale(a,batch[:,cols]) for batch in pair)
        c.check(len(np.unique(on,axis=0)) == m, "duplicate")
        out["channels"][name] = dict(frame=c.scale(a,a).tolist(), on=on.tolist(), off=off.tolist())
    return out


def receive(c,g,wire,run):
    n,l,m = c.SPLIT
    c.check(set(wire) == {"reference","examples","labels","channels"}
            and set(wire["channels"]) == set(MODES), "request")
    ref = c.finite(wire["reference"], (n,64))
    examples = c.finite(wire["examples"],(l,64))
    labels = np.asarray(wire["labels"])
    c.check(labels.shape == (l,) and labels.dtype.kind in "ui" and
            labels.min() >= 0 and labels.max() <= 9, "training")
    z = c.sensor(ref, np.vstack((ref,examples))) @ np.random.default_rng(80632).normal(0,.04,(64,384))
    h = c.finite(run(z), (n+l,384))
    bank = basis(c,g,z[:n],h[:n])
    predictions = {}
    for j, b in enumerate(MODES):
        y = h @ bank[8*j:8*j+8].T
        native = c.scale(y[:n],y)
        right = native[:n]
        inverse = g.Regression(right,z[:n])
        decoder = g.Regression(run(inverse(native[n:])),c.targets(examples,labels))
        shuffled = np.random.default_rng(80633).permutation(n)
        for a in MODES:
            data = wire["channels"][a]
            left = c.finite(data["frame"],(n,8))
            streams = c.finite(data["messages"],(2,2,m,8))
            c.check(np.all(streams[1] == streams[1,0,0]), "disabled variation")
            first,second = (set(map(tuple,x)) for x in streams[0])
            c.check(len(first) == m and first == second, "schedule")
            r = g.orthogonal(left,right)
            arms = dict(aligned=r)
            if a == b:
                arms.update(suppressed=r, identity=np.eye(8), wrong=g.orthogonal(left,right[shuffled]))
            views = {}
            for k,rotation in arms.items():
                batches = streams[int(k=="suppressed")]
                views[k] = [c.finite(decoder(run(inverse(v @ rotation))), (m,26)).tolist()
                            for v in batches]
            predictions[a+"_"+b] = dict(predictions=views, calibration=c.bind(right),
                fit_error=float(np.mean((left @ r-right)**2)), map_hash=c.bind(r),
                orthogonality=float(np.linalg.norm(r.T @ r-np.eye(8))))
    return dict(conditions=predictions, hidden=c.bind(h))


def execute(role,digest,controller):
    if os.uname().nodename != "catcas" or os.geteuid()!=1000 or os.getuid()!=1000:
        raise ValueError("dedicated inference user only")
    f = Path("bin")/("relay-images-"+PREVIOUS[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=PREVIOUS:
        raise ValueError("contact code")
    loader = SourceFileLoader("image_contact",str(f))
    p = type(sys)("image_contact")
    loader.exec_module(p)
    i,c = p.load("isolate"),p.load("image_channel")
    c.check(i.verified("relay-recover",controller).resolve()==Path(__file__).resolve(), "controller")
    _,e,forward = i.modules()
    g = sys.modules["geometry"]
    api = forward.tape_api()
    rig = api["Rig"]()
    rig.worker = api["pinned"]("holo-latent",e.STRICT)
    mini = p.load("minilm")
    path = i.verified("mini-six",mini.CHECKPOINT)
    if role == "check":
        print("verified",STUDY,rig.minimum)
        return
    c.check(role in ("sender","receiver"),"role")
    result = Path("relay")/(STUDY+"-"+role+".json")
    c.check(not result.exists() and not result.is_symlink(),"consumed")
    claim = (STUDY+" "+role).encode()
    start = time.monotonic()
    if role == "sender":
        c.check(digest == INPUT,"input")
        data = i.verified("recover-goals",INPUT).read_bytes()
        x = np.frombuffer(data,dtype=np.uint8).reshape(640,64)
        rig.open_archive()
        stats = []
        rig.svc["durable_write"](result,claim)
        with forward.worker(rig,"holo",stats) as run:
            answer = send(c,g,x,run,rig,api)
        c.check(len(rig.log)==256 and stats[0]["observations"]==640, "budget")
        answer.update(workers=stats,**rig.close())
    else:
        for blocked in ("runs","models","bin/recover-goals-"+INPUT[:14],"relay/"+STUDY+"-sender.json"):
            c.check(not os.access(blocked,os.R_OK),"visibility")
        wire = json.loads(i.verified("recover-receive",digest).read_bytes())
        rig.svc["durable_write"](result,claim)
        weights = mini.weights(path)
        ref = mini.conformance(weights)
        counts = []

        def run(x):
            rig.room()
            counts.append(len(x))
            return mini.encode(weights,x)

        answer = receive(c,g,wire,run)
        c.check(counts == [1280]+([768]+[128]*10)*2,"receiver budget")
        answer.update(observations=counts,reference_error=ref,encoder=mini.CHECKPOINT,
                      **p.accounting(rig))
    answer.update(study=STUDY,role=role,inputs=digest,controller=controller,prior=PREVIOUS,
                  commitment=COMMIT,seconds=time.monotonic()-start)
    raw = json.dumps(answer,allow_nan=False,separators=(",",":")).encode()+b"\n"
    print("sealed",result,rig.svc["publish"](result,raw,claim))


if __name__ == "__main__":
    execute(*sys.argv[1:])
