"""Offline custodian. No model, server, or remote control. Questions are drawn at opening."""
import hashlib
import hmac
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

import emitter
import train
import trial
import witness

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
LAB = ROOT/"lab"
N = trial.N//2
ID = trial.ID
KEYS = dict(shift="830d4a0ce3811fa2c34f1309e6e2912816f380f005d3bf575d2a579985c69aff",
            replica="b2a0beb2b2fcd86807654373fe2d322894dd5b559b3875f88f43c0e1eb86d2d7")
ROLES = dict(capture=emitter.ID+"-capture",fit=train.FIT,sender=ID+"-sender",
             receiver=ID+"-receiver",witness=ID+"-witness")
need,sha = trial.need,trial.sha


def stream(key,panel,kind):
    b = hmac.new(key,(ID+"/"+panel+"/"+kind).encode(),hashlib.sha256).digest()
    return np.random.default_rng(int.from_bytes(b,"little"))


def objects(key,panel):
    r = stream(key,panel,"objects")
    if panel=="shift":
        a = r.uniform(.10,1.90,(N,8))*r.choice([-1.,1.],(N,8))
        b = r.normal(0,.50,(N,8))
    elif panel=="replica":
        a = r.normal(0,1,(N,8))*np.linspace(.7,1.4,8)
        b = r.uniform(-.75,.75,(N,8))
    else:
        raise ValueError(panel)
    x = np.column_stack((a,b))
    return x/np.linalg.norm(x,axis=1,keepdims=True)


def questions(key,panel):
    r = stream(key,panel,"projections")
    idx = r.random((N,8)).argsort(1)
    axis = np.eye(16)[idx]*r.choice([-1.,1.],(N,8,1))
    pair = (axis + np.roll(axis,1,axis=1)*r.choice([-1.,1.],(N,8,1)))/np.sqrt(2)
    directions = r.normal(size=(N,16,16))
    directions[:,:8,8:] = 0.
    directions /= np.linalg.norm(directions,axis=2,keepdims=True)
    return np.concatenate([axis,pair,directions],axis=1)


def material(keys):
    need(set(keys)==set(KEYS) and all(len(k)==32 and sha(k)==KEYS[n] for n,k in keys.items()),"key opening")
    x = np.vstack([objects(keys[k],k) for k in KEYS]).astype("<f8")
    order = np.concatenate([stream(keys[k],k,"order").permutation(N)+i*N for i,k in enumerate(KEYS)])
    need(len(np.unique(x,axis=0))==len(x) and len(set(order))==len(x),"repetition")
    return x,order


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def frozen(path,rev):
    raw = git("show",rev+":"+path.relative_to(ROOT).as_posix())
    need(path.read_bytes()==raw and not path.is_symlink(),"uncommitted "+path.name)
    return raw


def seals(stage,rev):
    hashes = {}
    for name in ("PROTOCOL.md","emitter.py","decoder.py","train.py","trial.py",
                 "blind.py","score.py","witness.py","cut_build.json","cut_build.py"):
        hashes[name] = sha(frozen(HERE/name,rev))
    need(hashes["trial.py"]==witness.TRIAL and hashes["emitter.py"]==train.EMITTER and
         hashes["decoder.py"]==train.DECODER and hashes["train.py"]==trial.TRAINER,"software")
    for role,name in ROLES.items():
        raw = frozen(LAB/(name+".json"),rev)
        d = json.loads(raw)
        control = dict(capture="emitter",fit="train",sender="trial",receiver="trial",witness="witness")
        need(d["id"]==name and d["controller"]==hashes[control[role]+".py"] and "state" not in d,"unsealed")
        hashes[role] = sha(raw)
        if role=="fit":
            need(d["capture"]==hashes["capture"] and d["decoder"]==train.DECODER,"fit identity")
        if role in ("sender","receiver","witness"):
            need(d["fit"]==hashes["fit"],"model change")
        if role=="receiver":
            need(set(d["outputs"])==set(d["predictions"])=={"original","linear","residual","rotated","null"},
                 "arms")
            for k,v in d["predictions"].items():
                a = np.asarray(v,"<f8")
                need(a.shape==(1 if k=="null" else 2*N,16) and np.isfinite(a).all() and
                     sha(a.tobytes())==d["outputs"][k],"prediction bytes")
        if role=="witness":
            need(d["sender"]==hashes["sender"] and d["receiver"]==hashes["receiver"],"witness identity")
        if role==stage:
            return hashes
    raise ValueError(stage)


def read(role):
    return json.loads((LAB/(ROLES[role]+".json")).read_bytes())


def wire(x,order):
    d = read("sender")
    j = np.asarray(d["shared"],"<f8")
    need(d["inputs"]==sha(x.tobytes()) and j.shape==(2*N,32) and np.isfinite(j).all() and
         len(np.unique(j,axis=0))==len(j) and sha(j.tobytes())==d["repeat"] and
         sha(bytes(j.nbytes))==d["null"],"message")
    return j[order].tobytes()


def issue(stage,folder,output):
    rev = git("rev-parse","HEAD").decode().strip()
    locks = seals(dict(source="fit",wire="sender",open="witness")[stage],rev)
    keys = {k:(folder/k).read_bytes() for k in KEYS}
    x,order = material(keys)
    if stage=="open":
        need(output==LAB/(ID+"-opening.json") and read("receiver")["wire"]==sha(wire(x,order)) and
             read("witness")["order"]==sha(order.astype("<i8").tobytes()),"opening")
        blob = (json.dumps(dict(commit=rev,locks=locks,keys={k:v.hex() for k,v in keys.items()}),
                           sort_keys=True,indent=2)+"\n").encode()
    else:
        need(output.parent.name=="payload" and "Scratch" in output.parts and output.parent!=folder,"custody")
        blob = x.tobytes() if stage=="source" else wire(x,order)
    with output.open("xb") as f:
        f.write(blob)
    need(output.read_bytes()==blob,"custody write")
    print(stage,rev,sha(blob))


if __name__=="__main__":
    issue(sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
