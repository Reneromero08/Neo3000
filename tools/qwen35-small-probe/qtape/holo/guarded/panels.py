"""Local key custodian. No neural code or remote execution."""
import hashlib
import hmac
import json
from pathlib import Path
import sys

import numpy as np
import position_sender as pos

LAB = Path(__file__).resolve().parents[5]/"lab"
ID = "neo-guarded-j-20261215"
KEYS = dict(shift="53c1185cff768895404c5061934aecd18546369725cc50526057364db034eccb",
            replica="60941e1c6ed35590dcef99f3d9492ebc66a2c1d140bc83e3f0dc3ebd7ad5c186")
N = 128
SENDER = "ce597f06e1aa141e16747034a18dfc8d2d8539b6a4c202a729dc80629dd9de4a"


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(role):
    return LAB/(ID+"-"+role+".json")


def draw(key, label):
    def rng(tag):
        s = hmac.new(key, (ID+"/"+label+"/"+tag).encode(), hashlib.sha256).digest()
        return np.random.default_rng(int.from_bytes(s,"little"))
    r = rng("objects")
    if label == "shift":
        signal = r.uniform(.10,1.90,(N,8))*r.choice([-1.,1.],(N,8))
        nuisance = r.normal(0,.5,(N,8))
    elif label == "replica":
        signal = r.normal(0,1,(N,8))*np.linspace(.7,1.4,8)
        nuisance = r.uniform(-.75,.75,(N,8))
    else:
        raise ValueError("panel")
    source = np.column_stack((signal,nuisance))
    source /= np.linalg.norm(source,axis=1,keepdims=True)
    order = rng("permutation").permutation(N)
    # Unordered pairs of subjects share both questions. Swapping the
    # object and holding its physical query fixed is an exact permutation.
    rq = rng("queries")
    axes = rq.random((N//2,8)).argsort(1)[:,:3]
    signs = rq.choice([-1.,1.], (N//2,3))
    terms = np.eye(16)[axes]*signs[:,:,None]
    q = np.stack((terms[:,0],(terms[:,1]+terms[:,2])/np.sqrt(2)), axis=1)
    q = np.repeat(q,2,axis=0)
    return source, order, q


def panel(key, name):
    need(len(key)==32 and sha(key)==KEYS[name], "opening")
    return draw(key,name)


def channel(d, order):
    x = np.asarray(d["shared"],"<f8")
    need(x.shape==(N,32) and np.isfinite(x).all() and len(np.unique(x,axis=0))==N, "channel")
    return x[order].tobytes()


def committed(role, rev="HEAD"):
    import subprocess
    f = record(role)
    frozen = subprocess.check_output(["git","show",rev+":lab/"+f.name], cwd=LAB.parent)
    d = json.loads(frozen)
    need(frozen==f.read_bytes() and d["id"]==f.stem and "resources" in d and
         "state" not in d, "unsealed role")
    return d, sha(frozen)


def positions(rev="HEAD"):
    record,h=committed("positions",rev)
    need(pos.proof(record,SENDER) and sha(Path(pos.__file__).read_bytes())==SENDER,
         "position conformance")
    return h


def bound(data, role, cal, proof):
    need(data["calibration"]==cal, "calibration binding")
    if role=="sender":
        need(data["controller"]==SENDER and data["study"]==pos.STUDY and
             data["positions"]==proof and data["capture"]["taps"]==pos.TAPS,
             "sender or position proof")
    else:
        need(role=="receiver" and data["controller"]==pos.STUDY, "receiver")


def issue(folder, name, stage, output):
    # Do not create a hidden evaluation panel before committing the calibration.
    # Do not deliver questions until both sender outputs are immutable Git objects.
    need(folder.resolve()!=output.resolve() and output.is_dir(), "separate disk output")
    calibration, cal = committed("calibration")
    proof=positions()
    need(calibration["count"]==512 and set(calibration["checks"])==set("BCD") and
         calibration["controller"]==pos.STUDY, "calibration")
    if stage=="deliver":
        for k in KEYS:
            sender,_ = committed(k+"-sender")
            bound(sender,"sender",cal,proof)
            need(sender["tape"]["programs"]==48, "sender")
    key = (folder/name).read_bytes()
    source, order, q = panel(key, name)
    if stage == "source":
        files = dict(source=source.astype("<f8").tobytes())
    elif stage == "deliver":
        d = json.loads(record(name+"-sender").read_bytes())
        need(d["inputs"] == sha(source.astype("<f8").tobytes()), "input seal")
        files = dict(channel=channel(d,order), queries=q.astype("<f8").tobytes())
    else:
        raise ValueError("stage")
    for tag, raw in files.items():
        with (output/(name+"-"+tag)).open("xb") as f:
            f.write(raw)
        print(tag,sha(raw))


def reveal(folder):
    # Open once, only after both complete prediction records are Git objects.
    import subprocess
    root = LAB.parent
    commit = subprocess.check_output(["git","rev-parse","HEAD"], cwd=root,text=True).strip()
    locks = {}
    calibration, cal = committed("calibration",commit)
    proof=positions(commit)
    need(calibration["controller"]==pos.STUDY,"controller")
    for name in KEYS:
        for role in ("sender","receiver"):
            p = record(name+"-"+role)
            data,h = committed(name+"-"+role,commit)
            bound(data,role,cal,proof)
            if role=="receiver":
                check_scores(data)
            locks[p.stem] = h
    keys = {k:(folder/k).read_bytes() for k in KEYS}
    need(all(sha(v)==KEYS[k] for k,v in keys.items()), "key")
    with record("opening").open("x") as f:
        json.dump(dict(commit=commit,locks=locks,keys={k:v.hex() for k,v in keys.items()}),
                  f,sort_keys=True,indent=2)
        f.write("\n")


def check_scores(data):
    need(set(data["scores"])==set("BCD"), "missing model")
    for arms in data["scores"].values():
        need(set(arms)=={"live","dense","null","rotate","late","severed","swap","cross"},
             "arm inventory")
        for a in [*arms.values(),data["donor"]]:
            need(np.shape(a)==(N,2) and np.isfinite(a).all(), "prediction grid")


if __name__ == "__main__":
    if sys.argv[1]=="reveal":
        reveal(Path(sys.argv[2]))
    else:
        issue(Path(sys.argv[2]),sys.argv[3],sys.argv[1],Path(sys.argv[4]))
