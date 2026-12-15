"""Custodian. No model imports. Source labels never enter a receiver job."""
import hashlib
import json
from pathlib import Path
import secrets
import sys
import numpy as np

ID = "neo-q38-20261215"
LAB = Path(__file__).resolve().parents[5]/"lab"
ARCH = (12,24,24)
DELTA = (.12,.12,.06)
ARC = (.20,.20,.10)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def write(path,d):
    with path.open("x") as f:
        json.dump(d,f,allow_nan=False,sort_keys=True,indent=2)
        f.write("\n")


def design(key):
    rng = np.random.default_rng(int.from_bytes(key,"little"))
    rows, labels = [], []
    for panel,n in enumerate(ARCH):
        block=[]
        for case in range(n):
            # Isotropic ordered frame. For a crossing pair swap the same two directions.
            q,r = np.linalg.qr(rng.normal(size=(16,3)))
            x,u,v=(q*np.sign(np.diag(r))).T
            for axis,(t,w) in enumerate(((u,v),(v,u))):
                a = (np.arange(8)-3)[:,None]*ARC[panel]
                base = x*np.cos(a)+t*np.sin(a)
                z = np.tile(base,(5,1,1))
                z[1:,3] = x*np.cos(DELTA[panel])+np.stack([t,-t,w,-w])*np.sin(DELTA[panel])
                perm=np.r_[0,1+rng.permutation(4)]
                block.append((z[perm],(panel,case,axis,*np.argsort(perm))))
        for i in rng.permutation(len(block)):
            row,tag=block[i]
            rows.append(row)
            labels.append(tag)
    return np.array(rows,dtype="<f8"), np.asarray(labels)


def main(root):
    key=secrets.token_bytes(32)
    x,_=design(key)
    with (root/"key").open("xb") as f:
        f.write(key)
    with (root/"source").open("xb") as f:
        f.write(x.tobytes())
    write(LAB/(ID+"-design.json"),dict(id=ID,secret=sha(key),input=sha(x.tobytes()),
          shape=x.shape,design=sha(Path(__file__).read_bytes()),numpy=np.__version__))


if __name__=="__main__":
    main(Path(sys.argv[1]))
