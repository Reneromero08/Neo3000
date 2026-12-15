"""Standalone chain 161. Only terminal activations travel back from the guest."""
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


CHAIN = "2e0ef4c2d37f08cd36a11bee86fec35f5c5defc030369d0a6c050ba47f221356"
WORKER = "89ca6e32ff753efd4c89e150a235ca17a1d870bad4dfe11de492f2c09fb3663b"
EXTERNAL = "ed802439a8c2c1fcc5ef29897802a23aedd2054466a5b1844e2cc1bf9ea57bff"
MATH = "69cfcb662e4b5cfa35cdda02017393fd7e971131db2b1e0af2d724c02c753489"
MODES = ["live", "write_off", "history_off", "unchecked", "guarded", "silu_off", "conv_off", "refuse"]


def stage(x):
    t, d = x.shape
    chunks = x.reshape(t, d//64, 64).transpose(1, 0, 2)
    return hashlib.sha256(b"".join(hashlib.sha256(a.tobytes()).digest() for a in chunks)).hexdigest()


def compare_stages(msg, arrays):
    return [stage(x) == h for x, h in zip(arrays, msg["stages"], strict=True)]


def packet(x, w, k, mode, lane):
    t, n = x.shape
    d = len(w)
    if not (n == 1024 and 1 <= t <= 8 and 0 < d <= 6144 and not d%64 and
            w.shape == (d, n) and k.shape == (d, 4) and 0 <= lane < d and
            x.dtype == w.dtype == np.dtype("<u2") and k.dtype == np.dtype("<f4")):
        raise ValueError("shape")
    header = struct.pack("<8I", 0x3148434e, 1, t, d, MODES.index(mode), lane, n, 0)
    return header+x.tobytes()+w.tobytes()+k.tobytes()


def attach(api, rig):
    rig.register()
    rig.guest = str(api.pin("g-chain", CHAIN))
    rig.worker = str(api.pin("g-worker", WORKER))
    index, h = rig.call(42, b"", 17, 42)
    api.need(index["modules"][:-1] == rig.registry["modules"] and
             index["n_registered_modules"] == 61 and
             index["modules"][-1] == dict(op=161, name="NEO_QKV_CHAIN", lo=0, hi=1535,
                 sc=1536, br=0, bw=0, cp=0, receipt_op=161, payload_sha256=True, full_tape=True),
             "chain ABI")
    return api.sha(api.encode(index["modules"]))


def run(api, rig, x, w, k, mode, seed=17, lane=7):
    data = packet(x, w, k, mode, lane)
    start = time.monotonic()
    msg, h = rig.call(161, data, seed, 161)
    elapsed = time.monotonic()-start
    api.need(msg["error"] == (2 if mode=="refuse" else 0) and
             msg["repaired"] == int(mode=="guarded"), "arithmetic or repair error "+str(msg["error"]))
    out = dict(mode=mode, seed=seed, lane=lane, seconds=elapsed, bytes_in=64+len(data),
               receipt_bytes=len(api.encode(msg)), receipt=api.sha(api.encode(msg)), packet=h,
               tape=msg["sha_tape_before"], returned=msg["sha_tape_after"], repairs=msg["repaired"],
               error=msg["error"])
    if msg["error"]:
        api.need("activation" not in msg and "stages" not in msg, "uncommitted readback")
        return out, None
    a = np.frombuffer(bytes.fromhex(msg["activation"]), "<f4").reshape(len(x), len(w))
    api.need(np.isfinite(a).all() and stage(a) == msg["stages"][2], "emitted activation")
    out.update(stages=msg["stages"], activation=api.sha(a.tobytes()))
    print(mode, seed, round(elapsed, 2), out["activation"][:12], flush=True)
    return out, a


def emulate(x, w, k, mode, lane, activate):
    # Separate reference, used after the guest for diagnostics only.
    def expand(v):
        return (v.astype("<u4") << 16).view("<f4")
    q = np.empty((len(x),len(w)), "<f4")
    for start in range(0, len(w), 128):
        products = expand(x)[:, None, :]*expand(w[start:start+128])[None, :, :]
        q[:, start:start+128] = np.cumsum(products, dtype=np.float64, axis=-1)[:, :, -1]
    if mode == "unchecked":
        q[0, lane] *= -1
    if mode == "write_off":
        q.fill(0)
    conv = np.zeros_like(q)
    if mode != "conv_off":
        for j in range(4):
            lag = 3-j
            if mode == "history_off" and lag:
                continue
            if len(x) > lag:
                conv[lag:] += q[:len(x)-lag]*k[:, j]
    return q, conv, conv if mode=="silu_off" else activate(conv)


def public(api, rig):
    import subprocess
    subprocess.run([rig.worker, "--check"], check=True)
    activate = api.load("g-check_words", MATH).activation
    f = rig.session.f
    rng = np.random.default_rng(62751)
    x = f.bf16(rng.normal(0, .125, (6, 1024)))
    w = f.bf16(rng.normal(0, .02, (6144, 1024)))
    k = rng.normal(0, .1, (6144, 4)).astype("<f4")
    for mode in MODES:
        n = 6144 if mode=="live" else 64
        msg, out = run(api, rig, x, w[:n], k[:n], mode)
        if mode!="refuse":
            oracle = emulate(x, w[:n], k[:n], mode, 7, activate)
            api.need(all(compare_stages(msg, oracle)), "synthetic "+mode)
    for raw in (b"", packet(x,w[:64],k[:64],"live",7)[:-4]):
        msg, _ = rig.call(161, raw, 17, 161)
        api.need(msg["error"] == 5 and "activation" not in msg, "shape refusal")
    print("synthetic checks passed", rig.accounting())


def main(mode, controller):
    api = runtime()
    api.need(mode == "public" and api.pin("g-pipeline", controller).resolve() ==
             Path(__file__).resolve(), "entry")
    rig = api.Rig()
    print("chain registry", attach(api, rig))
    public(api, rig)


if __name__ == "__main__":
    main(*sys.argv[1:])
