"""Local key custody. No model forward. Issue objects, then shuffled messages, then openings."""
import hashlib
import hmac
import json
from pathlib import Path
import re
import sys

import numpy as np

import blind as old
import cross_align as a
import cross_run as run
import cross_replay as replay

from cross_align import ID,N,need,sha,digest

LAB = old.LAB
HERE = old.HERE
BASE = "e9ea2a39d30b905d349d2512d60618e89c0b3a3f"
KEYS = dict(shift="cc063431067ab68a8a15d45176764ac682aa87c5d715115a6734d4c55903fea4",
            replica="d9b15e5202a13e7e79dfa8fe48974e8473c8f3c0d1277e78e012049e27075c87")
PRIOR = ("decoder.py","train.py","trial.py","witness.py","emitter.py","blind.py","score.py","test_evidence.py")
FILES = ("DONOR.md","cross_align.py","cross_run.py","cross_replay.py","cross_blind.py","cross_score.py")
ROLES = ("alignment","sender","qref","receiver","witness")


def location(role):
    return LAB/(ID+"-"+role+".json")


def read(role):
    return json.loads(location(role).read_bytes())


def verify_role(d,role,h):
    which = {"alignment":"cross_align.py","witness":"cross_replay.py"}.get(role,"cross_run.py")
    need(d["id"]==ID+"-"+role and d["controller"]==h[which] and d["fit"]==a.FIT and
         d["package"]==a.PACKAGE and "state" not in d,"unsealed "+role)
    if role!="alignment":
        need(d["alignment"]==h["alignment"],"alignment seal")
    if role in ("qref","sender","receiver"):
        need(d["decoder"]==a.DECODER and d["receiver"]==a.TRIAL,"receiver changed")
    if role in ("receiver","witness"):
        groups = dict(predictions={"residual","linear","original","null","rotated"}) if role=="receiver" else dict(
            dense={"residual","linear","original"},arms={"raw_inverse","qwen","direct","raw_aligned","unaligned","wrong_pair"})
        for group,arms in groups.items():
            need(set(d[group])==arms,"arm inventory")
            for k,values in d[group].items():
                v = np.asarray(values,"<f8")
                need(v.shape==(1 if k=="null" else N,16) and np.isfinite(v).all(),"prediction")
                if role=="receiver":
                    need(digest(v)==d["outputs"][k],"prediction hash")
    if role=="witness":
        need(all(d[r]==h[r] for r in ("sender","receiver","qref")),"witness dependency")


def seals(stage,rev):
    need(re.fullmatch("[0-9a-f]{40}",rev) and old.git("merge-base",BASE,rev).decode().strip()==BASE,"revision")
    result = {name:sha(old.frozen(HERE/name,rev)) for name in FILES}
    for name in PRIOR:
        raw = old.frozen(HERE/name,BASE)
        need(old.frozen(HERE/name,rev)==raw,"prior module "+name)
        result[name] = sha(raw)
    f = old.frozen(LAB/"neo-janchors-20261215-fit.json",BASE)
    need(sha(f)==a.FIT and json.loads(f)["weights"]==a.PACKAGE and result["decoder.py"]==a.DECODER
         and result["trial.py"]==a.TRIAL and result["witness.py"]==replay.OLD
         and result["cross_align.py"]==run.ALIGN and result["cross_run.py"]==replay.RUN,"frozen code")
    for role in ROLES:
        raw = old.frozen(location(role),rev)
        verify_role(json.loads(raw),role,result)
        result[role] = sha(raw)
        if role==stage:
            return result
    raise ValueError(stage)


def derive(keys):
    need(set(keys)==set(KEYS) and all(len(v)==32 and sha(v)==KEYS[k] for k,v in keys.items()),"commitment")
    return {n:hmac.new(keys[n],(ID+"/"+n).encode(),hashlib.sha256).digest() for n in KEYS}


def source(keys):
    sub = derive(keys)
    x = np.vstack([old.objects(sub[k],k) for k in KEYS]).astype("<f8")
    mix = hmac.new(sub["shift"],sub["replica"]+b"/joint-permutation",hashlib.sha256).digest()
    order = np.random.default_rng(int.from_bytes(mix,"little")).permutation(N).astype("<i8")
    need(len(np.unique(x,axis=0))==N and len(set(order))==N,"duplicates")
    return x,order


def channel(x,order):
    s = read("sender")
    y = np.asarray(s["shared"],"<f8")
    need(s["inputs"]==read("qref")["inputs"]==digest(x) and y.shape==(N,32) and
         len(np.unique(y,axis=0))==N and np.isfinite(y).all(),"paired source")
    return y[order].tobytes()


def issue(stage,folder,output):
    rev = old.git("rev-parse","HEAD").decode().strip()
    locks = seals(dict(source="alignment",wire="qref",open="witness")[stage],rev)
    keys = {k:(folder/k).read_bytes() for k in KEYS}
    x,order = source(keys)
    if stage=="open":
        need(output==location("opening") and read("receiver")["received"]==sha(channel(x,order))
             and read("witness")["order"]==digest(order),"opening")
        raw = (json.dumps(dict(commit=rev,locks=locks,keys={k:v.hex() for k,v in keys.items()}),
                          sort_keys=True,indent=2)+"\n").encode()
    else:
        need(output.parent.name=="payload" and "Scratch" in output.parts and output.parent!=folder,"custody")
        raw = x.tobytes() if stage=="source" else channel(x,order)
    with output.open("xb") as f:
        f.write(raw)
    need(output.read_bytes()==raw,"file")
    print(stage,rev,sha(raw))


if __name__=="__main__":
    issue(sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
