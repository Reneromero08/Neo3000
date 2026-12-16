"""Emit a read-only CatCAS numerical diagnostic on stdin. No guest or server."""
import json
from pathlib import Path
import sys

import numpy as np

from study import PACKET, custody, require, sha256


def program(i):
    require(i == 'rest' or 0 <= int(i) < 1024, 'primary batch')
    indices = ([x for x in range(0, 1024, 16) if x != 320] if i == 'rest'
               else [int(i)//16*16])
    with np.load(custody.path('taps.npz')) as t:
        key = bytes.fromhex(json.loads(custody.path('opening.json').read_bytes())['probe'])
        blob = custody.arrange(t, t['terminal'], key)[0]['neural']
    require(sha256(blob).hexdigest() == PACKET, 'packet')
    here = Path(__file__).resolve().parent
    loader = (here.parent/'minilm.py').read_bytes()
    require(sha256(loader).hexdigest() == 'e1768991abc183e4e5091538602a27a921b309bb7229220ea3cbab198e5a698b', 'loader')
    delta = (here/'delta.py').read_bytes()
    print('jobs = [')
    for begin in indices:
        data = blob[begin*384:(begin+16)*384]
        print(f'({begin},bytes.fromhex("{data.hex()}")),')
    print(']')
    print(loader.decode())
    print(delta.decode())
    print(BODY)


BODY = '''
import os, types, platform, resource
from hashlib import sha256
if os.getuid()!=1000 or platform.node()!='catcas':
    raise ValueError("host")

def pinned(name, sha):
    p = Path(name)
    if p.is_symlink() or sha256(p.read_bytes()).hexdigest()!=sha:
        raise ValueError(name)
    return p

bridge=pinned("bin/g-bridge-57d6e888ef7225","57d6e888ef7225c174d1d4907aa5282057dd95d2d0682dfeb670cb05f29f0d15")
core=types.ModuleType("core")
exec(compile(bridge.read_bytes(),str(bridge),"exec"),core.__dict__)
CHECKPOINT="78c0197b6159d92658e319bc1d72e4c73a9a03dd03815e70e555c5ef05615658"
w=weights("bin/g-mpnet-78c0197b6159d9")
with np.load(pinned("relay/neo-jdonor-20261215-map.npz","85b38f1ef61ec2f3203c245bec07f47c7dc0ad17513f110dceb585e9e37d5ed5")) as f:
    mapping=dict(f)
with np.load(pinned("relay/neo-guarded-j-20261215-parameters.npz","925d774f7edf3f38d9447b4bede334e0814022579031b454b7d8f446ea01cecd")) as f:
    coef=f["Dw"]
def compare(job):
    begin,rows=job
    panel=np.frombuffer(rows,"<f8").reshape(16,48)
    camera=np.random.default_rng(169730).normal(0,.04,(16,768))
    packet=core.pair(core.lift(panel[:,:32],mapping),core.query(w,lambda v:(v@camera).astype("<f4"),panel[:,32:]))
    full=core.finish(w,packet)
    baseline=core.read(full,coef)
    y=receive(core,w,packet)
    pred=score(core,y,coef)
    with np.load(pinned("relay/neo-infinity-cross-167-neural-out.npz","68609243f3db740851f5d3c5fdaa80683786cab751e3edde480c6a5483202a9b")) as f:
        saved=f["score"][begin:begin+16]
        states=f["states"][begin:begin+16]
    same=sum(sha256(a.tobytes()).digest()==b.tobytes() for a,b in zip(full[:,1].reshape(16,2,768),states))
    print(json.dumps(dict(begin=begin,count=16,packet=sha256(rows).hexdigest(),numpy=np.__version__,
                          matched_archived_states=same,archive_dense_max=float(abs(saved-baseline).max()),
                          archive_candidate_max=float(abs(saved-pred).max()),score_max_abs=float(abs(pred-baseline).max()),
                          state_max_abs=float(abs(y-full[:,1]).max()),sign_changes=int(sum(np.signbit(pred)!=np.signbit(saved))),
                          binary32_changes=int(sum(pred.astype("f4")!=saved.astype("f4"))),
                          peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),allow_nan=False),flush=True)
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=min(5,len(jobs))) as pool:
    list(pool.map(compare,jobs))
'''

if __name__ == '__main__':
    program(sys.argv[1])
