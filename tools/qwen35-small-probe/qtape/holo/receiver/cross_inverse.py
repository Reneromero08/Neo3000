"""Post hoc diagnostic on sealed tape bytes. No model, optimizer, hidden states or labels.

The primary results at 7d768a2 motivated a separate algebraic check.
Invert only the known orientation, gain and offset of J. Apply the exact
pre-blind public OLS comparator. Compare with its native predictions on
all 32,768 questions. Report every discrepancy and how many signs have a
strict per-object Cauchy-Schwarz margin bound. No refitting or replacement
of outcomes. The comparison is descriptive on the already opened panels.
"""
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

ID = "neo-jdonor-20261215-inverse"
RUN = "f694c01667288afded2a965a63f33d278caa912d15edb68688be9f5f31be2cc6"
MAP = "b99071e557b1edcc1da76c5b20f08642449e310ecb1a1db352804e61cd0fc8e4"
WIRE = "3754a9d7cb5126573c7e4056202ac355b926c736d248d560ce1fc7d6c28b2ee9"
MAIN = "ab78826b891fd6d920299163df72d5b7a5ac5afac547a1661a977642e5e4c697"
DENY = ["models","bin/g-mpnet-78c0197b6159d9","bin/g-x_source-7a318d51eb2b5d",
        "relay/neo-janchors-20261215-fit.npz","relay/neo-janchors-20261215.npz",
        "relay/neo-guarded-j-20261215-parameters.npz"] + [
        "relay/neo-jdonor-20261215-"+k for k in ("pairs.npz","hidden.npz","baseline.npz",
        "sender.json","sender.trace","receiver.json","receiver.trace","qref.json","witness.json")]


def invert(j,p,w):
    gain = float(p["gain"])
    forward = p["emit"]
    back = forward.T/(gain*gain)
    if not gain>0 or not np.max(abs(forward@back-np.eye(32)))<1e-10:
        raise ValueError("scaled orthogonal map required")
    coords = (j-p["mean"])@back
    return coords@w[:32]+w[32]


def measure(controller):
    path = Path("bin")/("g-cross_run-"+RUN[:14])
    raw = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(raw).hexdigest()!=RUN:
        raise ValueError("controller dependency")
    run = ModuleType("run")
    exec(compile(raw,str(path),"exec"),run.__dict__)
    a,tr,t,e,api,d = run.boot()
    a.need(api.pin("g-cross_inverse",controller).resolve()==Path(__file__).resolve(),"identity")
    a.masked(DENY)
    rig = api.Rig()
    p,meta = run.load_map(a,t,e,MAP)
    c = t.arrays(e,a.ID+"-controls",meta["controls"])
    a.need(a.hashes(c)==meta["control_arrays"],"frozen comparator")
    j = np.frombuffer(api.pin("g-o_wire",WIRE).read_bytes(),"<f8").reshape(a.N,32)
    attempt = api.Attempt(rig,ID+"-vectors",controller)
    out = invert(j,p,c["direct"])
    a.need(out.shape==(a.N,16) and np.isfinite(out).all(),"vectors")
    attempt.finish(primary=MAIN,alignment=MAP,wire=WIRE,probe=a.digest(c["direct"]),denied=DENY,
                   output=a.digest(out),vectors=out.tolist())


def audit():
    import cross_blind as b
    import score
    from cross_align import need,sha,digest
    check = json.loads((b.LAB/(ID+"-vectors.json")).read_bytes())
    rx,ref = b.read("receiver"),b.read("witness")
    need(check["wire"]==WIRE==rx["received"] and check["denied"]==DENY and
         check["probe"]==b.read("alignment")["control_arrays"]["direct"] and
         check["controller"]==sha(Path(__file__).read_bytes()) and check["resources"]["boots"]==0
         and check["alignment"]==MAP==sha(b.location("alignment").read_bytes()) and
         check["primary"]==MAIN==sha((b.LAB/(b.ID+".json")).read_bytes()),"binding")
    keys = {k:bytes.fromhex(v) for k,v in b.read("opening")["keys"].items()}
    x,order = b.source(keys)
    inv = np.argsort(order)
    out = np.asarray(check["vectors"],"<f8")
    need(digest(out)==check["output"] and sha(b.channel(x,order))==WIRE,"bytes")
    rows = {}
    for i,name in enumerate(b.KEYS):
        sl = slice(i*512,(i+1)*512)
        cand = out[inv[sl]]
        original = np.asarray(ref["arms"]["direct"])[inv[sl]]
        q = b.old.questions(b.derive(keys)[name],name)
        result,m = score.score(cand,q,x[sl])
        gold,g = score.score(original,q,x[sl])
        diff = np.linalg.norm(cand-original,axis=1)
        bound = np.linalg.norm(q,axis=2)*diff[:,None]
        # Allow extra headroom for finite-precision dot products.
        certified = abs(g)>bound+1.e-12
        flips = np.sign(g)!=np.sign(m)
        need(not (flips & certified).any(),"margin calculation")
        rows[name] = dict(diff_l2_max=float(diff.max()),minimum_margin=float(abs(g).min()),
                          sign_changes=int(flips.sum()),certified=int(certified.sum()),total=g.size,
                          correct=float(result[:,:24].sum()),native=float(gold[:,:24].sum()),
                          mse=float(np.square(cand-x[sl]).mean()))
    return dict(id=ID,controller=check["controller"],wire=WIRE,primary=MAIN,panels=rows,
                resources=check["resources"],receipt=sha((b.LAB/(ID+"-vectors.json")).read_bytes()))


if __name__=="__main__":
    if sys.argv[1]=="measure":
        measure(sys.argv[2])
    else:
        report = audit()
        blob = (json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        dest = Path(__file__).resolve().parent.parents[4]/"lab"/(ID+".json")
        if sys.argv[1:]==["seal"]:
            with dest.open("xb") as f:
                f.write(blob)
        if dest.read_bytes()!=blob:
            raise ValueError("report")
        print(report["panels"])
