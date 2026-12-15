"""Guarded CatCAS binding. No boot on import. The host enforces a finite job budget."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import time
from types import ModuleType

TAPE = "eb2c853099b16c65a7f7efcfcbe2ea40a4e2393510c59b7c0de8ce4fb4b1b7f2"
SESSION = "9ad8da91539f05fa109aeb3a7cdec75d2e7ad4e808f237339e49dd4c5f7ed20b"
MIXED = "0035ccc11ce81cc8a583f5c81ee3977f2c1af10c723bfb3744c7eb7982066d33"
STOCK = "6e54bb182223fe59d649698416279e00aa8824dc3d9d1e0134e38a6d4909ae66"
TRANSPORT = {55: 155, 57: 157, 58: 158}
NAMES = {155: "NE15_GUARD", 157: "NE15_PROJECT", 158: "NE15_VOTE"}
LIMIT = 8 << 30
HIGH = 6 << 30


def need(test, label):
    if not test:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(prefix, h):
    need(re.fullmatch(r"[a-z0-9_-]+", prefix) and re.fullmatch(r"[a-f0-9]{64}", h), "address")
    path = Path("bin")/(prefix+"-"+h[:14])
    need(not path.is_symlink() and path.is_file() and sha(path.read_bytes()) == h, prefix)
    return path


def load(prefix, h):
    p = pin(prefix, h)
    m = ModuleType(prefix)
    m.__file__ = str(p)
    raw = p.read_bytes()
    need(sha(raw) == h, "module changed")
    exec(compile(raw, str(p), "exec"), m.__dict__)
    return m


def check_limits(cg):
    for field, expected in (("memory.max", LIMIT), ("memory.high", HIGH), ("memory.swap.max", 0)):
        need((cg/field).read_text().strip() == str(expected), field)


def service():
    group = Path("/proc/self/cgroup").read_text().strip()
    need(os.uname().nodename == "catcas" and os.geteuid() == os.getuid() == 1000 and
         re.fullmatch(r"0::/system.slice/neo-catcas-[a-z0-9-]+\.service", group), "job origin")
    cg = Path("/sys/fs/cgroup"+group[3:])
    check_limits(cg)
    need(os.getpriority(os.PRIO_PROCESS, 0) >= 10 and os.sched_getaffinity(0) == set(range(6)),
         "process policy")
    need(os.statvfs(".").f_bavail * os.statvfs(".").f_frsize > 2 << 30, "disk space")
    return cg


def check_registry(stock, mixed):
    for reg, size in ((stock, 57), (mixed, 60)):
        need(reg["n_registered_modules"] == len(reg["modules"]) ==
             len({m["op"] for m in reg["modules"]}) == size and
             reg["stage_commit_version"] == 1 and reg["hardening_version"] == 151, "registry")
    need(stock["modules"] == mixed["modules"][:57], "stock modules changed")
    for module, (op, address) in zip(mixed["modules"][57:], TRANSPORT.items(), strict=True):
        need(module == dict(op=address, name=NAMES[address], lo=0, hi=3071, sc=3072, br=0,
                            bw=0, cp=0, receipt_op=op, payload_sha256=True, full_tape=True),
             "external ABI")


class Rig:
    def __init__(self):
        self.cg = service()
        self.api = load("holo-tape", TAPE)
        self.session = load("v15-session", SESSION)
        t = self.api
        pins = runpy.run_path(t.pinned("ir-driver", t.IR))["PINS"]
        self.svc, self.vm, self.runner = [runpy.run_path(t.pinned(prefix, pins[key]))
            for key, prefix in (("service", "neo10-service"), ("transport", "neo10-runner"),
                                ("runner", "neo11-runner"))]
        self.codec = runpy.run_path(t.pinned("holo-codec", t.CODEC))
        for path, expected in self.vm["BIND"].items():
            need(not path.is_symlink() and self.codec["sha"](path) == expected, "firmware")
        self.minimum = self.room()
        need(self.minimum > 12 << 30, "initial headroom")
        self.boots = 0
        self.log = []
        self.start = time.monotonic()
        self.guest = str(pin("g-mixed", MIXED))
        self.registry = None

    def room(self):
        avail = self.svc["headroom"]()
        need(avail > 6 << 30 and int((self.cg/"memory.current").read_text()) < HIGH, "headroom")
        self.minimum = min(getattr(self, "minimum", avail), avail)
        return avail

    def accounting(self):
        check_limits(self.cg)
        ev = dict(line.split() for line in (self.cg/"memory.events").read_text().splitlines())
        swap = int((self.cg/"memory.swap.peak").read_text())
        need(swap == int(ev["oom"]) == int(ev["oom_kill"]) == int(ev["max"]) == 0, "memory pressure")
        return dict(minimum_available=self.minimum, peak=int((self.cg/"memory.peak").read_text()),
                    max_bytes=LIMIT, high_bytes=HIGH, swap=0, oom=0, memory_events=ev,
                    boots=self.boots, elapsed=time.monotonic()-self.start)

    def open_archive(self):
        self.api.Rig.open_archive(self)

    def close_archive(self):
        self.stream.close()
        return dict(archive=self.api.PACKED, loads=self.reader.loads)

    def call(self, address, data, seed, receipt):
        # Reuse exactly the previous TCG launch and immutable private packet store.
        (msg,), h = self.api.Rig.boot(self, address, data, seed)
        self.boots += 1
        before = self.session.w.marked(seed)
        need(msg["opcode"] == receipt and msg["initrd_sha256"] == h and
             msg["tape_restored_exact"] is True and
             before == msg["sha_tape_before"] == msg["sha_tape_after"], "packet or restoration")
        return msg, h

    def register(self):
        self.guest = str(pin("g-stock", STOCK))
        stock, _ = self.call(42, b"", 17, 42)
        self.guest = str(pin("g-mixed", MIXED))
        self.registry, _ = self.call(42, b"", 17, 42)
        check_registry(stock, self.registry)
        return sha(encode(self.registry["modules"]))

    def boot(self, op, data, seed):
        need(self.registry is not None and op in TRANSPORT, "unregistered projection")
        msg, h = self.call(TRANSPORT[op], data, seed, op)
        return (msg,), h

    def link(self):
        need(self.registry is not None, "no registry")
        rig = self
        class Link(self.session.w.Link):
            def __init__(self):
                self.rig = rig
                self.registry = rig.registry["initrd_sha256"]
                self.history = []

            def seal(self, *args):
                return dict(super().seal(*args), guest=MIXED)
        return Link()


class Attempt:
    def __init__(self, rig, name, controller):
        need(re.fullmatch("neo-[a-z0-9-]+", name), "trial name")
        self.rig, self.name = rig, name
        self.path = Path("relay")/(name+".json")
        self.ticket = encode(dict(id=name, controller=controller, state="started"))
        rig.svc["durable_write"](self.path, self.ticket)
        self.record = dict(id=name, controller=controller, guest=MIXED)

    def finish(self, **fields):
        need(not self.record.keys() & fields.keys(), "duplicate field")
        self.record.update(fields, resources=self.rig.accounting())
        print("sealed", self.name, self.rig.svc["publish"](self.path, encode(self.record)+b"\n",
                                                         self.ticket), flush=True)
