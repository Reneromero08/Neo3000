"""Replay frozen OP189 receipts without importing the controller or model."""
from hashlib import sha256, shake_256
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PREFIX = ROOT/'lab'
MODEL = 'cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5'
BANK = 'b08fe5f7dc82800eae7bab552b6975c2da3cf4ceb1be9d7df1c6b0850bad6bcd'
SERVICE = '4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb'
# First legitimate divergence in the ordered list of 2 x (24 + 1) hashes.
FIRST = dict(live=50, recurrent=47, keys=28, feedback=25, rescue=50)


def require(test, reason):
    if not test:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def source(rev, path):
    name = (ROOT/path).resolve().relative_to(ROOT)
    data = subprocess.check_output(['git','show',rev+':'+str(name)],cwd=ROOT)
    return data.replace(b'\n',b'\r\n') if str(name)=='src/models/qwen35.cpp' else data


def frozen(rev):
    data = source(rev,'lab/mission.json')
    c = json.loads(data)
    require(c['stage']=='OP189' and c['layers']==24 and c['passes']==2 and
            c['claim']=='placement-only' and c['mode'] in ('bringup','qualify'),'scope')
    for p,h in c['sources'].items():
        require(digest(source(rev,p))==h,p)
    require(digest(source(rev,HERE/'catcas.py'))==c['controller'],'controller hash')
    return data


def expected(kind,arm):
    seed = 18902 if arm=='rescue' else 18901
    fault = dict(live=0,recurrent=1,keys=2,feedback=3,rescue=0)[arm]
    state=seed
    words=[]
    for _ in range(4096):
        state=(state*1664525+1013904223)%(2**32)
        words.append(state)
    base=struct.pack('<4096I',*words)
    owner=shake_256(seed.to_bytes(4,'little')).digest(14336)
    padded=(int.from_bytes(base,'little')^int.from_bytes(owner,'little')).to_bytes(16384,'little')
    rng=np.random.default_rng(18900 if kind=='bringup' else 18903)
    x=(rng.standard_normal(1024)*2**-6).astype('<f4').tobytes()
    body=struct.pack('<II',189,fault)+x+owner+bytes.fromhex(BANK)
    require(len(body)==18472,'unexpected request size')
    request=(b'HOLO140\0'+struct.pack('<IIII',1,189,0,18472)+sha256(body).digest()+
             struct.pack('<II',seed,0)+body)
    return [digest(request),BANK,digest(padded),digest(padded)],digest(base)


def verify(data, results):
    c=json.loads(data)
    kind=c['mode']
    require(set(results)==({'live'} if kind=='bringup' else set(FIRST)),'incomplete arms')
    live=results['live']
    oracle=live['reference']
    require(len(oracle)==len(set(oracle))==50,'missing or repeated boundaries')
    require(digest(bytes.fromhex(live['reference_final']))==oracle[-1],'native output')
    if kind=='bringup':
        require(live['scalar']==oracle,'scalar mismatch')
    metrics={}
    for arm,r in results.items():
        require(r['mode']==kind and r['arm']==arm and r['contract']==digest(data)
                and r['controller']==c['controller'] and r['binaries']==c['binaries']
                and r['model']==MODEL and r['runtime']==SERVICE,'binding')
        require(arm=='live' or {'reference','reference_final','scalar'}.isdisjoint(r),'teacher')
        a=r['accounting']
        require(a['boots']==2 and a['swap']==a['oom']==0 and
                a['peak']<a['high_bytes']==6<<30 and a['max_bytes']==8<<30
                and int(a['memory_events']['high'])==0,'resource bounds')
        head,base=expected(kind,arm)
        v=r['vm']
        h=v['header']
        require(len(h)==7 and h[:4]==head and h[2]!=base,'boot or dirty return')
        require(h[4]!=h[2] and h[6] not in (h[2],h[4],h[5]),'state did not change')
        require((h[4]==h[5])==(FIRST[arm]==50),'intervention seal')
        if arm!='rescue':
            require(h[4]==live['vm']['header'][4],'first-pass bank confounded')
        else:
            require(h[4]!=live['vm']['header'][4],'same owner')
        trace=v['trace']
        require(len(trace)==50 and len(set(trace))==50,'bad trace')
        first=next((j for j in range(50) if trace[j]!=oracle[j]),50)
        require(first==FIRST[arm],'wrong first divergence '+arm+' at '+str(first))
        end=bytes.fromhex(v['final'])
        require(len(end)==4096 and digest(end)==trace[-1],'vector size or hash')
        out=np.frombuffer(end,'<f4')
        ref=np.frombuffer(bytes.fromhex(live['reference_final']),'<f4')
        require(np.isfinite(out).all() and ((end==ref.tobytes())==(first==50)),'final equality')
        changed=int(np.sum(out.view('<u4')!=ref.view('<u4')))
        require(changed==0 or np.any(out!=ref),'signed zero alone')
        receipt=dict(opcode=189,before=base,after=base,error=0)
        require(v['receipt']==receipt and v['exit']==1,'base return or exit')
        wire=(b'Q'+b''.join(bytes.fromhex(s) for s in h+trace)+end+b'QEMU_JSON_BEGIN\n'+
              json.dumps(receipt,separators=(',',':')).encode()+b'\nQEMU_JSON_END\n')
        require(v['wire_bytes']==len(wire) and v['wire_sha']==digest(wire),'serial transcript')
        metrics[arm]=dict(first=first,changed=changed,max_abs=float(np.max(np.abs(out-ref))),
                          l2_relative=float(np.linalg.norm(out-ref)/np.linalg.norm(ref)),
                          guest_s=round(v['elapsed'],2),peak=a['peak'])
    return metrics


def load(kind):
    return {arm:json.loads((PREFIX/f'neo-loop-189-{arm}.json').read_bytes())
            for arm in FIRST} if kind=='qualify' else {
                'live':json.loads((PREFIX/'neo-loop-189-bringup.json').read_bytes())}


if __name__=='__main__':
    for rev in sys.argv[1:] or ['a98f157e515a3dad1d596afcf3e493e3b5baaee2',
                               'f95a5940f93c508d342ba7a4bf1ad9ebd1bbc2bf']:
        raw=frozen(rev)
        print(json.dumps(verify(raw,load(json.loads(raw)['mode'])),sort_keys=True))
