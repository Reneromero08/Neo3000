"""Local coordinator. Only the source packet leaves before the sender seal."""
import hashlib
import hmac
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[4]/"lab"
sys.path.insert(0,str(HERE.parent/"jspace"))
import capture as c

ID="neo-v15-j-20261215"
COMMIT="99301b9477bdac8bb0fb47ec75af2c266a8dd6a990f018a780cdc5cc3b4105f4"


def path(role):
    return LAB/(ID+"-"+role+".json")


def pack(x):
    return json.dumps(x,separators=(",",":"),allow_nan=False).encode()+b"\n"


def panel(key):
    c.need(len(key)==32 and c.sha(key)==COMMIT,"opening")
    def rng(domain):
        z=hmac.new(key,(ID+"/"+domain).encode(),hashlib.sha256).digest()
        return np.random.default_rng(int.from_bytes(z,"little"))
    subjects=c.objects(rng("objects"),128)
    axes=rng("questions").random((128,8)).argsort(axis=1)[:,:2]
    order=rng("permutation").permutation(128)
    return subjects,axes,order


def wire(sender,order):
    z=np.asarray(sender["shared"],"<f8")
    off=np.asarray(sender["off"],"<f8")
    c.need(z.shape==off.shape==(128,32) and np.isfinite(z).all() and not off.any(),"emission")
    return np.column_stack((z,off))[order].astype("<f8").tobytes()


def prepare(stage,directory):
    k=Path(directory)
    g,q,idx=panel((k/"key").read_bytes())
    if stage=="source":
        files={"source":pack(g.tolist())}
    elif stage=="deliver":
        files={"wire":wire(json.loads(path("sender").read_bytes()),idx),"query":pack(q.tolist())}
    else:
        raise ValueError(stage)
    for name,raw in files.items():
        with (k/name).open("xb") as out:
            out.write(raw)
        print(name,c.sha(raw))


if __name__=="__main__":
    prepare(*sys.argv[1:])
