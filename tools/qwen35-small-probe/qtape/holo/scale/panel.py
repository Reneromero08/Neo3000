"""A label-free input stream and a separate, fixed evaluation key."""
import gzip
import hashlib
import json
import os
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
MODELS={'08': ('Qwen3.5-0.8B-BF16.gguf',1024,'cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5'),
        '2': ('Qwen3.5-2B-BF16.gguf',2048,'dc11be2ca4519954a3e4b013ef59497b5522209987d67891851113eda89619f1')}
N,C=800,500


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def data():
    raw=Path(os.environ['DIGITS']).read_bytes()
    check(sha(raw)=='09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22','digits')
    d=np.loadtxt(gzip.decompress(raw).splitlines(),delimiter=',')
    rng=np.random.default_rng(17539)
    parts=[]
    for lo,hi,n in [(278,1200,50),(1200,len(d),30)]:
        selection=np.concatenate([rng.choice(np.flatnonzero(d[lo:hi,-1]==i)+lo,n,replace=False) for i in range(10)])
        parts.append(rng.permutation(selection))
    ix=np.concatenate(parts)
    x=d[ix,:64]
    check(len(np.unique(x,axis=0))==N,'duplicates')
    x=x-x[:C].mean(0)
    x=x/np.linalg.norm(x,axis=1,keepdims=True)
    return x,d[ix,-1].astype(int),ix


def maps(x,width):
    # Repeated signed permutations are orthogonal before a common scalar.
    for seed in (13013,29021):
        rng=np.random.default_rng(seed+width)
        blocks=[x[:,rng.permutation(64)]*rng.choice([-1,1],64) for _ in range(width//64)]
        yield (np.concatenate(blocks,axis=1)*0.15).astype('<f4')


def inputs(which,mode):
    if mode=='text':
        return (HERE/'passages.txt').read_bytes()
    check(mode=='digits','mode')
    return b''.join(y.tobytes() for y in maps(data()[0],MODELS[which][1]))


def identity():
    x,y,ix=data()
    return dict(models=MODELS,numpy=np.__version__,key=sha(np.stack([ix,y]).astype('<i4').tobytes()),
                frames={m:sha(inputs(m,'digits')) for m in MODELS},text=sha(inputs('08','text')))


if __name__=='__main__':
    print(json.dumps(identity(),indent=2))
