"""Opt-in V12 OP 44 profile. Keep operands and receipts in the private CatCAS deployment."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys

import numpy as np

GUEST = "671eece8a3535445adde9fc72a7082b5a56154e6ccc1c435041e2b6a06e6966d"
CODEC = "acfcf05cbf6057769984bad509946eefe51579d5b5bc5b12acab4e1a53b21b8c"
WORKER = "b948608fb3602af266c2913844d8a4ed1091f43740ef2b93f07bbe40c4228235"
ARCHIVE = Path("models/qwen35-08b-lossless-v1.holo")
PACKED = "be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f"
IR = "2319f14ef10fc8bf40decf1687912bbdfaa4b978a7a7c60ba0f2b792d59d0067"
QKV = 10961696 + 508727424
CAL = "neo-holo-v12-weights-20261215"


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def u32(*v):
    return struct.pack("<%dI" % len(v), *v)


def bf16(x):
    a = np.ascontiguousarray(x, dtype="<f4").view("<u4")
    return ((a + 0x7fff + ((a >> 16) & 1)) >> 16).astype("<u2").tobytes()


def floats(b):
    return (np.frombuffer(b, "<u2").astype("<u4") << 16).view("<f4")


def pinned(name, h):
    f = Path("bin") / (name + "-" + h[:14])
    need(not f.is_symlink() and sha(f.read_bytes()) == h, name)
    return str(f)


class Rig:
    def __init__(self):
        self.worker = pinned("holo-latent", WORKER)
        self.guest = pinned("holo-v12", GUEST)
        self.codec = runpy.run_path(pinned("holo-codec", CODEC))
        self.ir = runpy.run_path(pinned("ir-driver", IR))
        pins = self.ir["PINS"]
        self.svc, self.vm, self.runner, self.compiler = [
            runpy.run_path(pinned(prefix, pins[k])) for k, prefix in (
                ("service", "neo10-service"), ("transport", "neo10-runner"),
                ("runner", "neo11-runner"), ("compiler", "ir-compiler"))]
        self.cg, _ = self.svc["service"]()
        need(os.getpriority(os.PRIO_PROCESS, 0) >= 10, "priority")
        for path, h in self.vm["BIND"].items():
            need(not path.is_symlink() and self.codec["sha"](path) == h, "firmware")
        self.minimum = self.room()
        need(self.minimum > 12 << 30, "initial headroom")
        self.log = []
        self.registry = None

    def room(self):
        now = self.svc["headroom"]()
        need(now > 6 << 30, "headroom")
        self.minimum = min(getattr(self, "minimum", now), now)
        return now

    def open_archive(self):
        need(not ARCHIVE.is_symlink() and self.codec["sha"](ARCHIVE) == PACKED, "archive identity")
        self.stream = ARCHIVE.open("rb")
        self.reader = self.codec["Reader"](self.stream, self.codec["PILOT"])
        need(self.reader.size == self.codec["SIZE"], "GGUF extent")
        self.qkv = self.reader.read_at(QKV, 8192)

    def boot(self, op, data, seed):
        self.room()
        packet = self.runner["frame"](op, data, hashlib.sha256(data).digest(), seed)
        # Retain exact replay inputs in the private run store, never public fixtures.
        target = Path("runs") / ("v12-" + sha(packet) + ".holo")
        need(not target.is_symlink(), "input link")
        if not target.exists():
            self.svc["durable_write"](target, packet)
        need(target.read_bytes() == packet, "packet")
        qdir = self.vm["QDIR"]
        cmd = [str(self.vm["QEMU"]), "-L", str(qdir), "-machine", "pc,accel=tcg",
               "-m", "128M", "-smp", "1", "-no-user-config", "-nodefaults",
               "-display", "none", "-nic", "none", "-monitor", "none",
               "-serial", "stdio", "-no-reboot", "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04",
               "-kernel", self.guest, "-initrd", str(target)]
        p = subprocess.run(cmd, input=b"", stdout=subprocess.PIPE, timeout=25,
                           env=dict(os.environ, LD_LIBRARY_PATH=str(qdir.resolve())))
        entries = self.runner["decoded"](p)
        need(entries and entries[-1]["tape_restored_exact"], "tape")
        return entries, sha(packet)

    def measure(self, x, weights, disabled=False, seed=17):
        if self.registry is None:
            (entry,), _ = self.boot(42, b"", seed)
            self.registry = entry["modules"]
            need(self.registry[-1]["op"] == self.ir["NEO"] and self.registry[-1]["bw"] == 16,
                 "registry")
        x = np.asarray(x, dtype="<f4")
        need(x.shape == (1024,) and np.isfinite(x).all(), "hidden")
        hx = x.tobytes()
        n = len(weights) // 8192
        need(1 <= n <= 14 and len(weights) == 8192*n and
             np.isfinite(floats(weights)).all(), "weight geometry")
        Node = self.compiler["IrNodeSpec"]
        nodes = []
        for i in range(n):
            row = weights[i*8192:(i+1)*8192]
            args = {} if i < n-1 else dict(pred_kind="LT", pred_slot=4, pred_val=2, next_false=n+1)
            nodes.append(Node(self.ir["NEO"], u32(11, 200, 0) + hx + row + u32(int(disabled)),
                              next_true=i+1, **args))
        nodes.extend([Node(43, u32(0, 0xc0ffee43, 1)), Node(45, u32(0, 0x4b555241))])
        raw, meta = self.compiler["compile_catalytic_ir"](nodes, self.registry, max_steps=n+2)
        need(meta["ir_sha256"] == sha(raw), "compiler")
        entries, tag = self.boot(44, raw, seed)
        *leaves, chosen, end = entries
        old = self.ir["tape"](seed)
        need(len(leaves) == n and end["initrd_sha256"] == tag and end["preflight_ok"]
             and not end["step_cap_hit"] and not end["stopped_on_dirty_node"]
             and end["nodes_executed"] == end["nodes_restored"] == n+1
             and end["sha_tape_before"] == end["sha_tape_after"] == sha(old), "IR return")
        # Only emitted guest accumulators can supply the message. The integer
        # oracle is a post-execution check and never repairs a failed result.
        vec, winners = [], []
        for i, leaf in enumerate(leaves):
            data = bytes.fromhex(leaf["dyadic"])
            need(len(data) == 288 and sha(data) == leaf["exact"] and leaf["head"] == 200
                 and leaf["opcode"] == self.ir["NEO"] and leaf["tape_restored_exact"]
                 and (leaf["input_tape"] == leaf["mid"]) == disabled, "projection")
            vals = [int.from_bytes(data[j:j+72], "little", signed=True) for j in range(0, 288, 72)]
            ref = [0]*4 if disabled else self.vm["direct"](hx, weights[i*8192:(i+1)*8192])
            need(vals == ref, "dyadic parity")
            winners.append(vals.index(max(vals)))
            vec.extend(v / (1 << 282) for v in vals)
        op = self.ir["branch"](winners[-1])
        last = n + int(op == 45)
        buses = end["step_bus_snapshots"]
        need(chosen["opcode"] == op and chosen["tape_restored_exact"] and
             end["executed_opcodes"] == [self.ir["NEO"]]*n + [op] and
             end["executed_nodes"] == list(range(n)) + [last] and
             [b[4] for b in buses[:-1]] == winners and end["final_bus"] == buses[-1], "route")
        trace = bytes.fromhex(sha(old))
        for i, (node, code, take, bus) in enumerate(zip(end["executed_nodes"],
                end["executed_opcodes"], end["branch_decisions"], buses, strict=True)):
            targets = (i+1, 255) if i < n-1 else (n, n+1) if i == n-1 else (255, 255)
            need(take == int(i != n-1 or op == 43), "branch bit")
            trace = hashlib.sha256(trace + bytes([i, node, take, 1]) + u32(code) +
                                   hashlib.sha256(old[:16000]).digest() + u32(*bus) +
                                   bytes([*targets, 0, 0])).digest()
        need(trace.hex() == end["in_guest_ir_trace_sha256"], "trace")
        self.log.append(dict(packet=tag, trace=trace.hex(), seed=seed, scores=4*n,
                             tape=sha(old), mid=leaves[0]["mid"], disabled=disabled,
                             consumer=op, profile=sha(np.asarray(vec, "<f8").tobytes())))
        return np.array(vec)

    def close(self):
        self.stream.close()
        events = dict(line.split() for line in (self.cg/"memory.events").read_text().splitlines())
        need(events["oom"] == events["oom_kill"] == "0" and
             int((self.cg/"memory.swap.peak").read_text()) == 0, "memory")
        return dict(guest=GUEST, archive=PACKED, codec=CODEC, worker=sha(Path(self.worker).read_bytes()),
                    qkv=sha(self.qkv), boots=self.log, minimum_available=self.minimum,
                    loaded_blocks=self.reader.loads, peak=int((self.cg/"memory.peak").read_text()),
                    swap=0, oom=0)


def calibrate(rig, live):
    if live:
        rig.open_archive()
        rows = rig.qkv
        x = floats(rows).reshape(4, 1024)[3]
    else:
        x = np.linspace(0.01, 0.04, 1024, dtype="<f4")
        rows = bf16(np.arange(4)[:, None] * x)
    bank = rows * 9
    a = rig.measure(x, bank)
    b = rig.measure(x, bank, seed=293)
    off = rig.measure(x, bank, disabled=True)
    need(np.array_equal(a, b) and np.any(a) and not off.any() and
         rig.log[0]["consumer"] != rig.log[-1]["consumer"], "intervention")
    return dict(on=a[:4].tolist(), off=off[:4].tolist(), seeds_agree=True)


if __name__ == "__main__":
    need(sys.argv[1:] in (["public"], ["weights"]), "mode")
    r = Rig()
    if sys.argv[1] == "public":
        print(calibrate(r, False))
    else:
        out = Path("runs") / (CAL + ".json")
        claim = b"weight calibration started"
        r.svc["durable_write"](out, claim)
        metrics = calibrate(r, True)
        result = dict(id=CAL, metrics=metrics, **r.close())
        print(r.svc["publish"](out, json.dumps(result, indent=2, allow_nan=False).encode()+b"\n", claim))
