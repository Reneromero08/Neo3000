"""Local keys and immutable packets for the new pre-attention trial."""
import hashlib
import hmac
import json
from pathlib import Path
import sys

import numpy as np

import capture as c
from custody import pack

COMMIT = "c2624ee703734566febc03d3ed912221fb25de51260b8662e0bece1c32949d2c"
ID = c.ID+"-entry"
LAB = Path(__file__).resolve().parents[5]/"lab"


def sample(key):
    c.need(len(key)==32 and c.sha(key)==COMMIT,"entry key")
    def seed(domain):
        value = hmac.new(key,(ID+"/"+domain).encode(),hashlib.sha256).digest()
        return np.random.default_rng(int.from_bytes(value,"little"))
    g,d = [c.objects(seed(name),c.N) for name in ["subject","decoy"]]
    q = seed("axes").random((c.N,8)).argsort(axis=1)[:,:2]
    order = seed("order").permutation(c.N)
    return g,d,q,order


def path(role):
    return LAB/(ID+"-"+role+".json")


def raw(key):
    g,d,q,_ = sample(key)
    return pack(g.tolist()),pack(dict(decoy=d.tolist(),q=q.tolist()))


def wire(key,s):
    order = sample(key)[3]
    live,off = [np.asarray(s[k],"<f8") for k in ("on","off")]
    c.need(live.shape==off.shape==(c.N,32) and np.isfinite(live).all() and not off.any(),"channel")
    return np.column_stack((live,off))[order].astype("<f8").tobytes()


def stage(name,directory):
    root = Path(directory)
    key = (root/"entry-key").read_bytes()
    if name=="prepare":
        goals,query = raw(key)
        files = dict(goals=goals,query=query)
    elif name=="wire":
        files = dict(wire=wire(key,json.loads(path("sender").read_bytes())))
    else:
        raise ValueError(name)
    for label,data in files.items():
        with (root/("entry-"+label)).open("xb") as stream:
            stream.write(data)
        print(label,c.sha(data))


if __name__=="__main__":
    stage(*sys.argv[1:])
