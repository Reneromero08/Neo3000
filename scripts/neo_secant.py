"""Public whole-forward falsification, one CatCAS contact. No tokenizer or VM."""
from hashlib import sha256, shake_256
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys

import numpy as np

MODEL = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"
WORKER = "b948608fb3602af266c2913844d8a4ed1091f43740ef2b93f07bbe40c4228235"
REFERENCE = "f1e068779b7790684188ff39d09babd88536a92a73ef430ecfda1a3247aef70c"
SCALE = 65536
MOD = 1 << 320
N, M, WIDTH = 4, 16, 1024


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def word(v):
    # Any finite FP32 exactly in units of 2^-149.
    a, b = float(v).as_integer_ratio()
    return a * ((1 << 149) // b)


def nearest(z):
    # Integer times 2^-165 to binary32, one round, nearest even.
    sign = 0x80000000 if z < 0 else 0
    z = abs(z)
    shift = max(16, z.bit_length()-24)
    q, rem = divmod(z, 1 << shift)
    q += (rem * 2 > 1 << shift or (rem * 2 == 1 << shift and q % 2))
    bits = ((shift - 16) << 23) + q
    need(bits < 0x7f800000, 'overflow')
    return sign | bits


def predict(a, b, k, cell=None, mute=False):
    # One occupied 40-byte word, reused across all coordinates.
    # All temporaries and the two anchors are ordinary state.
    result = np.empty(WIDTH, dtype='<u4')
    for i in range(WIDTH):
        x, y = word(a[i]), word(b[i])
        if cell is None:
            total = (SCALE-k)*x + k*y
        else:
            delta = 0 if mute else y-x
            z = (SCALE*x - k*cell[0]) % MOD
            cell[0] = (cell[0] + delta) % MOD
            z = (z + k*cell[0]) % MOD
            cell[0] = (cell[0] - delta) % MOD
            total = z if z < MOD//2 else z-MOD
        result[i] = nearest(total)
    return result.view('<f4')


def design():
    stream = shake_256(b'NEO-Qwen-secant-v1').digest(3*N*WIDTH)
    x = np.frombuffer(stream[:2*N*WIDTH], '<u2').astype('i4') % 257 - 128
    v = np.where(np.frombuffer(stream[2*N*WIDTH:], 'u1') & 1, 1, -1)
    return (x.reshape(N, WIDTH) * 4096).astype('i4'), v.reshape(N, WIDTH)


def points(times):
    x, v = design()
    z = x[:, None] + times[:, :, None]*v[:, None]
    out = (z * 2.**-24).astype('<f4')
    need(np.array_equal(out.astype(float)*2**24, z), 'collinearity')
    return out


def amplitudes(seed):
    need(len(seed) == 32, 'seed')
    # One previously unknown interior dyadic per stratum. No endpoint.
    k = np.frombuffer(shake_256(seed).digest(2*N*M), '<u2').reshape(N,M)
    return np.arange(M)*4096 + 1 + k.astype(int) % 4095


def predictions(h, t):
    out = np.empty((N, M, WIDTH), '<f4')
    for i, (a, b) in enumerate(h):
        for j, k in enumerate(t[i]):
            out[i,j] = predict(a, b, int(k), [MOD-1])
    return out


def contact():
    need(os.uname().nodename == 'catcas' and os.getuid() == 1000, 'host')
    cg = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().strip().split('::')[-1].lstrip('/')
    need(cg.name == 'neo-catcas-secant-v1.service', 'unit')
    def stat(name):
        return int((cg/name).read_text())
    need(stat('memory.max') == 5*2**30 and stat('memory.swap.max') == 0, 'limits')
    def room():
        free = int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
        need(free > 8*2**20, 'reserve')
    room()
    exe = Path('bin/holo-latent-'+WORKER[:14])
    for path, expected in [(exe, WORKER), (Path('models/Qwen3.5-0.8B-BF16.gguf'), MODEL)]:
        need(path.is_file() and not path.is_symlink(), 'path')
        with path.open('rb') as f:
            h = sha256()
            for block in iter(lambda: f.read(1<<20), b''):
                h.update(block)
            need(h.hexdigest() == expected, 'source')
    def emit(packet):
        sys.stdout.buffer.write(packet)
        sys.stdout.buffer.flush()
    with subprocess.Popen([str(exe), 'dense'], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        need(p.stdout.read(8) == struct.pack('<II', 0xffffffff, WIDTH), 'handshake')
        def run(x):
            rows = np.empty_like(x)
            for r, row in zip(x.reshape(-1, WIDTH), rows.reshape(-1, WIDTH)):
                room()
                p.stdin.write(struct.pack('<I', WIDTH) + r.tobytes())
                p.stdin.flush()
                row[:] = np.frombuffer(p.stdout.read(4096), '<f4')
                need(np.isfinite(row).all(), 'finite response')
            return rows
        ref = np.random.default_rng(120815).normal(0,.02,(6,WIDTH)).astype('<f4')
        r = run(ref)
        need(digest(r.tobytes()) == REFERENCE, 'historical reference')
        anchors = run(points(np.tile([0,SCALE], (N,1))))
        emit(anchors.tobytes())
        seed = os.urandom(32)
        t = amplitudes(seed)
        actual = predictions(anchors, t)
        emit(seed + bytes.fromhex(digest(actual.tobytes())))
        truth = run(points(t))
        need(run(ref[:1]).tobytes() == r[:1].tobytes(), 'reset')
        p.stdin.write(bytes(4))
        p.stdin.close()
        need(p.wait(timeout=20) == 0 and not p.stdout.read(1), 'termination')
    events = {k:int(v) for k,v in (line.split() for line in (cg/'memory.events').read_text().splitlines())}
    need(events['oom'] == events['oom_kill'] == stat('memory.swap.current') == 0, 'memory')
    receipt = dict(model=MODEL, worker=WORKER, reference=REFERENCE, calls=7+N*(M+2),
                   peak=stat('memory.peak'), events=events, child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                   anchors=digest(anchors.tobytes()), oracle=digest(truth.tobytes()))
    emit(truth.tobytes() + json.dumps(receipt, sort_keys=True).encode())


if __name__ == '__main__' and sys.argv[1:] == ['catcas-public-v1']:
    contact()
