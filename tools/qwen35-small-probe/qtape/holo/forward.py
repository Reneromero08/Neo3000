"""Single-observation Qwen path. No text, token IDs, shared KV or vocabulary head."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import resource
import runpy
import struct
import subprocess
import sys
import time

import numpy as np

TAPE = "62dba73dd71baae01d386af833f2a88fb54941bd7e8b6dc115a819650095a080"
PARITY = "neo-holo-embeddings-20261215"


def tape_api():
    import hashlib
    p = Path("bin") / ("holo-tape-" + TAPE[:14])
    if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest() != TAPE:
        raise ValueError("wrong tape client")
    return runpy.run_path(str(p))


@contextmanager
def worker(rig, mode, stats):
    need = rig.vm["need"]
    get = rig.vm["read"]
    send = rig.vm["send"]
    if mode == "dense":
        need(rig.codec["sha"](rig.vm["MODEL"]) == rig.codec["PILOT"], "dense model identity")
    else:
        need(mode == "holo" and rig.reader.ready, "archive preflight")
    rig.room()
    start = time.monotonic()
    info = dict(mode=mode, reads=0, sent=0, observations=0)
    with rig.vm["process"]([rig.worker, mode]) as p:
        while True:
            offset, n = struct.unpack("<II", get(p, 8))
            if offset == 0xffffffff:
                need(n == 1024, "handshake")
                break
            need(mode == "holo" and n > 0, "unrequested file data")
            if info["reads"] % 1024 == 0:
                rig.room()
            send(p, rig.reader.read_at(offset, n))
            info["reads"] += 1
            info["sent"] += n
            need(info["sent"] < rig.reader.size*3, "read budget")
        need((info["sent"] > 1 << 30) == (mode == "holo"), "source selection")
        info["load_seconds"] = round(time.monotonic()-start, 3)
        stats.append(info)
        print("ready", mode, info["reads"], "reads", info["load_seconds"], "seconds", flush=True)

        def transform(rows):
            x = np.asarray(rows, dtype="<f4")
            need(x.ndim == 2 and x.shape[1] == 1024 and len(x) and np.isfinite(x).all(), "observations")
            out = np.empty_like(x)
            for i, row in enumerate(x):
                if info["observations"] % 32 == 0:
                    rig.room()
                send(p, struct.pack("<I", 1024) + row.tobytes())
                out[i] = np.frombuffer(get(p, 4096), "<f4")
                need(np.isfinite(out[i]).all(), "hidden state")
                info["observations"] += 1
            return out

        yield transform
        send(p, bytes(4))
        need(p.wait(timeout=30) == 0 and not p.stdout.read(1), "worker closure")
        info["seconds"] = round(time.monotonic()-start, 3)


def claim(rig, name):
    f = Path("runs")/(name + ".json")
    tag = ("started " + name).encode()
    rig.svc["durable_write"](f, tag)
    return f, tag


def publish(rig, ticket, result):
    path, tag = ticket
    result.update(id=path.stem, tape_client=TAPE,
                  child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                  **rig.close())
    data = json.dumps(result, indent=2, allow_nan=False).encode() + b"\n"
    print("sealed", path, rig.svc["publish"](path, data, tag), flush=True)


def predecessor(rig, name, h):
    f = Path("runs")/(name + ".json")
    if f.is_symlink() or rig.codec["sha"](f) != h or json.loads(f.read_bytes())["id"] != name:
        raise ValueError("unverified predecessor")


if __name__ == "__main__":
    api = tape_api()
    rig = api["Rig"]()
    predecessor(rig, api["CAL"], "0c845b1736dc6ce3c067e8bbb3182de4b0c10142c65542b691e763c4338e7e2c")
    rig.open_archive()
    ticket = claim(rig, PARITY)
    x = np.random.default_rng(120815).normal(0, 0.02, (6, 1024)).astype("<f4")
    stats, outputs = [], []
    for mode in ("dense", "holo"):
        with worker(rig, mode, stats) as run:
            y = run(x)
            api["need"](np.array_equal(run(x[:1]), y[:1]), "reset")
            outputs.append(y)
    digests = [api["sha"](a.tobytes()) for a in outputs]
    passed = digests[0] == digests[1] and len(np.unique(outputs[0], axis=0)) == len(x)
    publish(rig, ticket, dict(workers=stats, input=api["sha"](x.tobytes()), hidden=digests,
                              distinct=6 if passed else None, parity=passed))
    api["need"](passed, "hidden mismatch")
