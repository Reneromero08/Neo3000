"""Registered projection-through-activation trial. No native chain in injected graph."""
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

from contextlib import contextmanager
import time

import numpy as np

PIPE = "142f3fc2799f8da40347acdd8269c061cc97f91e4f0a3873f6c47403f6be9ac3"
ID = "neo-guarded-chain-20261215"
SEEDS = [161014, 161015]
T = 6


@contextmanager
def worker(api, rig, inject, log):
    send, get = rig.vm["send"], rig.vm["read"]
    mode = "inject" if inject else "holo"
    with rig.vm["process"]([rig.worker, mode]) as proc:
        total = count = 0
        while True:
            offset, n = struct.unpack("<II", get(proc, 8))
            if offset == 0xffffffff:
                api.need(n == 1024, "width")
                break
            count += 1
            total += n
            api.need(0 < n <= 1 << 20 and total < 3*rig.reader.size, "read budget")
            if count%1024 == 0:
                rig.room()
            send(proc, rig.reader.read_at(offset, n))
        api.need((count, total) == (23464, 1537627008), "archive access")
        entry = dict(mode=mode, reads=count, streamed=total, steps=0)
        log.append(entry)
        print("loaded", mode, flush=True)

        def forward(x, a=None):
            api.need((a is not None) == inject and x.shape[1:] == (1024,) and
                     (not inject or a.shape == (len(x), 6144)), "input")
            widths = [1024]+([6144] if inject else [6144]*3)+[1024]
            rows = []
            for i, v in enumerate(x):
                rig.room()
                buf = struct.pack("<I", (i << 16)+1024)+v.astype("<f4").tobytes()
                if inject:
                    buf += a[i].astype("<f4").tobytes()
                send(proc, buf)
                rows.append(np.frombuffer(get(proc, 4*sum(widths)), "<f4"))
                entry["steps"] += 1
            y = np.stack(rows)
            api.need(np.isfinite(y).all(), "finite")
            return [np.ascontiguousarray(z) for z in np.split(y, np.cumsum(widths)[:-1], axis=1)]

        yield forward
        send(proc, bytes(4))
        api.need(proc.wait(timeout=30) == 0 and not proc.stdout.read(1), "worker exit")


def tracking(c, x):
    return dict(all=c.digest(x), steps=[c.digest(t) for t in x])


def main(mode, controller):
    api = runtime()
    p = api.load("g-pipeline", PIPE)
    ext = api.load("g-external", p.EXTERNAL)
    api.need(mode == "chain" and api.pin("g-neural_chain", controller).resolve() ==
             Path(__file__).resolve(), "controller")
    rig = api.Rig()
    registry = p.attach(api, rig)
    c, f = rig.session.c, rig.session.f
    attempt = api.Attempt(rig, ID, controller)
    attempt.record.update(guest=p.CHAIN, base_guest=api.MIXED)
    rig.open_archive()
    meta = ext.metadata(rig.reader)
    def get(name, dims, kind, size):
        return ext.tensor(api, rig.reader, meta, name, dims, kind, size)
    raw = get(b"blk.0.attn_qkv.weight", (1024, 6144), 30, 6144*2048)
    kernel = get(b"blk.0.ssm_conv1d.weight", (4, 6144), 0, 6144*16)
    w = np.frombuffer(raw, "<u2").reshape(6144, 1024)
    k = np.frombuffer(kernel, "<f4").reshape(6144, 4)
    data = []
    records = []
    for j, seed in enumerate(SEEDS):
        source = c.sensor(c.objects(np.random.default_rng(seed), T), "A")
        pre = ext.normalize(api, rig.reader, meta, source)
        x = f.bf16(pre)
        results, values = {}, {}
        arms = list(p.MODES) if j == 0 else ["live", "history_off"]
        for name in arms+["reseed"]:
            msg, y = p.run(api, rig, x, w, k, "live" if name == "reseed" else name,
                           0xDEADBEEF if name == "reseed" else 17)
            results[name] = msg
            if y is not None:
                values[name] = y
        data.append((source, pre, x, values))
        records.append(dict(seed=seed, source=c.digest(source), pre=c.digest(pre), inputs=c.digest(x),
                            arms=results))
    log = []
    with worker(api, rig, True, log) as forward:
        for row, (source, pre, x, values) in zip(records, data, strict=True):
            for name, y in values.items():
                tapped, supplied, result = forward(source, y)
                api.need(supplied.tobytes() == y.tobytes(), "supply")
                row["arms"][name].update(hidden=tracking(c, result), tapped=c.digest(tapped))
    lock = Path("relay")/(ID+"-predictions.json")
    frozen = dict(id=ID, archive=rig.api.PACKED, controller=controller, worker=p.WORKER,
                  image=p.CHAIN, registry=registry, tensors=[api.sha(raw),api.sha(kernel)],
                  panels=records)
    encoded = api.encode(frozen)+b"\n"
    rig.svc["durable_write"](lock, encoded)
    api.need(lock.read_bytes() == encoded, "prediction seal")
    print("sealed before native", api.sha(encoded), flush=True)

    comparisons = []
    activate = api.load("g-check_words", p.MATH).activation
    with worker(api, rig, False, log) as forward:
        probes = np.random.default_rng(120815).normal(0,.02,(6,1024)).astype("<f4")
        base = np.vstack([forward(z[None, :])[-1] for z in probes])
        api.need(c.digest(base) == c.REF, "unchanged native reference")
        for row, (source, pre, x, values) in zip(records, data, strict=True):
            t0 = time.monotonic()
            norm, q, conv, y, final = forward(source)
            duration = time.monotonic()-t0
            reference = tracking(c, final)
            arms = row["arms"]
            stages = [p.stage(z) for z in (q, conv, y)]
            info = dict(native_hidden=reference, native_stages=stages, native_seconds=duration,
                        pre=ext.compare(c, pre, norm), arms={})
            for name, supplied in values.items():
                rec = arms[name]
                m = rec["mode"]
                direct = p.emulate(x, w, k, m, rec["lane"], activate)
                matches = [a==b for a,b in zip(rec["hidden"]["steps"], reference["steps"], strict=True)]
                info["arms"][name] = dict(against_native=[a==b for a,b in zip(rec["stages"],stages,strict=True)],
                    against_oracle=p.compare_stages(rec,direct), terminal=ext.compare(c, supplied, y),
                    hidden_equal=matches, tapped_equal=rec["tapped"] == c.digest(norm))
            comparisons.append(info)
            print("live", row["seed"], info["arms"]["live"], flush=True)
    api.need(lock.read_bytes() == encoded, "seal changed")
    attempt.finish(image=p.CHAIN, registry=registry, pipeline=PIPE, runtime=RUNTIME,
                   predictions=api.sha(encoded), comparisons=comparisons,
                   io=log, model=rig.close_archive())


if __name__ == "__main__":
    main(*sys.argv[1:])
