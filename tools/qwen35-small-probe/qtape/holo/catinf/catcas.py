"""Pinned CatCAS OP195 CATINF controller. Input is closed before compute.

Modes 0..3 are the guest request modes. The loop native reference final
vector is reused only to report a relative L2 deviation, never as a claim
of bit parity.
"""
from pathlib import Path
import hashlib
import json
import os
import struct
import subprocess
import sys
import time
from types import ModuleType

import numpy as np

# The CATINF guest hash is produced by catinf/build.py and must be pinned here
# after that build. Native/scalar pins are the existing loop/ references.
PINS = dict(guest='PENDING_CATINF_BUILD_GUEST_SHA256',
            native='22cd74aa1dd95d5bfba78bf91d8b301ed7c6de42650e3e594754b239729d8d64',
            scalar='ee2f5f568686afb71f70ecfa7acdd14a008d255378677727c1ac4235144c050d')
RUNTIME = '4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb'
MODEL = 'cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5'
WEIGHTS = 'b08fe5f7dc82800eae7bab552b6975c2da3cf4ceb1be9d7df1c6b0850bad6bcd'
GGUF = Path('models/Qwen3.5-0.8B-BF16.gguf')
IMAGE = Path('runs')/('loop-'+WEIGHTS+'.bin')
PREFIX = 72<<20
STAGE = 'CATINF'
ARMS = {str(m):(18901,m) for m in range(4)}


def check(test, why):
    if not test:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def initial(mode):
    rng = np.random.default_rng(18900 if mode=='bringup' else 18903)
    return (rng.standard_normal(1024)/64).astype('<f4').tobytes()


def owner(seed):
    data = bytearray()
    for _ in range(4096):
        seed = (1664525*seed+1013904223)&0xffffffff
        data.extend(struct.pack('<I',seed))
    return bytes(data)


def packet(mode, arm):
    seed, request_mode = ARMS[arm]
    raw = owner(seed)
    body = struct.pack('<II',195,request_mode)+initial(mode)+bytes.fromhex(WEIGHTS)
    header = struct.pack('<8s4I32s2I',b'HOLO140',1,195,0,len(body),
                         bytes.fromhex(sha(body)),seed,0)
    return header+body, sha(raw)


def prepare(create):
    with GGUF.open('rb') as f:
        check(hashlib.file_digest(f,'sha256').hexdigest()==MODEL,'GGUF')
        check(not IMAGE.is_symlink(),'image path')
        if create and not IMAGE.exists():
            f.seek(10961696+508559360)
            with IMAGE.open('xb') as out:
                out.seek(PREFIX)
                while chunk:=f.read(1<<20):
                    out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
            IMAGE.chmod(0o400)
    with IMAGE.open('rb') as f:
        check(IMAGE.stat().st_size==PREFIX+997223680,'image length')
        f.seek(PREFIX)
        check(hashlib.file_digest(f,'sha256').hexdigest()==WEIGHTS,'weight image')


def native(rig, exe, mode):
    vm=rig.vm
    rows=[]
    x=initial(mode)
    with vm['process']([str(exe),'dense'],stderr=sys.stderr) as p:
        check(vm['read'](p,8)==struct.pack('<II',0xffffffff,1024),'native load')
        for pos in range(2):
            vm['send'](p,struct.pack('<I',1024+(pos<<16))+x)
            for i in range(25):
                row=vm['read'](p,4096)
                check(np.isfinite(np.frombuffer(row,'<f4')).all(),'bad native')
                rows.append(row)
            x=(np.frombuffer(row,'<f4')/np.float32(256)).tobytes()
        vm['send'](p,bytes(4))
        check(p.wait(timeout=30)==0 and not p.stdout.read(1),'native exit')
    return rows


def relative_l2(guest_final, reference_final):
    a = np.frombuffer(guest_final, '<f4').astype(np.float64)
    b = np.frombuffer(reference_final, '<f4').astype(np.float64)
    check(a.size == b.size == 1024 and np.isfinite(a).all() and np.isfinite(b).all(),
          'L2 vectors')
    den = float(np.linalg.norm(b))
    return float(np.linalg.norm(a-b)/(den if den else 1.0))


def boot(rig, mode, arm):
    request_mode = ARMS[arm][1]
    req, owner_hash = packet(mode, arm)
    path = Path('runs')/('catinf-'+sha(req)+'.holo')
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
             env=dict(os.environ,LD_LIBRARY_PATH=str(qdir.resolve())),timeout=2400)
    elapsed=time.monotonic()-t
    data=result.stdout
    if request_mode == 2:
        check(data[:1] != b'Q' and b'{' in data, repr(data[:300]))
        start=data.index(b'{')
        receipt,=rig.runner['decoded'](subprocess.CompletedProcess(
            cmd,result.returncode,data[start:]))
        check(receipt['opcode']==195 and receipt['error']==102 and
              receipt['before']!=receipt['after'], 'kill receipt')
        return dict(mode=2,receipt=receipt,elapsed=elapsed,
                    wire_sha=sha(data),wire_bytes=len(data),exit=result.returncode)
    check(len(data)>5921 and data[:1]==b'Q',repr(data[:300]))
    header=[data[i:i+32].hex() for i in range(1,225,32)]
    check(header[:4]==[sha(req),WEIGHTS,owner_hash,owner_hash],'guest header')
    trace=[data[i:i+32].hex() for i in range(225,1825,32)]
    final=data[1825:5921]
    check(sha(final)==trace[-1] and np.isfinite(np.frombuffer(final,'<f4')).all(),'final')
    receipt,=rig.runner['decoded'](subprocess.CompletedProcess(cmd,result.returncode,data[5921:]))
    check(receipt==dict(opcode=195,before=owner_hash,after=owner_hash,error=0),'owner')
    return dict(mode=request_mode,header=header,trace=trace,final=final.hex(),
                receipt=receipt,elapsed=elapsed,wire_sha=sha(data),
                wire_bytes=len(data),exit=result.returncode)


def main(mode, commitment, arm):
    check(os.uname().nodename=='catcas' and os.getuid()==1000 and __debug__,'service')
    p=Path('bin')/('g-runtime-'+RUNTIME[:14])
    src=p.read_bytes()
    check(not p.is_symlink() and sha(src)==RUNTIME,'runtime')
    api=ModuleType('api')
    exec(compile(src,str(p),'exec'),api.__dict__)
    rig=api.Rig()
    here=Path(__file__)
    controller=sha(here.read_bytes())
    check(here.resolve()==api.pin('g-l189controller',controller).resolve(),'controller')
    contract=json.loads(api.pin('g-l189contract',commitment).read_bytes())
    check(contract['controller']==controller and contract['mode']==mode
          and contract['binaries']==PINS and contract['stage']==STAGE,'contract')
    check(arm in ARMS,'arm')
    rig.guest=str(api.pin('g-l189guest',PINS['guest']))
    ticket=Path('runs')/('catinf195-'+(commitment if mode=='bringup' else 'qualified')+'-'+arm)
    with ticket.with_suffix('.started').open('xb') as f:
        f.write(commitment.encode())
    listing,_=rig.call(42,b'',17,42)
    check([m['op'] for m in listing['modules']].count(195)==1,'registry')
    prepare(mode=='bringup')
    record=dict(mode=mode,arm=arm,request_mode=ARMS[arm][1],contract=commitment,
                controller=controller,binaries=PINS,model=MODEL,runtime=RUNTIME)
    print('weight module verified',flush=True)
    print('guest start',arm,flush=True)
    record['vm']=boot(rig,mode,arm)
    print('guest returned',arm,flush=True)
    if record['vm']['mode'] != 2:
        rows=native(rig,api.pin('g-l189native',PINS['native']),mode)
        reference_final=rows[-1]
        record['native_reference_sha']=sha(reference_final)
        record['native_relative_l2']=relative_l2(
            bytes.fromhex(record['vm']['final']), reference_final)
        print('native relative L2',record['native_relative_l2'],flush=True)
    record['accounting']=rig.accounting()
    data=api.encode(record)
    rig.svc['durable_write'](ticket.with_suffix('.json'),data)
    print(sha(data),flush=True)


if __name__=='__main__':
    main(*sys.argv[1:])
