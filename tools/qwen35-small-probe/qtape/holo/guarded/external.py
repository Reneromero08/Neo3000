"""Source-derived block-zero beta. Persist injected outcomes before the native forward."""
from pathlib import Path
import hashlib
import json
import struct
import sys
from types import ModuleType

RUNTIME = "4f9a34547ba56966eb80b1649f5a653d4ec4409b66aed37ba7e6d263843961fb"


def runtime():
    f = Path("bin")/("g-runtime-"+RUNTIME[:14])
    raw = f.read_bytes()
    if f.is_symlink() or hashlib.sha256(raw).hexdigest() != RUNTIME:
        raise ValueError("runtime identity")
    api = ModuleType("guarded_runtime")
    exec(compile(raw, str(f), "exec"), api.__dict__)
    return api

import time
import numpy as np

ID = "neo-guarded-beta-20261215"
IO = "76ba76a6ef733193866d0985a3370e21f2b43ac0506447e1e7391bc2d1d5c3b4"
RADIX = "bef3701f93ba3d41c3a39c66ae4cf9d7f6a211b97d46433208c6580f9bd5ff8f"
RMS = "f96d2750e4c18ba21ec53f6010a9a79831d1936dfb4516431a87273ec9f401df"
BETA = "02bab6a0eb77ad51435f77665d173876993d725ca3cd953f90c2b0754735db5e"
SEEDS = [151557, 15120817]


def metadata(reader):
    size = 10961696
    return b"".join(reader.read_at(i, min(1 << 20, size-i)) for i in range(0, size, 1 << 20))


def tensor(api, reader, meta, name, dims, kind, size):
    key = struct.pack("<Q", len(name))+name
    api.need(meta.count(key) == 1, "ambiguous GGUF key")
    fields = struct.unpack_from("<I"+"Q"*len(dims)+"IQ", meta, meta.index(key)+len(key))
    api.need(fields[:-1] == (len(dims), *dims, kind), "tensor type")
    start = len(meta)+fields[-1]
    return b"".join(reader.read_at(start+i, min(1 << 20, size-i)) for i in range(0, size, 1 << 20))


def normalize(api, reader, meta, x):
    key = b"qwen35.attention.layer_norm_rms_epsilon"
    kind, eps = struct.unpack_from("<If", meta, meta.index(key)+len(key))
    api.need(kind == 6 and 0 < eps < 1.e-4, "epsilon")
    norm = tensor(api, reader, meta, b"blk.0.attn_norm.weight", (1024,), 0, 4096)
    api.need(api.sha(norm) == RMS, "scale")
    mean = (np.cumsum(x*x, dtype=np.float64, axis=1)[:, [-1]]/1024).astype("<f4")
    return x*(np.float32(1)/np.sqrt(mean+np.float32(eps)))*np.frombuffer(norm, "<f4")


def compare(c, x, y):
    c.need(x.shape == y.shape and x.dtype == y.dtype == np.float32, "shape")
    bad = x.view("<u4") != y.view("<u4")
    return dict(words=x.size, differences=int(bad.sum()), changed_rows=int(bad.any(1).sum()),
                reference=c.digest(y), observed=c.digest(x))


def main(mode, controller):
    api = runtime()
    api.need(mode == "external" and api.pin("g-external", controller).resolve() ==
             Path(__file__).resolve(), "controller")
    rig = api.Rig()
    registry = rig.register()
    link = rig.link()
    c, f = rig.session.c, rig.session.f
    io, rd = api.load("v15-beta_io", IO), api.load("v15-radix", RADIX)
    rig.worker = str(api.pin("v15-worker", io.EXE))
    attempt = api.Attempt(rig, ID, controller)
    rig.open_archive()
    inputs = np.vstack([c.sensor(c.objects(np.random.default_rng(i), 32), "A") for i in SEEDS])
    norm = normalize(api, rig.reader, metadata(rig.reader), inputs)
    x = (f.bf16(norm).astype("<u4") << 16).view("<f4")
    weights, h = io.tensor(rig)
    api.need(h == BETA, "beta tensor")
    start = time.monotonic()
    # The V15 arithmetic verifier compares the unrounded integers. It never provides
    # a replacement result. All words used by the worker come from guest emissions.
    trial, limbs = rd.radix(link, x, weights, 17)
    seconds = time.monotonic()-start
    print("projected", limbs, len(link.history), flush=True)
    log = []
    with io.worker(rig, True, log) as run:
        pre, supplied, hidden = run(inputs, trial)
        disabled = run(inputs, np.zeros_like(trial))[2]
        repeated = run(inputs[:2], trial[:2])[2]
    api.need(np.array_equal(hidden[:2], repeated) and supplied.tobytes() == trial.tobytes(), "reset")
    prior = dict(inputs=c.digest(inputs[:32]), pre=c.digest(pre[:32]), beta=c.digest(supplied[:32]),
                 hidden=c.digest(hidden[:32]))
    trace = link.seal(rig, ID, "external")
    seal = dict(id=ID, guest=api.MIXED, worker=io.EXE, inputs=c.digest(inputs), beta=c.digest(supplied),
                hidden=c.digest(hidden), pre=c.digest(pre), disabled=c.digest(disabled),
                projection=trace["trace"], prior=prior, controller=controller)
    path = Path("relay")/(ID+"-predictions.json")
    raw = api.encode(seal)+b"\n"
    rig.svc["durable_write"](path, raw)
    api.need(path.read_bytes() == raw, "prediction storage")
    print("sealed before native", api.sha(raw), flush=True)
    with io.worker(rig, False, log) as run:
        pre_ref, native, reference = run(inputs)
        api.need(c.digest(run(io.probes())[2]) == c.REF, "native probe")
    sections = {}
    for i, name in enumerate(["reproduction", "fresh"]):
        sl = slice(i*32, (i+1)*32)
        sections[name] = {key:compare(c, a[sl], b[sl]) for key, a, b in [
            ("derived", norm, pre_ref), ("pre", pre, pre_ref), ("gate", supplied, native),
            ("hidden", hidden, reference), ("disabled", disabled, reference)]}
    guard = rig.link()
    decisions = {}
    for lane in [None, 0, 8, 15]:
        draft = trial.copy()
        if lane is not None:
            draft.view("<u4")[:, lane] ^= 1
        chosen, events = zip(*(guard.guard(native[i:i+16], draft[i:i+16]) for i in range(0, 64, 16)))
        decisions[str(lane)] = dict(rollbacks=int(np.concatenate(events).sum()),
                                    restored=np.vstack(chosen).tobytes() == native.tobytes())
    recovery = guard.seal(rig, ID, "recovery")
    api.need(path.read_bytes() == raw, "prediction changed")
    ok = all(d[k]["differences"] == 0 for d in sections.values()
             for k in ("derived", "pre", "gate", "hidden"))
    ok &= all(d["disabled"]["changed_rows"] == 32 for d in sections.values())
    ok &= all(t["restored"] and t["rollbacks"] == (0 if k == "None" else 64)
              for k, t in decisions.items())
    print("numerical gate", ok, "recovery", decisions, flush=True)
    attempt.finish(registry=registry, runtime=RUNTIME, inputs=SEEDS, predictions=api.sha(raw),
                   external=seal, tensor=h, limbs=limbs, projection_seconds=seconds,
                   sections=sections, decisions=decisions, io=log, archive=rig.close_archive(),
                   projection=trace, recovery=recovery, passed=bool(ok))


if __name__ == "__main__":
    main(*sys.argv[1:])
