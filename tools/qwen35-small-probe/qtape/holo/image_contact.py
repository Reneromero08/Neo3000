"""Dedicated CatCAS services for the cross-checkpoint image experiment."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

INPUT = "3831e7e0cbe70505a84a7d51ef2cda44ec266cfb4427609c680806285cd07f08"
SOURCES = {"isolate": "52672be0f2be5564cc67569425ca873bc0e634c3fc684c57bb325bc8301fa83d",
           "minilm": "e1768991abc183e4e5091538602a27a921b309bb7229220ea3cbab198e5a698b",
           "codebook": "377d4d521714089f8365edb00a01465fed58de22cce8b488394e18774a8d10b5",
           "image_channel": "685b2d44770288a28a80aa2c78e93f02a23cfb91133a4738a5e3c3c5f4703449"}


def load(name):
    prefix = "relay-" + name.replace("_", "-")
    sha = SOURCES[name]
    f = Path("bin") / (prefix+"-"+sha[:14])
    if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest() != sha:
        raise ValueError("unverified helper")
    loader = SourceFileLoader(name, str(f))
    module = module_from_spec(spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


def accounting(rig):
    rig.room()
    events = dict(line.split() for line in (rig.cg/"memory.events").read_text().splitlines())
    if events["oom"] != "0" or events["oom_kill"] != "0" or int((rig.cg/"memory.swap.peak").read_text()):
        raise ValueError("resource failure")
    return dict(minimum_available=rig.minimum, peak=int((rig.cg/"memory.peak").read_text()),
                swap=0, oom=0)


def execute(role, digest, controller):
    if os.getuid() != os.geteuid() or os.getuid() != 1000 or os.uname().nodename != "catcas":
        raise ValueError("dedicated machine only")
    i, c = load("isolate"), load("image_channel")
    c.check(i.verified("relay-images", controller).resolve() == Path(__file__).resolve(), "controller")
    b, e, f = i.modules()
    api = f.tape_api()
    rig = api["Rig"]()
    rig.worker = api["pinned"]("holo-latent", e.STRICT)
    if role == "check":
        mini = load("minilm")
        i.verified("mini-six", mini.CHECKPOINT)
        i.verified("relay-v14", load("codebook").GUEST)
        print("verified", c.STUDY, rig.minimum)
        return
    if role == "public":
        bank = np.random.default_rng(104).standard_normal((16, 64))
        v = load("codebook")
        v.evaluate(rig, api, bank)
        print("V14 public control matched", accounting(rig))
        return
    c.check(role in ("sender", "receiver", "v14"), "role")
    stem = Path("relay")/c.STUDY
    result = Path(str(stem)+"-"+role+".json")
    claim = (c.STUDY+" "+role).encode()
    start = time.monotonic()
    if role == "sender":
        c.check(digest == INPUT, "challenge")
        raw = i.verified("images-goals", INPUT).read_bytes()
        images = np.frombuffer(raw, dtype=np.uint8).reshape(640, 64)
        rig.open_archive()
        stats = []
        rig.svc["durable_write"](result, claim)
        with f.worker(rig, "holo", stats) as run:
            data = c.send(images, run, rig, api)
        c.check(len(rig.log) == 256 and stats[0]["observations"] == 640, "sender cost")
        data.update(workers=stats, **rig.close())
    elif role == "receiver":
        for blocked in ("runs", "models", "bin/images-goals-"+INPUT[:14], str(stem)+"-sender.json"):
            c.check(not os.access(blocked, os.R_OK), "visible sender or test images")
        wire = json.loads(i.verified("images-receive", digest).read_bytes())
        c.check(set(wire) == {"reference", "examples", "labels", "frame", "messages"}, "schema")
        mini = load("minilm")
        path = i.verified("mini-six", mini.CHECKPOINT)
        rig.svc["durable_write"](result, claim)
        weights = mini.weights(path)
        reference = mini.conformance(weights)
        print("numerics", reference)
        counts = []

        def run(x):
            rig.room()
            counts.append(len(x))
            return mini.encode(weights, x)

        data = c.receive(wire, run, sys.modules["geometry"])
        c.check(counts == [1280, 768]+[128]*8, "receiver cost")
        data.update(reference_error=reference, encoder=mini.CHECKPOINT, observations=counts,
                    **accounting(rig))
    else:
        raw = Path(str(stem)+"-sender.json").read_bytes()
        c.check(i.sha(raw) == digest, "changed calibration")
        cal = json.loads(raw)
        c.check(cal["inputs"] == INPUT and cal["role"] == "sender", "source")
        rig.svc["durable_write"](result, claim)
        data = load("codebook").evaluate(rig, api, cal["v14_source"])
        data.update(**accounting(rig))
    data.update(study=c.STUDY, role=role, inputs=digest, controller=controller, sources=SOURCES,
                commitment=c.COMMIT, seconds=time.monotonic()-start)
    raw = json.dumps(data, allow_nan=False, separators=(",", ":")).encode()+b"\n"
    print("sealed", result, rig.svc["publish"](result, raw, claim))


if __name__ == "__main__":
    execute(*sys.argv[1:])
