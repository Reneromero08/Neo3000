"""One CatCAS study. Run --preflight before live. No server, network or graphics."""
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import select
import struct
import subprocess
import sys
import time
import traceback

ID = "neo-qwen35-08b-v10-loan-2026-12-14"
MODEL = Path("models/Qwen3.5-0.8B-BF16.gguf")
GGUF = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"
SERVICE = "587c0a24e7d18eecd18d1196687184e8cd71165e8f189a109914f550c73ce37c"
QDIR = Path("bin/tcg-10.0.13-neo")
QEMU = QDIR / "qemu-system-x86_64"
BIND = {
    QEMU: "d3c1a558ad220e77a4412048c8d96b44f8c2b41c7ad2a4ecfe522a4b122fe067",
    QDIR / "bios-256k.bin": "fc6d2ea888862e6b26d53fb877ab712324726eb8f44eb6baf076c64a31f1c3fb",
    QDIR / "kvmvapic.bin": "8bbe341af0ab06c3008d65b29fb961f21f63a1419297dd4db80632261046cd98",
    QDIR / "multiboot.bin": "13a3f9f119797b8776105f020f36572ce6a20fa2c60d3b8112818bfaefcdd348",
    QDIR / "multiboot_dma.bin": "46def003b1c413cc4a5880d858ca54456ad6978d5fdb6e1b7d086b2905a66df0",
}
PREFIX = (b"Copy the matching entry from the current table.\n\n"
          b"Table:\nP -> V\nQ -> W\nR -> T\nS -> U\nLookup:\nR -> T\n\n"
          b"Table:\nP -> U\nQ -> T\nR -> W\nS -> V\nLookup:\nP -> U\n\nTable:\n")
LABELS = ((604, 710, 436, 380), (357, 417, 351, 414))
ZERO = bytes(32)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).digest()


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def packet():
    return struct.pack("<8s4I32s2I", b"HOLO140", 1, 0x4e454f0a, 0, 0, bytes.fromhex(GGUF), 0, 0)


def table(keys, values):
    return PREFIX + b"".join(bytes([k]) + b" -> " + bytes([v]) + b"\n"
                             for k, v in zip(keys, values, strict=True)) + b"Lookup:\n"


def read(proc, count):
    out = bytearray()
    deadline = time.monotonic() + 150
    while len(out) < count:
        timeout = deadline - time.monotonic()
        need(timeout > 0 and select.select([proc.stdout], [], [], timeout)[0], "read timeout")
        chunk = os.read(proc.stdout.fileno(), count-len(out))
        need(chunk, f"EOF {proc.args[0]} after {len(out)}/{count} bytes")
        out.extend(chunk)
    return bytes(out)


def send(proc, data):
    proc.stdin.write(data)
    proc.stdin.flush()


@contextmanager
def process(command, **kwargs):
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, **kwargs) as p:
        try:
            yield p
        finally:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)


def factor(x, bits):
    # Exact dyadic integers in units of 2^-149 (F32) and 2^-133 (BF16).
    e = (x >> bits) & 255
    need(e != 255, "nonfinite component")
    m = (x & ((1 << bits)-1)) + ((1 << bits) if e else 0)
    return (-m if (x >> (bits+8)) else m) << max(0, e-1)


def direct(h, weights):
    x = [factor(v, 23) for v in struct.unpack("<1024I", h)]
    bank = [factor(v, 7) for v in struct.unpack("<4096H", weights)]
    return [sum(a*b for a, b in zip(x, bank[i:i+1024], strict=True))
            for i in range(0, 4096, 1024)]


def decision(scores):
    best = max(scores)
    need(scores.count(best) == 1, "tied winner")
    return scores.index(best)


def rotate(data):
    return data[len(data)//2:] + data[:len(data)//2]


def memory(rules, weights, ascii_map, layout):
    need((len(rules), len(weights), len(ascii_map)) == (4608, 8192, 512), "owner sizes")
    if layout:
        rules = rotate(rules)
        weights = b"".join(rotate(weights[i:i+2048]) for i in range(0, 8192, 2048))
    # Only the unused tail and bus are test bytes. Both loan ranges contain
    # resident data consumed by the other algorithm on the next call.
    return rules + weights + ascii_map + hashlib.shake_256(bytes([layout])).digest(3072)


def extend(chain, data):
    return digest(chain + digest(data))


def toy_weights():
    return b"".join(struct.pack("<H", w)*1024 for w in (0x3f80, 0xbf80, 0x4000, 0x3f00))


def frame(p, expected, reject=0):
    mark = read(p, 1)
    if mark == b"!":
        code = read(p, 1)[0]
        need(code == reject != 0 and p.wait(timeout=8) == 2*code+1, f"guest rejected {code}")
        return False
    need(mark == expected and not reject, f"unexpected guest frame {mark!r}, expected {expected!r}")
    return True


def boot(paths, worker, lex, owner, stage, layout, text, panel, parent=b"", fault=0,
         mutation="", reject=0):
    rules, chars, w = owner
    tape = memory(rules, w, chars, layout)
    expected = parent[-32:] if parent else ZERO
    if mutation:
        damaged = bytearray(parent)
        if mutation == "flip":
            damaged[176] ^= 1
        elif mutation == "stale":
            damaged[8] = 0
            damaged[192:] = digest(damaged[:192])
            expected = bytes(damaged[192:])
        elif mutation == "alternate":
            damaged[176] ^= 1
            damaged[192:] = digest(damaged[:192])
        else:
            raise ValueError("unknown mutation")
        parent = bytes(damaged)
    cmd = [str(QEMU), "-L", str(QDIR), "-machine", "pc,accel=tcg", "-m", "128M",
           "-smp", "1", "-no-user-config", "-nodefaults", "-display", "none",
           "-nic", "none", "-monitor", "none", "-serial", "stdio", "-no-reboot",
           "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04",
           "-kernel", paths["guest"], "-initrd", paths["packet"]]
    with process(cmd, env=dict(os.environ, LD_LIBRARY_PATH=str(QDIR.absolute()))) as p:
        frame(p, b"R")
        need(read(p, 32).hex() == GGUF, "firmware model ID")
        send(p, bytes([stage, layout, fault, len(text)]) + panel + expected +
             digest(tape) + text + tape + parent)
        chain = extend(ZERO, text)
        rows, choices = [], bytearray()
        for j in range(4):
            if not frame(p, b"T", reject if fault == 1 or mutation else 0):
                return None
            key = read(p, 1)
            want = ord('E') + j if stage == 1 else ord('J') + parent[176+j]
            need(key == bytes([want]), "guest bypassed parent")
            prompt = text + key + b" ->"
            n, = struct.unpack("<I", read(p, 4))
            need(0 < n < len(prompt), "no BPE")
            ids = read(p, n * 4)
            chain = extend(chain, ids)
            merges, mid = struct.unpack("<I32s", read(p, 36))
            need(merges == len(prompt)-n and mid != digest(tape[:16000]), "merge evidence")
            send(worker, struct.pack("<3I", n, len(prompt), stage-1) + prompt + ids)
            if lex:
                need(read(worker, 1) == b"T", "tokenizer")
                hidden = struct.pack("<1024f", *([1.0, -0.25] * 512))
            else:
                hidden = read(worker, 4096)
            send(p, hidden + digest(hidden))
            if not frame(p, b"Y", reject if fault == 2 else 0):
                return None
            raw = read(p, 288)
            chain = extend(extend(chain, hidden), raw)
            hits, mid_head, vote = struct.unpack("<I32sB", read(p, 37))
            need(hits == 1 and mid_head != digest(tape[:16000]), "head evidence")
            exact = direct(hidden, w)
            need(raw == b"".join(s.to_bytes(72, "little", signed=True) for s in exact)
                 and vote == decision(exact), "guest score mismatch")
            choices.append(vote)
            row = dict(key=key.decode(), tokens=n, merges=merges, ids=digest(ids).hex(),
                       hidden=digest(hidden).hex(), exact=digest(raw).hex(), vote=vote,
                       bpe_mid=mid.hex(), head_mid=mid_head.hex(),
                       scores=[math.ldexp(s, -282) for s in exact])
            if not lex:
                send(worker, bytes([vote]))
                *native, top = struct.unpack("<4fI", read(worker, 20))
                need(all(map(math.isfinite, native)), "nonfinite reference")
                row.update(native=native, top=top)
            rows.append(row)
        frame(p, b"C")
        cap = read(p, 224)
        body = (b"NEO10BPE" + struct.pack("<II", stage, layout) + expected + digest(tape)
                + bytes.fromhex(GGUF) + panel + chain + choices + bytes(12))
        need(cap == body + digest(body), "capsule disagrees")
        need(read(p, 16384) == tape and p.wait(timeout=10) == 1, "owner bytes not returned")
        return dict(capsule=cap.hex(), rows=rows, work_sha=digest(tape[:16000]).hex(),
                    returned_bytes=16384)


def study(paths, lex):
    cmd = [paths["worker"], str(MODEL), "lex" if lex else "live"]
    with process(cmd) as worker:
        total, used = struct.unpack("<2I", read(worker, 8))
        need((total, used) == (247587, 132), "merge table mismatch")
        rules, chars = read(worker, 4608), read(worker, 512)
        banks = [toy_weights() if lex else read(worker, 8192) for _ in range(2)]
        report = dict(merge_count=total, grammar_rules=used, rules_sha=digest(rules).hex(),
                      banks=[digest(w).hex() for w in banks], stages=[], rejected=[])
        sources = (table(b"EFGH", b"JKLM" if lex else b"KLJM"),
                   table(b"JKLM", b"ABCD" if lex else b"BDAC"))
        for layout in range(2):
            panel = digest(bytes([layout]) + b"".join(sources) + rules + chars + b"".join(banks))
            def run(stage, parent=b"", **kw):
                owner = rules, chars, banks[stage-1]
                return boot(paths, worker, lex, owner, stage, layout, sources[stage-1],
                            panel, parent, **kw)
            print("preflight" if lex else "live", "layout", layout, "F", file=sys.stderr, flush=True)
            f = run(1)
            parent = bytes.fromhex(f["capsule"])
            print("layout", layout, "G", file=sys.stderr, flush=True)
            g = run(2, parent)
            report["stages"].extend([f, g])
            if lex and not layout:
                # Positive control. Explicitly authorize a different synthetic
                # parent. Only question zero must change in the second guest.
                alt = bytearray(parent)
                alt[176] ^= 1
                alt[192:] = digest(alt[:192])
                changed = run(2, bytes(alt))
                diffs = [i for i, (a, b) in enumerate(zip(g["rows"], changed["rows"], strict=True))
                         if a["ids"] != b["ids"]]
                need(diffs == [0], "parent steering")
                report["parent_mutation_changed_queries"] = diffs
                for error in ("flip", "alternate", "stale"):
                    need(run(2, parent, mutation=error, reject=7) is None, error)
                    report["rejected"].append(error)
                for actor in (1, 2):
                    need(run(1, fault=actor, reject=20) is None, "missing inverse")
                    report["rejected"].append(["omit_bpe_inverse", "omit_head_inverse"][actor-1])
        send(worker, bytes(12))
        need(worker.wait(timeout=20) == 0, "worker exit")
    return report


def validate(manifest):
    need(set(manifest) == {"commit", "files"} and re.fullmatch("[0-9a-f]{40}", manifest["commit"]),
         "missing source binding")
    files = manifest["files"]
    need(set(files) == {"runner", "service", "guest", "packet", "worker"}, "inventory")
    paths = {}
    for name, (filename, expected) in files.items():
        p = Path(filename)
        need(p.parent == Path("bin") and not p.is_symlink() and sha(p) == expected, name)
        paths[name] = str(p)
    need(Path(__file__).samefile(paths["runner"]) and sha(paths["service"]) == SERVICE,
         "controller binding")
    need(Path(paths["packet"]).read_bytes() == packet(), "packet substitution")
    service = runpy.run_path(paths["service"])
    cg, limits = service["service"]()
    need(service["headroom"]() > 6 << 30, "less than 6 GiB free")
    for path, expected in BIND.items():
        need(not path.is_symlink() and sha(path) == expected, str(path))
    return paths, service, cg, limits


def main(mode, arg):
    manifest = json.loads(arg)
    paths, service, cg, limits = validate(manifest)
    if mode in ("--lex", "--inference"):
        need(mode == "--lex" or Path("runs", ID + ".json").read_bytes() == claim(manifest), "no claim")
        print(json.dumps(study(paths, mode == "--lex"), allow_nan=False), flush=True)
        return
    need(mode in ("--preflight", "--live"), "bad mode")
    need(not MODEL.is_symlink() and MODEL.stat().st_size == 1516744736 and sha(MODEL) == GGUF,
         "model substitution")
    def guarded(op):
        return service["observe"]([sys.executable, "-IB", paths["runner"], op, arg], cg, limits)
    pre = guarded("--lex")
    need(not pre["returncode"] and len(pre["result"]["rejected"]) == 5, "negative controls failed")
    print("vocabulary, synthetic head, parent steering and five fault controls passed", flush=True)
    if mode == "--preflight":
        return
    output = Path("runs", ID + ".json")
    lock = claim(manifest)
    service["durable_write"](output, lock)
    record = dict(id=ID, manifest=manifest, model=GGUF, qemu=BIND[QEMU],
                  preflight=pre["result"]["rejected"], rules_sha=pre["result"]["rules_sha"],
                  parent_mutation_changed_queries=pre["result"]["parent_mutation_changed_queries"])
    try:
        record.update(guarded("--inference"))
    except Exception:
        record.update(returncode=-1, failure=traceback.format_exc())
    data = (json.dumps(record, indent=2, allow_nan=False) + "\n").encode()
    print("sealed", service["publish"](output, data, lock), flush=True)
    need(record["returncode"] == 0, "live worker failed")


def claim(manifest):
    return (ID + " " + manifest["commit"] + "\n").encode()


if __name__ == "__main__":
    main(*sys.argv[1:])
