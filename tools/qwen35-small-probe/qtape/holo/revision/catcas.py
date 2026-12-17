"""OP190. No scoring of the blind set in this controller."""
from pathlib import Path
from types import ModuleType
from contextlib import contextmanager
import hashlib
import json
import os
import struct
import subprocess
import sys
import time

import numpy as np

RUNTIME='4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb'
BASE='3279087264f75b248db57d8cc41f6d15cd28d08d8da010583871cdc0b7cb2a58'
GUEST='5cb6afc9a43c336b59063ed4d92b0d0aacc80371cc1737d3f44fd8d8a72b72ab'
ORIGINAL='b65b753fabb0f0d2973e245cbe144d270bcb6f81ecb9c6175a826224832fc02b'
NATIVE='22cd74aa1dd95d5bfba78bf91d8b301ed7c6de42650e3e594754b239729d8d64'
OUT=Path('runs')
SECRET=OUT/'op190.seed'
QUAL=OUT/'op190-native.json'


def check(test, why):
    if not test:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def worker(api,rig):
    vm=rig.vm
    with vm['process']([str(api.pin('g-l189native',NATIVE)),'dense'],stderr=sys.stderr) as p:
        check(vm['read'](p,8)==struct.pack('<II',0xffffffff,1024),'native load')
        def step(pos,x):
            check(x.shape==(1024,) and x.dtype==np.dtype('<f4'),'input')
            vm['send'](p,struct.pack('<I',1024+(pos<<16))+x.tobytes())
            data=vm['read'](p,25*4096)
            check(np.isfinite(np.frombuffer(data,'<f4')).all(),'native')
            return (np.frombuffer(data[-4096:],'<f4'),
                    [sha(data[i:i+4096]) for i in range(0,len(data),4096)])
        yield step
        vm['send'](p,bytes(4))
        check(p.wait(timeout=30)==0 and not p.stdout.read(1),'native exit')


def qualify(step,P):
    heads=P.fit(step)
    panel=list(P.panel(19002,4))
    report={}
    pick=None
    for name,w in heads.items():
        live=[P.predict(step,x,w) for x,_ in panel]
        wrong=[P.predict(step,x,w,2) for x,_ in panel]
        erased=[P.predict(step,x,w,1) for x,_ in panel]
        counts=P.assess(panel,live)
        blocked=P.assess(panel,wrong)
        eligible=(P.passes(counts,len(panel)) and
                  counts['switch']-blocked['switch']>=6 and
                  all(a['trace'][:25]==b['trace'][:25]==c['trace'][:25]
                      for a,b,c in zip(live,wrong,erased,strict=True)))
        if eligible and pick is None:
            pick=name
        report[name]=dict(heads=w.tobytes().hex(),live=live,wrong=wrong,erased=erased,
                          counts=counts,blocked=blocked,eligible=eligible)
        print(name,counts,blocked,'eligible',eligible,flush=True)
    return dict(pick=pick,public=report)


def boot(rig,req,base,dirty,prior):
    WEIGHTS,IMAGE=prior.WEIGHTS,prior.IMAGE
    path=Path('runs')/('op190-'+sha(req)+'.holo')
    check(not path.is_symlink(),'request path')
    if not path.exists():
        rig.svc['durable_write'](path,req)
    check(path.read_bytes()==req,'packet')
    vm=rig.vm
    qdir=vm['QDIR']
    cmd=[str(vm['QEMU']),'-L',str(qdir),'-machine','pc,accel=tcg',
         '-m','1200M','-smp','1','-no-user-config','-nodefaults',
         '-display','none','-nic','none','-monitor','none','-serial','stdio',
         '-no-reboot','-device','isa-debug-exit,iobase=0xf4,iosize=0x04',
         '-kernel',rig.guest,'-initrd',str(path)+','+str(IMAGE)]
    rig.room()
    rig.boots+=1
    t=time.monotonic()
    result=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
             env=dict(os.environ,LD_LIBRARY_PATH=str(qdir.resolve())),timeout=990)
    elapsed=time.monotonic()-t
    data=result.stdout
    check(len(data)>5953 and data[:1]==b'Q',repr(data[:300]))
    header=[data[i:i+32].hex() for i in range(1,225,32)]
    check(header[:4]==[sha(req),WEIGHTS,dirty,dirty],'guest header')
    trace=[data[i:i+32].hex() for i in range(225,1825,32)]
    final=data[1825:5921]
    check(sha(final)==trace[-1] and np.isfinite(np.frombuffer(final,'<f4')).all(),'final')
    receipt,=rig.runner['decoded'](subprocess.CompletedProcess(cmd,result.returncode,data[5953:]))
    check(receipt==dict(opcode=190,before=base,after=base,error=0),'owner')
    s,t,a,b=struct.unpack_from("<ffII",data,5921)
    return dict(scores=[s,t],choices=[a,b],consumed=data[5937:5953].hex(),header=header,trace=trace,final=final.hex(),receipt=receipt,elapsed=elapsed,
                wire_sha=sha(data),wire_bytes=len(data),exit=result.returncode)


def main(mode,commitment,arm):
    p=Path('bin')/('g-runtime-'+RUNTIME[:14])
    src=p.read_bytes()
    check(not p.is_symlink() and sha(src)==RUNTIME and __debug__,'runtime')
    api=ModuleType('api')
    exec(compile(src,str(p),'exec'),api.__dict__)
    rig=api.Rig()
    prior=api.load('g-l189controller',BASE)
    c=json.loads(api.pin('g-r190contract',commitment).read_bytes())
    check(Path(__file__).resolve()==api.pin('g-r190controller',c['controller']).resolve()
          and c['mode']==mode and c['stage']=='OP190' and c['guest']==GUEST
          and NATIVE==prior.PINS['native'],'identity')
    P=api.load('g-r190policy',c['policy'])
    check(mode=='blind' and c['original']==ORIGINAL and arm.startswith('r')
          and arm[1:] in c['aborts'],'only failed packets')
    original=OUT/('op190-'+arm[1:])
    check(original.with_suffix('.started').read_text()==ORIGINAL
          and not original.with_suffix('.json').exists(),'original completion')
    seed=SECRET.read_bytes()
    check(len(seed)==32 and sha(seed)==c['seed'],'seed')
    name=OUT/('op190-'+arm)
    with name.with_suffix('.started').open('xb') as ticket:
        ticket.write(commitment.encode())
    prior.prepare(False)
    result=dict(contract=commitment,arm=arm,numpy=np.__version__)
    if mode=='native':
        with worker(api,rig) as step:
            result.update(qualify(step,P))
    else:
        data=QUAL.read_bytes()
        check(sha(data)==c['qualification'],'qualification')
        q=json.loads(data)
        chosen=q['public'][q['pick']]
        check(chosen['eligible'],'not qualified')
        w=np.frombuffer(bytes.fromhex(chosen['heads']),'<f4').reshape(2,1025)
        cases=[x for x,_ in P.panel(int.from_bytes(seed,'little'),8)]
        if arm=='cpu':
            with worker(api,rig) as step:
                for fault,key in enumerate(('live','erased','wrong')):
                    result[key]=[P.predict(step,x,w,fault) for x in cases]
        else:
            i=int(arm[1:])
            index,fault=(i,0) if i<8 else [(3,1),(1,2),(1,0)][i-8]
            req,b,d=P.packet(cases[index],w,19010+i,fault,prior)
            old=OUT/('op190-'+sha(req)+'.holo')
            check(not old.is_symlink() and old.read_bytes()==req,'original packet bytes')
            check(c['aborts'][str(i)]==dict(opcode=190,before=b,after=b,error=11),'fault receipt')
            rig.guest=str(api.pin('g-r190guest',GUEST))
            listing,_=rig.call(42,b'',17,42)
            check([m['op'] for m in listing['modules']].count(190)==1,'registry')
            result['vm']=boot(rig,req,b,d,prior)
    result['accounting']=rig.accounting()
    data=api.encode(result)
    rig.svc['durable_write'](name.with_suffix('.json'),data)
    print(arm,sha(data),flush=True)


if __name__=='__main__':
    main(*sys.argv[1:])
