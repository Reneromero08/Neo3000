"""Offline byte-level audit. Require reference equality, tape continuity and isolated cuts."""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from catcas import ARMS, MODEL, PINS, check, digest, feedback, initial, owner, vector


def compare(a,b):
    u,v = [np.frombuffer(bytes.fromhex(x),'<f4') for x in (a,b)]
    return dict(different=int((u.view('<u4')!=v.view('<u4')).sum()),
                max_abs=float(np.max(np.abs(u-v))))


def verify(result,contract):
    kind = result['mode']
    params = json.loads(contract)
    check(result['contract']==digest(contract).hex() and params['mode']==kind
          and kind in ('bringup','qualify') and params['stage']=='OP188','contract')
    check(result['artifacts']==params['binaries']==PINS and result['model']==MODEL
          and result['controller']==params['controller']==digest((HERE/'catcas.py').read_bytes()).hex(),
          'source pins')
    arms = result['arms']
    wanted = set(ARMS) if kind=='qualify' else {'live'}
    check(set(arms)==wanted,'arms')
    cost=result['accounting']
    check(cost['boots']==1+len(wanted) and cost['swap']==cost['oom']==0 and
          cost['peak']<cost['max_bytes']==8<<30,'accounting')
    for name,arm in arms.items():
        seed,fault = ARMS[name]
        raw = owner(seed)
        pad = hashlib.shake_256(seed.to_bytes(4,'little')).digest(8192)
        dirty = digest(bytes(a^b for a,b in zip(raw,pad))+raw[8192:]).hex()
        seal = digest(raw).hex()
        check(arm['receipt']==dict(opcode=188,before=seal,after=seal,done=3,error=0)
              and arm['restored']==arm['dirty']==dirty!=seal,'return')
        last=dirty
        for i,row in enumerate(arm['rows']):
            check(len(bytes.fromhex(row['tape']))==64,'tape length')
            start,end=row['tape'][:64],row['tape'][64:]
            if i==1 and fault:
                check(start!=last and ((start==dirty)==(fault==1)),'intervention')
            else:
                check(start==last,'continuity')
            check(end!=start and end!=dirty,'write')
            last=end
    live=arms['live']['rows']
    counts={}
    for name,rows in [('native',result['native']),*((key,arm['rows']) for key,arm in arms.items())]:
        check(len(rows)==3,'positions')
        expected=initial(kind)
        counts[name]=[]
        for i,row in enumerate(rows):
            check(bytes.fromhex(row['x'])==expected,'latent feedback')
            expected=feedback(vector(bytes.fromhex(row['hidden'])))
            vector(bytes.fromhex(row['block']))
            counts[name].append({k:compare(row[k],live[i][k]) for k in ('block','hidden')})
        if name in ('erase','invert'):
            check(rows[0]==live[0] and rows[1]['x']==live[1]['x'],'confounded cut')
            check(all(rows[1][k]!=live[1][k] for k in ('block','hidden')),'dead state')
        else:
            check(all(r[k]==s[k] for r,s in zip(rows,live) for k in ('x','block','hidden')),
                  'precision failure '+str(counts[name]))
    return counts


if __name__=='__main__':
    print(json.dumps(verify(json.loads(Path(sys.argv[1]).read_bytes()),Path(sys.argv[2]).read_bytes()),
                     sort_keys=True))
