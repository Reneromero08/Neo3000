"""Offline OP190 replay. No inference, CLI, hardware or provider access."""
import hashlib
from functools import lru_cache
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from verify import P, ROOT, check, accounting, qualify, validate_rows

PUBLIC='9f161c7203dd301564ef3a7a47e1dd96877aebe4'
BLIND='958eec64dc4c27910ce20cab5f6c647daa999728'
SEAL='HEAD'  # Resolve to this exact commit at reveal.
BANK='b08fe5f7dc82800eae7bab552b6975c2da3cf4ceb1be9d7df1c6b0850bad6bcd'
LAB=ROOT/'lab'
ARMS=['cpu']+[str(i) for i in range(11)]
# Test index, intervention, reference panel
CASES=[(i,0,'live') for i in range(8)]+[(3,1,'erased'),(1,2,'wrong'),(1,0,'live')]


def git(rev,path):
    return subprocess.check_output(['git','show',rev+':'+str(path)],cwd=ROOT)


def frozen():
    public=git(PUBLIC,'lab/mission.json')
    blind=git(BLIND,'lab/mission.json')
    q=(LAB/'op190-native.json').read_bytes()
    c=json.loads(public)
    check(c['stage']=='OP190' and c['mode']=='native' and c['claim']=='bounded-policy'
          and json.loads(blind)==dict(c,mode='blind',qualification=P.sha(q)),'scope')
    for p,h in c['sources'].items():
        name=(ROOT/p).resolve().relative_to(ROOT)
        data=git(BLIND,name)
        if str(name)=='src/models/qwen35.cpp':
            data=data.replace(b'\n',b'\r\n')
        check(P.sha(data)==h,str(name))
    check(P.sha((HERE/'policy.py').read_bytes())==c['policy'],'scoring source')
    check((HERE/'verify.py').read_bytes()==git(BLIND,(HERE/'verify.py').relative_to(ROOT)),
          'qualification verifier drift')
    record=json.loads(q)
    name=qualify(record,public)
    check(name=='isolated','qualification')
    return blind,record['public'][name]['heads']


def request(case,heads,owner,fault):
    # Independent reconstruction of both owners, request payload and boot envelope.
    raw=bytearray()
    state=owner
    for _ in range(4096):
        state=(1664525*state+1013904223)%(1<<32)
        raw.extend(state.to_bytes(4,'little'))
    pad=hashlib.shake_256(owner.to_bytes(4,'little')).digest(14336)
    padded=(int.from_bytes(raw,'little')^int.from_bytes(pad,'little')).to_bytes(16384,'little')
    first,ports,outputs=case
    body=struct.pack('<II',190,fault)+b''.join(x.tobytes() for x in [first,*ports])
    body+=bytes.fromhex(heads)+outputs+pad+bytes.fromhex(BANK)
    check(len(body)==34896,'packet size')
    packet=(b'HOLO140\0'+struct.pack('<IIII',1,190,0,34896)+hashlib.sha256(body).digest()
            +struct.pack('<II',owner,0)+body)
    return [P.sha(packet),BANK,P.sha(padded),P.sha(padded)],P.sha(raw)


def guest(r,i,case,heads,fault,reference):
    h,base=request(case,heads,19010+i,fault)
    v=r['vm']
    a=r['accounting']
    check(a['boots']==2 and int(a['memory_events']['high'])==0 and
          0<v['elapsed']<=a['elapsed'],'guest limits')
    seals=v['header']
    check(len(seals)==7 and seals[:4]==h and base!=h[2],'dirty return')
    check(seals[4]!=h[2] and seals[6] not in seals[2:6]
          and (seals[4]!=seals[5])==(fault==1),'intervention seal')
    for k in ('trace','final','scores','choices','consumed'):
        check(v[k]==reference[k],f'arm {i} {k}')
    check(len(set(v['trace']))==50,'repeated layer')
    receipt=dict(opcode=190,before=base,after=base,error=0)
    check(v['exit']==1 and receipt==v['receipt'],'owner')
    wire=(b'Q'+bytes.fromhex(''.join(seals+v['trace'])+v['final'])
          +struct.pack('<ffII',*v['scores'],*v['choices'])+bytes.fromhex(v['consumed'])
          +b'QEMU_JSON_BEGIN\n'+json.dumps(receipt,separators=(',',':')).encode()
          +b'\nQEMU_JSON_END\n')
    check(len(wire)==v['wire_bytes']==6159 and P.sha(wire)==v['wire_sha'],'serial')
    return v


def paired(panel,rows):
    # Count paired causal outcomes. Change just strength or just reply.
    strength=late=0
    for j in range(0,len(panel),8):
        for i,k in ((1,3),(6,4)):
            weak,strong=rows[j+i],rows[j+k]
            check(weak['late']==strong['late'],'late confound')
            strength+=int(weak['choices'][1]!=strong['choices'][1])
        for i in (0,4):
            a,b=rows[j+i:j+i+2]
            check(a['trace'][:25]==b['trace'][:25] and a['late']!=b['late'],'prior confound')
            late+=int(a['choices'][1]!=b['choices'][1])
    return dict(strength=strength,reply=late)


def shortcuts(panel):
    """Extra falsifier. Each coordinate must select a port before seeing its answer."""
    base,prior,late=P.AXES
    exact=np.zeros(len(base),int)
    biggest=0.
    for (x,ports,_),(p,t) in panel:
        a=(64*x.astype(float)-base)*prior
        b=64*np.where(a>0,ports[1],ports[0]).astype(float)*late
        biggest=max(biggest,float(abs(a-p).max()),float(abs(b-t).max()))
        correct=((a>0)==(p>0)) & ((np.where(abs(a)>1,a,b)>0)==(p+t>0))
        exact+=correct
    return dict(perfect=int((exact==len(panel)).sum()),worst=int(exact.min()),
                first=int(exact[0]),max_signal_error=biggest)


@lru_cache(maxsize=1)
def repairs():
    """Bind each retry to the first verified abort and the unchanged instrument."""
    original=git(BLIND,'lab/mission.json')
    c=json.loads(original)
    versions=subprocess.check_output(['git','rev-list','--reverse',BLIND+'..'+SEAL,
                                      '--','lab/mission.json'],cwd=ROOT,text=True).splitlines()
    out={}
    for rev in versions:
        raw=git(rev,'lab/mission.json')
        update=json.loads(raw)
        check(update['original']==P.sha(original) and update['mode']=='blind'
              and update['guest']=='5cb6afc9a43c336b59063ed4d92b0d0aacc80371cc1737d3f44fd8d8a72b72ab'
              and all(update[k]==c[k] for k in ('seed','qualification','policy','claim','stage')),
              'correction scope')
        changed={str((ROOT/path).resolve().relative_to(ROOT))
                 for path,h in c['sources'].items() if update['sources'][path]!=h}
        check(changed=={'scripts/neo_op190.py',str((HERE/'catcas.py').relative_to(ROOT)),
                        str((HERE.parent/'block/math32.h').relative_to(ROOT))},'changed mechanism')
        for path,h in update['sources'].items():
            name=(ROOT/path).resolve().relative_to(ROOT)
            if str(name) in changed:
                check(P.sha(git(rev,name))==h,'correction source drift')
        for key,v in update['aborts'].items():
            check(v==dict(opcode=190,error=11,before=v['before'],after=v['before']),'abort')
            check(key in ARMS[1:] and out.setdefault(key,(P.sha(raw),v))[1]==v,'changed abort')
        check(set(update['aborts'])==set(out),'lost abort')
    check(out,'missing aborts')
    return out


def verify(contract,heads,seed,records):
    check(P.sha(seed)==json.loads(contract)['seed'] and len(seed)==32,'seed')
    check(set(records)==set(ARMS),'missing arm')
    fixes=repairs()
    for key,r in records.items():
        if key in fixes:
            pin,abort=fixes[key]
            check(r['arm']=='r'+key and r['contract']==pin and
                  abort['before']==r['vm']['receipt']['before'],'replay binding')
        else:
            check(r['arm']==key and r['contract']==P.sha(contract),'binding')
        accounting(r)
    panel=list(P.panel(int.from_bytes(seed,'little'),8))
    cpu=records['cpu']
    check(cpu['accounting']['boots']==0,'native')
    for key in ('live','erased','wrong'):
        for r in cpu[key]:
            check(len(set(r['trace']))==50,'nonunique native trace')
            check(all(float(np.float32(s))==s and np.isfinite(s) for s in r['scores']),'FP32')
    counts=validate_rows(panel,dict(cpu,heads=heads))
    live=counts['live']
    gate=P.passes(live,64) and min(live['switch'],live['hold'])>=15
    gate=gate and live['switch']-counts['wrong']['switch']>=12
    runs=[guest(records[str(i)],i,panel[j][0],heads,f,cpu[k][j])
          for i,(j,f,k) in enumerate(CASES)]
    check(len({r['header'][2] for r in runs})==11,'reused owner')
    observed=P.assess(panel[:8],runs[:8])
    win=(observed['probe']==observed['correct']==8 and
         runs[9]['choices'][1]!=runs[1]['choices'][1])
    return dict(native=counts,native_pass=gate,guest=observed,guest_pass=win,
                original_complete=False,replayed=list(fixes),
                single_coordinate=shortcuts(panel),
                matched=paired(panel,cpu['live']),erasure_flips=sum(
                a['choices'][1]!=b['choices'][1] for a,b in zip(cpu['live'],cpu['erased'],strict=True)),
                guest_erasure_flip=runs[8]['choices'][1]!=runs[3]['choices'][1],
                guest_seconds=[round(r['elapsed'],2) for r in runs],
                decision='passed after repair' if gate and win else 'failed')


def load():
    import gzip
    seal_raw=(LAB/'op190-seal.json').read_bytes()
    check(seal_raw==git(SEAL,'lab/op190-seal.json'),'seal drift')
    check(P.sha(git(SEAL,'lab/mission.json')) in {t[0] for t in repairs().values()},
          'unrecognized correction')
    seal=json.loads(seal_raw)
    data=json.loads(gzip.decompress((LAB/'op190-blind.json.gz').read_bytes()))
    check(set(seal)==set(ARMS)|{'errors','packets'},'seal membership')
    check(set(seal['errors'])==set(repairs()),'error membership')
    for key,(_,abort) in repairs().items():
        receipt=dict(opcode=190,before=abort['before'],after=abort['after'],error=11)
        wire=(b'QEMU_JSON_BEGIN\n'+json.dumps(receipt,separators=(',',':')).encode()
              +b'\nQEMU_JSON_END\n')
        check(P.sha(wire)==seal['errors'][key],'original failure transcript')
    packets=[r['vm']['header'][0] for k,r in data['records'].items() if k!='cpu']
    check(len(set(packets))==11 and sorted(packets)==seal['packets'],'input archive')
    for key,r in data['records'].items():
        raw=json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        check(P.sha(raw)==seal[key],'receipt changed')
    return (*frozen(),bytes.fromhex(data['seed']),data['records'])


if __name__=='__main__':
    print(json.dumps(verify(*load()),indent=2))
