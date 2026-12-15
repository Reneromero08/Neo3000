"""Local only. Domain-separated test inputs, opaque wire, then key opening."""
from pathlib import Path
import hashlib
import hmac
import json
import sys
import numpy as np

import capture as c

COMMIT = "eaadfb110522969909204daa8105b4b323c210ff4a90720a36396d19dcad91b8"


def generate(key):
    c.need(len(key)==32 and c.sha(key)==COMMIT,"commitment")
    def rng(name):
        s = hmac.digest(key,(c.ID+"/"+name).encode(),"sha256")
        return np.random.default_rng(int.from_bytes(s,"little"))
    x = c.objects(rng("subject"),c.N)
    d = c.objects(rng("decoy"),c.N)
    q = np.argsort(rng("axes").random((c.N,8)),axis=1)[:,:2]
    order = rng("order").permutation(c.N)
    return x,d,q,order


def pack(data):
    return json.dumps(data,separators=(",",":"),allow_nan=False).encode()+b"\n"


def inputs(key):
    x,d,q,order = generate(key)
    cal = c.training()
    c.need(len(np.unique(np.vstack((x,d,cal)),axis=0))==2*c.N+len(cal),"subjects")
    return pack(x.tolist()),pack(dict(decoy=d.tolist(),q=q.tolist())),pack(x[order].tolist())


def message(key,sender):
    order = generate(key)[3]
    # No subject IDs, query, answer, elapsed time, control flags or hidden states.
    on = np.asarray(sender["on"],"<f8")
    c.need(on.shape==(c.N,256) and np.isfinite(on).all(),"live")
    c.need(np.array_equal(sender["off"],np.zeros((c.N,32))),"disabled")
    return np.column_stack((on,sender["off"]))[order].astype("<f8").tobytes()


def emit(stage,store):
    root = Path(store)
    key = (root/"key").read_bytes()
    a,b,g = inputs(key)
    if stage=="prepare":
        files = {"goals":a,"query":b}
    elif stage=="wire":
        files = {"wire":message(key,json.loads((Path("lab")/(c.ID+"-sender.json")).read_bytes()))}
    elif stage=="native":
        files = {"native":g}
    else:
        raise ValueError(stage)
    for name,raw in files.items():
        with (root/name).open("xb") as f:
            f.write(raw)
        print(name,c.sha(raw))


if __name__=="__main__":
    emit(*sys.argv[1:])
