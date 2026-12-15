"""V11 packets and the dedicated CatCAS conformance test. No network client."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
import traceback

ID = "neo-qwen35-08b-v11-modules-2026-12-14"
GGUF = "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"
TRANSPORT = "c55329c213d3546296a64114595ab7f6e93e2e59b020ad3d644c6ac1f84f6d00"
WORKER = "073eda23839f660620bae9c957fd8d491eff026418f4b57a9b51ea2e4107afef"
SERVICE = "587c0a24e7d18eecd18d1196687184e8cd71165e8f189a109914f550c73ce37c"
IMAGES = {"mini", "full", "both", "example", "lex", "rows_tiles", "lex_rows", "lex_tiles"}
OP_NEO = 0x4e454f0b


def need(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).digest()


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def frame(op, data, tag, seed=0):
    return struct.pack("<8s4I32s2I", b"HOLO140", 1, op, 0, len(data), tag, seed, 0) + data


def program(domain, stage, layout=0, lex=100, head=200, abi=11, model=GGUF):
    need(len(domain) == 32 and len(model) == 64, "binding length")
    def payload(generation):
        return struct.pack("<5I32s", abi, generation, layout, lex, head, domain)
    return frame(OP_NEO, payload(stage), bytes.fromhex(model)), digest(payload(0))


def pipeline(*parts):
    p = bytearray(struct.pack("<I", len(parts)))
    for op, body in parts:
        p.extend(struct.pack("<2I", op, len(body)) + body + bytes(-len(body) % 4))
    return frame(18, p, digest(p), 7)


def fixture(data):
    # Stable, reusable .holo test vectors in NEO's existing deployment.
    # These contain descriptors and public test inputs only.
    folder = Path("bin/neo11-fixtures")
    need(not folder.is_symlink(), "unexpected fixture link")
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / (digest(data).hex() + ".holo")
    need(not target.is_symlink(), "unexpected packet link")
    if not target.exists():
        with target.open("xb") as f:
            f.write(data)
    need(target.read_bytes() == data, "fixture mismatch")
    return str(target)


def probe(v10, kernel, packet, request=b""):
    qdir = v10["QDIR"]
    command = [str(v10["QEMU"]), "-L", str(qdir), "-machine", "pc,accel=tcg",
               "-m", "128M", "-smp", "1", "-no-user-config", "-nodefaults",
               "-display", "none", "-nic", "none", "-monitor", "none",
               "-serial", "stdio", "-no-reboot",
               "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04",
               "-kernel", kernel, "-initrd", fixture(packet)]
    env = dict(os.environ, LD_LIBRARY_PATH=str(qdir.absolute()))
    if not request:
        return subprocess.run(command, env=env, input=b"", stdout=subprocess.PIPE, timeout=20)
    # The BIOS and UART initialization can discard bytes sent before READY.
    with v10["process"](command, env=env) as p:
        start = v10["read"](p, 33)
        need(start == b"R" + bytes.fromhex(GGUF), "not ready")
        result, _ = p.communicate(request, timeout=20)
        return subprocess.CompletedProcess(command, p.returncode, start + result)


def decoded(p):
    need(p.returncode == 1, f"AGS exit {p.returncode}: {p.stdout[:100]!r}")
    return [json.loads(item) for item in re.findall(
        rb"(?:QEMU|STAGE)_JSON_BEGIN\n(.*?)\n(?:QEMU|STAGE)_JSON_END", p.stdout, re.S)]


def frontier(v10, paths):
    one = struct.pack("<5I", 1, 1, 0x7fffffff, 0xffffffff, 0x7fffffff)
    two = struct.pack("<4I", 1, 0, 0xfffffffe, 0x1ffff)
    stock = pipeline((1, one), (2, two))
    legacy = probe(v10, paths["full"], stock)
    current = probe(v10, paths["both"], stock)
    a, b = decoded(legacy), decoded(current)
    need(a == b and legacy.stdout == current.stdout and len(a) == 3, "AGS pipeline drift")
    need(a[0]["h5_tests"] == a[0]["h6_tests"] == 1 and
         a[0]["h5_errs"] == a[0]["h6_errs"] == 0 and
         a[1]["and49_tests"] == 1 and a[1]["and49_errs"] == 0 and
         a[2]["stage_opcodes"] == [1, 2] and a[2]["stages_restored"] == 2 and
         all(r["tape_restored_exact"] for r in a), "legacy return")
    # The same material can be a new leaf or an explicit replacement.
    example = probe(v10, paths["example"], pipeline((401, b"\x07\x04\x09"), (1, b"\x07\x06")))
    added, replaced, bus = decoded(example)
    need(added == {"opcode": 401, "value": 20} and replaced == {"opcode": 1, "value": 13}
         and bus["stages_restored"] == 2 and bus["tape_restored_exact"], "extension failed")
    bad = bytearray(stock)
    struct.pack_into("<I", bad, 64 + 4 + 8 + len(one) + 4, 0xffffffff)
    rejected = []
    for name, image, packet in [
        ("removed_late", "example", stock),
        ("missing_late", "both", pipeline((1, one), (401, b""))),
        ("nested", "both", pipeline((18, b""))),
        ("length", "both", bytes(bad)),
        ("empty", "both", pipeline()),
        ("too_many", "both", pipeline(*([(1, one)] * 17))),
        ("trailing", "both", stock+b"x")]:
        refused = probe(v10, paths[image], packet)
        need(refused.returncode == 3 and refused.stdout ==
             b'QEMU_JSON_BEGIN\n{"error":"route_refused"}\nQEMU_JSON_END\n', name)
        rejected.append(name)
    return dict(equal_transcript=digest(legacy.stdout).hex(), legacy_chain=a[2]["in_guest_chain_sha256"],
                add=added, replace=replaced, rejected=rejected)


def admission(v10, paths):
    rejected = {}
    ready = b"R" + bytes.fromhex(GGUF)
    empty = bytes(32)
    for name, image, params, code, request in [
        ("absent_lexer", "rows_tiles", {}, 54, b""),
        ("absent_head", "lex", {}, 54, b""),
        ("unlinked_tiles", "lex_rows", dict(head=201), 54, b""),
        ("unlinked_rows", "lex_tiles", {}, 54, b""),
        ("unknown_lexer", "both", dict(lex=7), 54, b""),
        ("abi", "both", dict(abi=10), 50, b""),
        ("roles", "both", dict(lex=200, head=100), 53, b""),
        ("duplicate", "both", dict(head=100), 50, b""),
        ("model", "both", dict(model=empty.hex()), 55, b""),
        ("late_generation", "both", {}, 56, bytes([2, 0, 0, 8])),
        ("wrong_panel", "both", {}, 57, bytes([1, 0, 0, 8])+empty)]:
        data, _ = program(empty, 1, **params)
        p = probe(v10, paths[image], data, request)
        need(p.returncode == 2*code+1 and p.stdout == (ready if request else b"")+bytes([33, code]),
             f"{name}: {p.returncode} {p.stdout[:80]!r}")
        rejected[name] = code
    return rejected

def exercise(v, paths, live):
    study = {"arms": {}, "controls": []}
    command = [paths["worker"], str(v["MODEL"]), "live" if live else "lex"]
    with v["process"](command) as w:
        info = struct.unpack("<II", v["read"](w, 8))
        need(info == (247587, 132), "vocabulary changed")
        rules = v["read"](w, 4608)
        chars = v["read"](w, 512)
        banks = [v["read"](w, 8192) if live else v["toy_weights"]() for _ in range(2)]
        text = [v["table"](b"EFGH", b"LMKJ" if live else b"JKLM"),
                v["table"](b"JKLM", b"BCDA" if live else b"ABCD")]
        # The same logical fixture, layout and kernel must serve both live arms.
        layout = 0 if live else 1
        domain = digest(ID.encode() + b"".join(text) + rules + chars + b"".join(banks))
        study.update(domain=domain.hex(), rules_sha=digest(rules).hex(),
                     bank_sha=[digest(b).hex() for b in banks])
        def boot(image, head, stage, parent=b"", **kw):
            image_plan, panel = program(domain, stage, layout, head=head)
            targets = {"guest": paths[image], "packet": fixture(image_plan)}
            return v["boot"](targets, w, not live, (rules, chars, banks[stage-1]),
                             stage, layout, text[stage-1], panel, parent, **kw)

        for head in (200, 201):
            print("live" if live else "preflight", head, "first guest", file=sys.stderr, flush=True)
            first = boot("both", head, 1)
            parent = bytes.fromhex(first["capsule"])
            print(head, "continuation", file=sys.stderr, flush=True)
            second = boot("both", head, 2, parent)
            study["arms"][str(head)] = [first, second]
            if not live:
                reduced = "lex_rows" if head == 200 else "lex_tiles"
                need(boot(reduced, head, 1) == first, "standalone module pair differs")
                study["controls"].append(reduced)
                need(boot("both", head, 1, fault=2, reject=20) is None, "head undo")
                study["controls"].append(f"undo_{head}")
        if not live:
            need(boot("both", 200, 1, fault=1, reject=20) is None, "lex undo")
            study["controls"].append("undo_lex")
            original = bytes.fromhex(study["arms"]["200"][0]["capsule"])
            for kind in ("flip", "alternate", "stale"):
                need(boot("both", 200, 2, original, mutation=kind, reject=7) is None, kind)
                study["controls"].append(kind)
            # A valid, externally pinned parent from the other implementation.
            data, panel = program(domain, 2, layout, head=201)
            tape = v["memory"](rules, banks[1], chars, layout)
            request = bytes([2, layout, 0, len(text[1])]) + panel + original[192:] + digest(tape)
            reply = probe(v, paths["both"], data, request + text[1] + tape + original)
            need(reply.returncode == 15 and reply.stdout == b"R"+bytes.fromhex(GGUF)+b"!\x07",
                 "cross-plan parent")
            study["controls"].append("cross_plan")
        v["send"](w, bytes(12))
        need(w.wait(timeout=15) == 0, "worker exit")
    return study


def validated(manifest):
    need(set(manifest) == {"commit", "files"} and
         re.fullmatch(r"[0-9a-f]{40}", manifest["commit"]), "commit binding")
    files = manifest["files"]
    need(set(files) == IMAGES | {"transport", "service", "worker", "runner"}, "inventory")
    paths = {}
    for key, (filename, h) in files.items():
        file = Path(filename)
        need(file.parent == Path("bin") and not file.is_symlink() and file.is_file()
             and sha(file) == h, "changed " + key)
        paths[key] = str(file)
    need(files["service"][1] == SERVICE and files["transport"][1] == TRANSPORT and
         files["worker"][1] == WORKER and Path(paths["runner"]).samefile(__file__), "host pin")
    v = runpy.run_path(paths["transport"])
    svc = runpy.run_path(paths["service"])
    cg, limits = svc["service"]()
    need(os.getpriority(os.PRIO_PROCESS, 0) >= 10 and svc["headroom"]() > 6 << 30,
         "priority or memory")
    for f, h in v["BIND"].items():
        need(not f.is_symlink() and sha(f) == h, str(f))
    return v, paths, svc, cg, limits


def controller(mode, arg):
    manifest = json.loads(arg)
    v, paths, svc, cg, limits = validated(manifest)
    claim = (ID + " " + sha(paths["runner"]) + " " + manifest["commit"] + "\n").encode()
    result = Path("runs", ID + ".json")
    if mode in ("child-lex", "child-live"):
        if mode == "child-live":
            need(result.read_bytes() == claim, "unexpected claim")
        print(json.dumps(exercise(v, paths, mode == "child-live"), allow_nan=False))
        return
    tests = {"frontier": frontier(v, paths), "admission": admission(v, paths)}
    print("Lab adapter and admission passed", flush=True)
    model = v["MODEL"]
    need(not model.is_symlink() and model.stat().st_size == 1516744736 and sha(model) == GGUF,
         "GGUF mismatch")
    def observe(kind):
        return svc["observe"]([sys.executable, "-IB", paths["runner"], kind, arg], cg, limits)
    pre = observe("child-lex")
    need(pre["returncode"] == 0, "conformance failed")
    tests["controls"] = pre["result"]["controls"]
    tests["rules_sha"] = pre["result"]["rules_sha"]
    print(json.dumps(tests), flush=True)
    if mode == "preflight":
        return
    need(mode == "live", "mode")
    svc["durable_write"](result, claim)
    record = dict(id=ID, manifest=manifest, preflight=tests, model=GGUF, qemu=v["BIND"][v["QEMU"]])
    try:
        record.update(observe("child-live"))
    except Exception:
        record.update(returncode=-1, failure=traceback.format_exc())
    data = (json.dumps(record, indent=2, allow_nan=False)+"\n").encode()
    print("sealed", svc["publish"](result, data, claim), flush=True)
    need(record["returncode"] == 0, "live worker failed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    pkt = sub.add_parser("packet", help="select a trusted pair without relinking the image")
    pkt.add_argument("file", type=Path)
    pkt.add_argument("--domain", required=True, help="SHA-256 of the public application context")
    pkt.add_argument("--stage", type=int, choices=(1, 2), required=True)
    pkt.add_argument("--layout", type=int, choices=(0, 1), default=0)
    pkt.add_argument("--lex", type=int, default=100)
    pkt.add_argument("--head", type=int, default=200)
    for name in ("preflight", "live", "child-lex", "child-live"):
        sub.add_parser(name).add_argument("manifest")
    a = ap.parse_args()
    if a.mode == "packet":
        data, tag = program(bytes.fromhex(a.domain), a.stage, a.layout, a.lex, a.head)
        with a.file.open("xb") as out:
            out.write(data)
        print("panel", tag.hex())
    else:
        controller(a.mode, a.manifest)
