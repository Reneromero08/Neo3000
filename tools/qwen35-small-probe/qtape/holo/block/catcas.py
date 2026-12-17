"""One public tokenizer-free hybrid Qwen trajectory per arm. Run via neo_mission."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from types import ModuleType

import numpy as np

RUNTIME = '4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb'
MODEL = 'cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5'
PINS = {
    'guest': 'fccc1abae3819cf11095c1cad851137e693fad54687bca3bad694d80121b9e48',
    'native': '2903154db88d1b3a99a922c59f5ec548f6750b27c85461d13d43fbfc2404dfbc',
    'tail': 'd9597f8ff7f3c6c8a4d3e0243faad6d7c7f958984d0d7d995bbbd2a22772265d'}
ARMS = {'live': (18801, 0), 'erase': (18801, 1), 'invert': (18801, 2), 'rescue': (18802, 0)}


def check(test, why):
    if not test:
        raise ValueError(why)


def digest(x):
    return hashlib.sha256(x).digest()


def vector(data):
    check(len(data)==4096 and np.isfinite(np.frombuffer(data,'<f4')).all(), 'vector')
    return data


def initial(kind):
    # Public continuous input. Fixed before reference. No model-derived answers.
    rng = np.random.default_rng(18803 if kind=='qualify' else 18800)
    return (rng.standard_normal(1024)/64).astype('<f4').tobytes()


def feedback(h):
    return vector((np.frombuffer(h,'<f4')/np.float32(256)).tobytes())


def owner(seed):
    raw = bytearray()
    for _ in range(4096):
        seed = (1664525*seed+1013904223)&0xffffffff
        raw.extend(struct.pack('<I',seed))
    return bytes(raw)


def trajectory(rig, executable, x, guest=None):
    vm = rig.vm
    rows = []
    with vm['process']([str(executable),'dense'],stderr=sys.stderr) as proc:
        check(vm['read'](proc,8)==struct.pack('<II',0xffffffff,1024),'CPU loading')
        for i in range(3):
            rig.room()
            if guest:
                vm['send'](guest,x+digest(x))
                seals = vm['read'](guest,64)
                block = vector(vm['read'](guest,4096))
                check(vm['read'](guest,32)==digest(block),'serial block')
            vm['send'](proc,struct.pack('<I',1024+(i<<16))+(block if guest else x))
            if not guest:
                block = vector(vm['read'](proc,4096))
            h = vector(vm['read'](proc,4096))
            rows.append(dict(x=x.hex(), block=block.hex(), hidden=h.hex(),
                             tape=seals.hex() if guest else None))
            x = feedback(h)
        vm['send'](proc,bytes(4))
        check(proc.wait(timeout=30)==0 and not proc.stdout.read(1),'CPU exit')
    return rows


def arm(rig, tail, weights, x, key):
    seed, fault = ARMS[key]
    rig.room()
    pad = hashlib.shake_256(struct.pack('<I',seed)).digest(8192)
    body = struct.pack('<5I',188,1,1024,3,fault)+weights+pad
    packet = rig.runner['frame'](188,body,digest(body),seed)
    path = Path('runs')/('b188-'+digest(packet).hex()+'.holo')
    check(not path.is_symlink(),'packet path')
    if not path.exists():
        rig.svc['durable_write'](path,packet)
    check(path.read_bytes()==packet,'packet')
    vm = rig.vm
    qdir = vm['QDIR']
    cmd = [str(vm['QEMU']),'-L',str(qdir),'-machine','pc,accel=tcg',
           '-m','128M','-smp','1','-no-user-config','-nodefaults',
           '-display','none','-nic','none','-monitor','none','-serial','stdio',
           '-no-reboot','-device','isa-debug-exit,iobase=0xf4,iosize=0x04',
           '-kernel',rig.guest,'-initrd',str(path)]
    a = owner(seed)
    dirty = digest(bytes(i^j for i,j in zip(a,pad))+a[8192:])
    rig.boots += 1
    with vm['process'](cmd,env=dict(os.environ, LD_LIBRARY_PATH=str(qdir.resolve()))) as p:
        greeting = vm['read'](p,97)
        check(greeting==b'B'+digest(packet)+digest(a)+dirty, 'boot '+repr(greeting))
        rows = trajectory(rig,tail,x,p)
        restored = vm['read'](p,32)
        check(restored==dirty,'dirty return')
        data,_ = p.communicate(timeout=25)
        receipt, = rig.runner['decoded'](subprocess.CompletedProcess(cmd,p.returncode,data))
        check(receipt==dict(opcode=188, before=digest(a).hex(), after=digest(a).hex(),
                            done=3,error=0),'exit')
    return dict(packet=digest(packet).hex(),rows=rows,dirty=dirty.hex(),
                restored=restored.hex(),receipt=receipt)


def main(kind, commitment):
    check(kind in ('bringup','qualify') and os.uname().nodename=='catcas'
          and os.getuid()==1000 and __debug__, 'service only')
    src = Path('bin')/('g-runtime-'+RUNTIME[:14])
    raw = src.read_bytes()
    check(not src.is_symlink() and digest(raw).hex()==RUNTIME,'runtime')
    api = ModuleType('api')
    exec(compile(raw,str(src),'exec'),api.__dict__)
    rig = api.Rig()
    binaries = {k:api.pin('g-b188'+k,v) for k,v in PINS.items()}
    here = Path(__file__)
    source = digest(here.read_bytes()).hex()
    check(here.resolve()==api.pin('g-b188controller',source).resolve(),'controller')
    contract = json.loads(api.pin('g-b188contract',commitment).read_bytes())
    check(contract['controller']==source and contract['mode']==kind and
          contract['binaries']==PINS and contract['stage']=='OP188','contract')
    rig.guest = str(binaries['guest'])
    ticket = Path('runs')/('b188-'+('qualify' if kind=='qualify' else commitment))
    with ticket.with_suffix('.started').open('xb') as f:
        f.write(commitment.encode())
    listing,_ = rig.call(42,b'',17,42)
    check([m['op'] for m in listing['modules']].count(188)==1,'registry')
    model = Path('models/Qwen3.5-0.8B-BF16.gguf')
    with model.open('rb') as f:
        check(hashlib.file_digest(f,'sha256').hexdigest()==MODEL,'model')
        f.seek(10961696+508559360)
        w = f.read(43164288)
        check(len(w)==43164288,'weights')
    x = initial(kind)
    arms = {}
    for name in (ARMS if kind=='qualify' else ['live']):
        arms[name] = arm(rig,binaries['tail'],w,x,name)
        print(name,'restored', file=sys.stderr,flush=True)
    native = trajectory(rig,binaries['native'],x)
    record = dict(contract=commitment,controller=source,artifacts=PINS,model=MODEL,
                  weights=digest(w).hex(),mode=kind,arms=arms,native=native,
                  accounting=rig.accounting())
    data = json.dumps(record,sort_keys=True,separators=(',',':')).encode()
    rig.svc['durable_write'](ticket.with_suffix('.json'),data)
    print(digest(data).hex(),flush=True)


if __name__=='__main__':
    main(*sys.argv[1:])
