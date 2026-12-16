"""Public crossed-intervention pilot. Importing performs no contact."""
from hashlib import sha256, shake_256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import threading

import numpy as np

MODEL = 'cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5'
WORKER = 'b948608fb3602af266c2913844d8a4ed1091f43740ef2b93f07bbe40c4228235'
REF = 'f1e068779b7790684188ff39d09babd88536a92a73ef430ecfda1a3247aef70c'
UNIT = 'neo-catcas-joint-v1'
SIZE = 4096


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return sha256(b).hexdigest()


def design(seed):
    require(len(seed) == 32, 'seed')
    buf = shake_256(b'joint-v1'+seed).digest(12292)
    x = np.frombuffer(buf[:8192],'<u2').astype(int).reshape(4,1024)%257 - 128
    v = np.where(np.frombuffer(buf[8192:-4],'u1').reshape(4,1024)&1, 16, -16)
    switches = (np.arange(16)[:,None] >> (np.arange(1024)//256)) & 1
    a = (x[:,None,:]+v[:,None,:]*switches)*2.**-12
    require(len(np.unique(a.reshape(64,1024),axis=0)) == 64, 'duplicate')
    return a.astype('<f4'), [k&15 for k in buf[-4:]]


def forecast(rows, missing, owner):
    # Exactly the 15 known states. Charge every word accessed by the gates.
    require(set(rows)==set(range(16))-{missing} and 0<=owner<16, 'disclosure')
    def lookup(i):
        if i != missing:
            return rows[i]
        y = 0
        for value in rows.values():
            y ^= value
        return y
    return cw06(lookup, missing, owner)


def cw06(read, x, r):
    """Four-switch version of Compass CW-06A with a vector output bus."""
    require(0<=x<16 and 0<=r<16, 'address')
    y, z = x&7, x>>3
    u, v = r&7, r>>3
    b = u
    u, v = u^y, v^z
    index = u^b
    low = read(index)
    correction = low ^ read(index|8)
    out = low ^ (correction if v^(b&1) else 0)
    u, v, b = ((b^index)&6)|(v^(index&1)), v^(b&1), index
    u, v = u^y, v^z
    if v:
        out ^= correction
    u, v, b = b, (u&1)^v, (u&6)|v
    u, v = u^y, v^z
    restored = (b&6)|v|(((b&1)^v)<<3)
    require(restored==r and u==0, 'owner or clean return')
    return out


def helper_affinity(pid, stop, count):
    # Only helper threads of this subprocess. New pool per observation.
    folder = Path('/proc')/str(pid)/'task'
    while not stop.wait(.01):
        try:
            tids = sorted(int(t.name) for t in folder.iterdir() if int(t.name)!=pid)
            if len(tids)==5:
                for cpu,tid in enumerate(tids,1):
                    if os.sched_getaffinity(tid)==set(range(6)) and (folder/str(tid)).exists():
                        os.sched_setaffinity(tid,{cpu})
                        count[0] += 1
        except (FileNotFoundError, ProcessLookupError):
            continue


def contact():
    require(os.uname().nodename=='catcas' and os.getuid()==1000, 'host')
    group = Path('/proc/self/cgroup').read_text().strip()
    require(group=='0::/system.slice/'+UNIT+'.service','unit')
    cg = Path('/sys/fs/cgroup')/group[4:].lstrip('/')
    def read(name):
        return int((cg/name).read_text())
    require(read('memory.max')==5*2**30 and read('memory.swap.max')==0,'limits')
    def room():
        require(int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])>8*2**20,'reserve')
    room()
    exe = Path('bin/holo-latent-'+WORKER[:14])
    for p,h in [(exe,WORKER),(Path('models/Qwen3.5-0.8B-BF16.gguf'),MODEL)]:
        require(p.is_file() and not p.is_symlink(),'path')
        with p.open('rb') as f:
            s = sha256()
            for block in iter(lambda:f.read(1<<20),b''):
                s.update(block)
            require(s.hexdigest()==h,'source')
    def emit(data):
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    with subprocess.Popen([str(exe),'dense'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        require(child.stdout.read(8)==struct.pack('<II',0xffffffff,1024),'handshake')
        stop, count = threading.Event(), [0]
        pin = threading.Thread(target=helper_affinity,args=(child.pid,stop,count),daemon=True)
        pin.start()
        def run(x):
            room()
            child.stdin.write(struct.pack('<I',1024)+x.tobytes())
            child.stdin.flush()
            row = child.stdout.read(SIZE)
            require(len(row)==SIZE and np.isfinite(np.frombuffer(row,'<f4')).all(),'reply')
            return row
        ref = np.random.default_rng(120815).normal(0,.02,(6,1024)).astype('<f4')
        base = b''.join(run(x) for x in ref)
        require(digest(base)==REF,'reference')
        seed = os.urandom(32)
        inputs, held = design(seed)
        forecasts = []
        emit(seed)
        for i, (scene,h) in enumerate(zip(inputs,held)):
            history = {j:run(x) for j,x in enumerate(scene) if j!=h}
            emit(b''.join(history.values()))
            rows = {j:int.from_bytes(row,'little') for j,row in history.items()}
            forecasts.append(forecast(rows,h,seed[i]&15).to_bytes(SIZE,'little'))
        emit(sha256(b''.join(forecasts)).digest())
        target = b''.join(run(x[h]) for x,h in zip(inputs,held))
        require(run(ref[0])==base[:SIZE],'reset')
        stop.set()
        pin.join()
        child.stdin.write(bytes(4))
        child.stdin.close()
        require(child.wait(timeout=20)==0 and not child.stdout.read(1),'closure')
    events = {k:int(v) for k,v in (s.split() for s in (cg/'memory.events').read_text().splitlines())}
    require(events['oom']==events['oom_kill']==read('memory.swap.current')==0,'memory')
    meta = dict(model=MODEL,worker=WORKER,ref=REF,peak=read('memory.peak'),
                events=events,pinned=count[0],calls=71,target=digest(target))
    emit(target+json.dumps(meta,sort_keys=True).encode())


if __name__=='__main__' and sys.argv[1:]==['catcas-public-v1']:
    contact()
