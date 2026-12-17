"""OP187 resident pilot. Only the two explicit CatCAS modes launch QEMU."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from types import ModuleType
import itertools
import json
import os
import struct
import subprocess
import sys
import time

import numpy as np

GUEST = 'ceac80ba877e0c1060936b9fbbfbd2a33649b8c2c5d03b4070f1737b162bd2fb'
RUNTIME = '4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb'
WORKER = '89ca6e32ff753efd4c89e150a235ca17a1d870bad4dfe11de492f2c09fb3663b'
NAME = 'neo-resident-187'
CELLS = 38


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).digest()


def f32(v):
    x = np.ascontiguousarray(v, dtype='<f4')
    check(np.isfinite(x).all(), 'nonfinite')
    return x


def gate(x):
    check(np.isfinite(x) and x != 0, 'invalid decision')
    return int(x > 0)


def owner(seed):
    stream = []
    for _ in range(4096):
        seed = (seed*1664525 + 1013904223) & 0xffffffff
        stream.append(seed)
    return np.array(stream, '<u4')


def checked_file(path, data, rig):
    check(not path.is_symlink(), 'symlink')
    if not path.exists():
        rig.svc['durable_write'](path, data)
    check(path.read_bytes() == data, 'reopen')


class Wire:
    """The host calculates an independent shadow for checking, never as fallback."""
    def __init__(self, send, read, pad, seed, pin):
        self.send, self.read = send, read
        self.raw = owner(seed)
        self.initial = digest(self.raw)
        check(read(65) == b'R'+pin+self.initial, 'boot seal')
        self.push(pad)
        self.raw[:CELLS] ^= np.frombuffer(pad,'<u4')
        self.seal = digest(self.raw)
        check(self.initial != self.seal and read(33) == b'D'+self.seal, 'dirty owner')
        self.events = []

    def push(self, data):
        self.send(data+digest(data))

    def load(self, pair, msg):
        check(pair.shape == (4,) and msg.shape == (33,), 'wire size')
        self.push(pair.tobytes())
        self.push(msg.tobytes())
        self.shadow = self.raw.copy()
        self.shadow[:4] ^= pair.view('<u4')
        self.shadow[4:37] ^= msg.view('<u4')
        j = self.read(33)
        check(j == b'J'+digest(self.shadow), 'write witness')
        self.hashes = [j[1:].hex()]

    def first(self, pair, msg):
        self.load(pair, msg)
        a = self.read(1)[0]
        check(a == gate(msg[0]), 'first route')
        data = self.read(128)
        check(data == f32(pair[a]*msg[1:]).tobytes(), 'guest vector')
        self.shadow[5:37] ^= pair.view('<u4')[a] & np.uint32(0x80000000)
        h = self.read(32)
        check(h == digest(self.shadow), 'composition witness')
        self.hashes.append(h.hex())
        return a, np.frombuffer(data,'<f4')

    def second(self, pair, score):
        self.push(score.tobytes())
        self.shadow[37] ^= score.view('<u4')[0]
        y = self.read(38)
        check(y[:1] == b'Y' and y[1] == gate(score[0]) and
              y[2:6] == pair[2+y[1]].tobytes() and y[6:] == digest(self.shadow), 'late read')
        self.events.append(self.hashes+[y[6:].hex()])
        self.closed()
        return y[1], np.frombuffer(y[2:6],'<f4')[0]

    def closed(self):
        check(self.read(33) == b'Z'+self.seal, 'owner return')


@contextmanager
def session(rig, seed, count, boots, fault=False):
    rig.room()
    payload = struct.pack('<5I',187,1,32,count,int(fault))
    packet = rig.runner['frame'](187,payload,digest(payload),seed)
    pin = digest(packet)
    path = Path('runs')/('r187-'+pin.hex()+'.holo')
    checked_file(path,packet,rig)
    vm = rig.vm
    qdir = vm['QDIR']
    cmd = [str(vm['QEMU']),'-L',str(qdir),'-machine','pc,accel=tcg',
           '-m','128M','-smp','1','-no-user-config','-nodefaults',
           '-display','none','-nic','none','-monitor','none','-serial','stdio',
           '-no-reboot','-device','isa-debug-exit,iobase=0xf4,iosize=0x04',
           '-kernel',rig.guest,'-initrd',str(path)]
    pad = sha256(packet+b'owner').digest()*5
    rig.boots += 1
    with vm['process'](cmd,env=dict(os.environ, LD_LIBRARY_PATH=str(qdir.resolve()))) as p:
        wire = Wire(lambda x:vm['send'](p,x), lambda n:vm['read'](p,n),pad[:4*CELLS],seed,pin)
        yield wire
        tail,_ = p.communicate(timeout=25)
        receipt, = rig.runner['decoded'](subprocess.CompletedProcess(cmd,p.returncode,tail))
        check(receipt == dict(opcode=187, before=wire.initial.hex(), after=wire.initial.hex(),
                              done=0 if fault else count, error=8 if fault else 0), 'receipt')
        check(len(wire.events)==receipt['done'], 'episode count')
        boots.append(dict(seed=seed, packet=pin.hex(), owner=wire.seal.hex(), receipt=receipt,
                          events=wire.events))


def commission(rig):
    listing,_ = rig.call(42,b'',17,42)
    check([m['op'] for m in listing['modules']].count(187)==1,'register')
    boots = []
    pair = f32([-1,1,1,-1])
    with session(rig,18701,4,boots) as w:
        for a,b in itertools.product((-1,1),repeat=2):
            w.first(pair,f32([a]+list(range(-16,16))))
            w.second(pair,f32([b]))
    with session(rig,18702,1,boots,True) as w:
        w.load(pair,f32(np.ones(33)))
        w.closed()
    return dict(boots=boots, modules=listing['n_registered_modules'])


# Public engineering panel. No trial-specific prompts, labels or routes in infer().
ARMS = ('live','plain','negate','cut','erase','late','rescue')


def carrier(rows):
    """Exactly repeated 32-channel BPSK signal, one separate lane per coordinate."""
    return f32(np.tile(rows,32)/64)


def scene(bits, noise):
    route, phase, *sensors = bits
    # Alternating route and continuous signed calibration. Every component
    # has a bounded perturbation. No character encoding or vocabulary lookup.
    calibration = f32(phase + noise)
    return f32(np.r_[route + noise[0], calibration[1:]]), f32(sensors), calibration


def panel(seed):
    rng = np.random.default_rng(seed)
    rows = list(itertools.product((-1,1), repeat=6))
    rng.shuffle(rows)
    return [scene(bits,rng.uniform(-0.075,0.075,32)) for bits in rows]


def simple(cue, pair):
    """Matched direct reference using only the first two input coordinates."""
    a = gate(cue[0])
    b = gate(cue[1]*pair[a])
    return [a,b,gate(pair[2+b])]


def fit(x,y):
    x,y = np.asarray(x,dtype=float),np.asarray(y,dtype=float)
    mu,offset = x.mean(0),y.mean(0)
    x = x-mu
    gram = x@x.T
    lam = 0.001*np.trace(gram)/len(x)
    check(lam > 0,'degenerate fit')
    w = x.T@np.linalg.solve(gram+lam*np.eye(len(x)),y-offset)
    return np.vstack((w,offset-mu@w))


def predict(h, weights):
    return f32(h.astype(float)@weights[:-1]+weights[-1])


def probe():
    return carrier(np.tile([1.,-1.],16))


def terminal(y):
    return carrier(y*np.tile([1.,1.,-1.,-1.],8))


def calibrate(step):
    rows = []
    for cue,pair,j in panel(18710):
        a,b,_ = simple(cue,pair)
        step(0,carrier(cue))
        h1 = step(1,probe())
        h2 = step(2,carrier(j*pair[a]))
        h3 = step(3,terminal(pair[2+b]))
        # First route + phase word. Never supervise with an evaluation answer.
        rows.append((h1,h2,h3,np.r_[2*a-1,j],[2*b-1],[pair[2+b]]))
    columns = list(zip(*rows))
    return tuple(fit(columns[i],columns[i+3]) for i in range(3))


def infer(step, heads, cue, pair, wire, arm):
    """One episode. Only the fixed order of interactions is scheduled externally."""
    history = []
    def observe(i, x):
        h = step(i,x)
        history.append(digest(h).hex())
        return h
    if arm != 'erase':
        observe(0,carrier(cue))
    start = int(arm!='erase')
    h1 = observe(start,probe())
    msg = predict(h1,heads[0])
    if arm == 'negate':
        msg[1:] *= -1
    if arm == 'cut':
        msg[1:] = 0
    if arm == 'late':
        pair = pair.copy()
        pair[:2] *= -1
    if wire is None:
        a = gate(msg[0])
        returned = f32(pair[a]*msg[1:])
    else:
        a,returned = wire.first(pair,msg)
    h2 = observe(start+1,carrier(returned))
    score = predict(h2,heads[1])
    if wire is None:
        b = gate(score[0])
        measurement = pair[2+b]
    else:
        b,measurement = wire.second(pair,score)
    h3 = observe(start+2,terminal(measurement))
    out = predict(h3,heads[2])
    # The only application-level translation. No model-facing text.
    return dict(hidden=history, message=msg.tolist(), second=float(score[0]),
                final=float(out[0]), response=dict(first_port=a, next_port=b,
                                                   polarity=2*gate(out[0])-1))


@contextmanager
def model(rig, metrics):
    """Use the pinned 24-block hidden-only worker and verified HOLO reads."""
    vm = rig.vm
    rig.open_archive()
    with vm['process']([rig.worker,'holo'],stderr=subprocess.DEVNULL) as proc:
        send = lambda buf: vm['send'](proc,buf)
        read = lambda n: vm['read'](proc,n)
        total = count = 0
        while True:
            offset, n = struct.unpack('<II', read(8))
            if offset == 0xffffffff:
                check(n==1024,'width')
                break
            check(0<n<=1<<20 and total<3*rig.reader.size and count<23464,'range')
            send(rig.reader.read_at(offset,n))
            total += n
            count += 1
            if not count%1024:
                rig.room()
        check((count,total)==(23464,1537627008),'model load')
        metrics.update(reads=count,streamed=total,steps=0)
        print('verified model load',flush=True)

        def step(i,x):
            rig.room()
            check(x.shape==(1024,) and 0<=i<4 and metrics['steps']<2048,'step')
            send(struct.pack('<I',1024+(i<<16))+f32(x).tobytes())
            data = np.frombuffer(read(4*(2048+3*6144)),'<f4')
            check(np.isfinite(data).all(),'hidden or tap nonfinite')
            metrics['steps'] += 1
            return data[-1024:].copy()
        yield step
        send(bytes(4))
        check(proc.wait(timeout=30)==0 and not proc.stdout.read(1),'worker exit')
    metrics.update(rig.close_archive())


def pilot(api,rig):
    rig.worker = str(api.pin('g-worker',WORKER))
    boots,arms,metrics,times = [],{},{},{}
    with model(rig,metrics) as step:
        t = time.monotonic()
        heads = calibrate(step)
        times['calibrate'] = time.monotonic()-t
        head_pins = [digest(h).hex() for h in heads]
        print('frozen',head_pins,flush=True)
        cases = panel(18711)
        for idx,arm in enumerate(ARMS):
            t = time.monotonic()
            def run(wire):
                return [infer(step,heads,cue,pair,wire,arm) for cue,pair,_ in cases]
            if arm=='plain':
                arms[arm] = run(None)
            else:
                with session(rig,18720+idx,len(cases),boots) as w:
                    arms[arm] = run(w)
            times[arm] = time.monotonic()-t
            print('sealed',arm,digest(api.encode(arms[arm])).hex(),flush=True)
        check([digest(h).hex() for h in heads]==head_pins,'head mutation')
        check(metrics['steps']==1984,'position count')
    return dict(model=metrics,worker=WORKER,head_hashes=head_pins,
                head_bytes=sum(h.nbytes for h in heads),arms=arms,boots=boots,times=times)


def main(mode):
    check(mode in ('commission','pilot') and os.uname().nodename=='catcas'
          and os.getuid()==1000 and __debug__, 'CatCAS service only')
    p = Path('bin')/('g-runtime-'+RUNTIME[:14])
    src = p.read_bytes()
    check(not p.is_symlink() and digest(src).hex()==RUNTIME,'runtime')
    api = ModuleType('api')
    exec(compile(src,str(p),'exec'),api.__dict__)
    rig = api.Rig()
    rig.guest = str(api.pin('g-res187',GUEST))
    here = Path(__file__)
    source = digest(here.read_bytes()).hex()
    check(here.resolve()==api.pin('g-rc187',source).resolve(),'controller')
    record = dict(controller=source,guest=GUEST,runtime=RUNTIME)
    if mode=='commission':
        record.update(commission(rig))
    else:
        ticket = Path('runs')/(NAME+'-started.json')
        with ticket.open('xb') as f:
            f.write(api.encode(record))
            f.flush()
            os.fsync(f.fileno())
        record.update(pilot(api,rig))
    record.update(resources=rig.accounting())
    data = api.encode(record)
    target = Path('runs')/(NAME+'-'+mode+'-'+source[:14]+'.json')
    checked_file(target,data,rig)
    print(target,digest(data).hex(),record['resources'],flush=True)


if __name__=='__main__':
    main(sys.argv[1])
