"""CatCAS split sender and receiver. The controller has no test seed or scoring path."""
from contextlib import contextmanager
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

STUDY = "neo-relay-blind-20261215"
COMMITMENT = "86a927a06ed7fa81c03d26625713945504177ca5a0fa1a87e6224712b208b457"
GOALS = "5cb74cf1071378208597f2058187ac6b4663772ffa580ec66db6422187d5ca79"
PINS = {
    "blind": "fb5f179f298c1406effac8b2f9c3aa72c26e6e4db14e9fd85ca16a0c762b311e",
    "geometry": "da3ff1d3ac9792fc3f9d9bddf6273b3bd99235287619c43abc2836bfdd33fbbf",
    "exchange": "2b0cc8cbe091229a3d521d7f455a5e2e8163943be00dfefd9dcbc0db7ef017bb",
    "forward": "767571f46eb072ce03ce89895eca45e01fc25c34e9004fa8e550722f5f3dc389",
}
ARMS = ("aligned", "suppressed", "unaligned", "wrong_pairs", "analytic")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verified(prefix, digest):
    require(len(digest) == 64 and bytes.fromhex(digest).hex() == digest, "digest")
    path = Path("bin") / (prefix + "-" + digest[:14])
    require(path.is_file() and not path.is_symlink() and sha(path.read_bytes()) == digest, prefix)
    return path


def modules():
    for name, digest in PINS.items():
        source = verified("holo-"+name, digest)
        require(name not in sys.modules, "duplicate module")
        loader = SourceFileLoader(name, str(source))
        spec = importlib.util.spec_from_loader(name, loader)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        loader.exec_module(mod)
    return (sys.modules[n] for n in ("blind", "exchange", "forward"))


def unpack_request(raw, b):
    # Calibration is public. Only two schedules of packet streams follow it.
    width = 32*8*8
    require(len(raw) == width + 4*b.N*b.PACKET.size, "request extent")
    anchors = b.matrix(np.frombuffer(raw[:width], "<f8").reshape(32, 8), (32, 8))
    packets = [raw[i:i+b.PACKET.size] for i in range(width, len(raw), b.PACKET.size)]
    for p in packets:
        b.unpack(p)
    groups = [packets[i:i+b.N] for i in range(0, len(packets), b.N)]
    for first, second in (groups[:2], groups[2:]):
        require(len(set(first)) == b.N and sorted(first) == sorted(second) and
                all(x != y for x, y in zip(first, second, strict=True)), "presentation")
    require(all(x[-16:] == y[-16:] for x, y in zip(groups[0], groups[2], strict=True)),
            "heading pairing")
    return anchors, groups


def predict(factories, groups):
    views = {}
    for name in ARMS:
        schedules = groups[2:] if name == "suppressed" else groups[:2]
        factory = factories["aligned" if name == "suppressed" else name]
        results = []
        for packets in schedules:
            print("begin", name, len(results), flush=True)
            if name == "analytic":
                evaluate = factory()
                result = [evaluate(p) for p in packets]
            else:
                with factory() as evaluate:
                    result = [evaluate(p) for p in packets]
            y = np.stack(result)
            require(y.shape == (64, 8, 2) and np.isfinite(y).all(), "invalid views")
            results.append(y.tolist())
        views[name] = results
    return views


def execute(role, digest, run):
    require(role in ("sender", "receiver", "check") and
            Path.cwd() == Path("/home/neo3000/neo-inference") and
            os.uname().nodename == "catcas" and os.geteuid() == os.getuid() == 1000, "host")
    require(verified("relay-isolate", run).resolve() == Path(__file__).resolve(), "controller")
    b, e, f = modules()
    api = f.tape_api()
    rig = api["Rig"]()
    rig.worker = api["pinned"]("holo-latent", e.STRICT)
    if role == "check":
        print("preflight", STUDY, rig.minimum, rig.worker)
        return
    result = Path("relay") / (STUDY + "-" + role + ".json")
    require(not result.exists() and not result.is_symlink(), "attempt exists")
    raw = verified("relay-"+role, digest).read_bytes()
    if role == "sender":
        require(digest == GOALS, "uncommitted challenge")
        goals = b.matrix(np.frombuffer(raw, "<f8").reshape(64, 2), (64, 2))
        f.predecessor(rig, e.NEXT, "090fbadb00c2d6ba00d4c9bfa97cb923bca7d0f87a8fea591b6431884f49b984")
    else:
        for forbidden in (Path("bin")/("relay-sender-"+GOALS[:14]), Path("runs"),
                          result.with_name(STUDY+"-sender.json")):
            require(not os.access(forbidden, os.R_OK), "sender data visible")
        anchors, groups = unpack_request(raw, b)
    a, base, body = np.random.default_rng(131215).normal(0, .02, (3, 2, 1024))
    rig.open_archive()
    ticket = ("started "+STUDY+" "+role).encode()
    rig.svc["durable_write"](result, ticket)
    stats, start = [], time.monotonic()

    @contextmanager
    def worker():
        with f.worker(rig, "holo", stats) as forward:
            yield forward

    if role == "sender":
        with worker() as forward:
            frame, on, off = b.sender(forward, rig, api, a, goals)
        b.validate_codes(on, off)
        require(len(rig.log) == 128 and [s["observations"] for s in stats] == [96], "sender calls")
        data = dict(anchors=frame.tolist(), on=on.tolist(), off=off.tolist())
    else:
        with worker() as train:
            factories = b.fit_receivers(train, rig, api, anchors, base, body, worker)
        data = dict(views=predict(factories, groups))
        require([s["observations"] for s in stats] == [608]+[512]*8, "receiver calls")
    data.update(study=STUDY, role=role, inputs=digest, controller=run,
                commitment=COMMITMENT, workers=stats, seconds=time.monotonic()-start, **rig.close())
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":")).encode()+b"\n"
    print("sealed", result, rig.svc["publish"](result, encoded, ticket))


if __name__ == "__main__":
    execute(*sys.argv[1:])
