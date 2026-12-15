"""Verify the archived V10 memory-loan record without weights, SSH or QEMU."""
from pathlib import Path
import hashlib
import json
import math
import runpy
import struct

ROOT = Path(__file__).resolve().parents[1]
GUEST = ROOT / "tools/qwen35-small-probe/qtape"
CHECK = runpy.run_path(str(GUEST / "run.py"))
REPORT = ROOT / "lab/qwen35-08b-v10-loan.json"
PIN = "99a788d1fb6ac2c45090d85c34de9df8ba1380f2af26e7d9d6eb5bc128556952"
COMMIT = "90d149d8eb1cfac5c5cc5d16ed9228bd13e2c0ad"
ZERO = bytes(32)
digest, decision = CHECK["digest"], CHECK["decision"]
need = CHECK["need"]


def word(s):
    b = bytes.fromhex(s)
    need(len(b) == 32 and b != ZERO, "invalid digest")
    return b


def grade(packet):
    manifest = packet["manifest"]
    need(packet["id"] == CHECK["ID"] and manifest["commit"] == COMMIT and
         packet["model"] == CHECK["GGUF"] and packet["qemu"] == CHECK["BIND"][CHECK["QEMU"]]
         and packet["returncode"] == 0, "identity")
    need(set(manifest["files"]) == {"worker", "runner", "packet", "guest", "service"},
         "component inventory")
    for key, (f, hexdigest) in manifest["files"].items():
        need(f == f"bin/neo10-{key}-{hexdigest[:14]}", "component path")
        word(hexdigest)
    need(manifest["files"]["runner"][1] == CHECK["sha"](GUEST / "run.py") and
         manifest["files"]["service"][1] == CHECK["sha"](ROOT / "scripts/catcas_job.py") and
         manifest["files"]["packet"][1] == digest(CHECK["packet"]()).hex(), "deployment")
    need(packet["preflight"] == ["flip", "alternate", "stale", "omit_bpe_inverse",
                                "omit_head_inverse"] and packet["parent_mutation_changed_queries"] == [0],
         "fault controls")
    g = packet["guard"]
    need(g["initial_available_bytes"] > 6 << 30 and g["min_available_bytes"] > 2 << 30
         and g["swap_peak_bytes"] == 0 and g["events"]["oom"] == g["events"]["oom_kill"] == 0,
         "resource gate")
    run = packet["result"]
    need((run["merge_count"], run["grammar_rules"]) == (247587, 132)
         and run["rules_sha"] == packet["rules_sha"] and len(set(run["banks"])) == 2,
         "model roots")
    word(run["rules_sha"])
    for sha in run["banks"]:
        word(sha)
    stages = run["stages"]
    need(len(stages) == 4, "four boots")
    physical, logical, panels = set(), [], set()
    direct_wins = correct = composed = top = merges = 0
    max_error, margin = 0.0, math.inf
    for index, stage in enumerate(stages):
        layout, which = divmod(index, 2)
        cap = bytes.fromhex(stage["capsule"])
        need(len(cap) == 224 and cap[:8] == b"NEO10BPE"
             and struct.unpack("<II", cap[8:16]) == (which+1, layout)
             and cap[80:112].hex() == CHECK["GGUF"] and cap[180:192] == bytes(12)
             and cap[192:] == digest(cap[:192]), "capsule")
        if which == 0:
            need(cap[16:48] == ZERO, "root parent")
            parent = cap
            panels.add(parent[112:144])
        else:
            need(cap[16:48] == parent[192:] and cap[112:144] == parent[112:144], "parent link")
        physical.add(cap[48:80])
        initial = word(stage["work_sha"])
        need(len(stage["rows"]) == 4 and stage["returned_bytes"] == 16384, "tape return")
        keys, values = (b"JKLM", b"BDAC") if which else (b"EFGH", b"KLJM")
        source = CHECK["table"](keys, values)
        trace = digest(ZERO + digest(source))
        for j, row in enumerate(stage["rows"]):
            q = parent[176+j] if which else j
            need(row["key"] == chr(keys[q]) and row["merges"] > 0 and
                 row["tokens"] + row["merges"] == len(source)+4, "BPE or binding")
            merges += row["merges"]
            need(word(row["bpe_mid"]) != initial and word(row["head_mid"]) != initial,
                 "write controls")
            for key in ("ids", "hidden", "exact"):
                trace = digest(trace + word(row[key]))
            vote = row["vote"]
            native, exact = row["native"], row["scores"]
            need(len(native) == len(exact) == 4 and all(map(math.isfinite, native + exact))
                 and vote == cap[176+j] == decision(exact), "scores")
            max_error = max(max_error, max(abs(a-b) for a, b in zip(native, exact, strict=True)))
            margin = min(margin, sorted(native)[-1] - sorted(native)[-2])
            direct_wins += vote == decision(native)
            top += row["top"] == CHECK["LABELS"][which][vote]
            correct += "ABCDJKLM"[(0 if which else 4)+vote] == chr(values[q])
            if which:
                composed += "ABCD"[vote] == "BDAC"["JKLM".index("KLJM"[j])]
            logical.append(tuple(row[k] for k in ("key", "ids", "hidden", "exact", "vote")))
        need(trace == cap[144:176], "transcript")
    need(len(physical) == 4 and len(panels) == 2, "different physical inputs")
    repeat = sum(x == y for x, y in zip(logical[:8], logical[8:], strict=True))
    return dict(boots=4, bytes_checked=65536, bpe_merges=merges, exact_dots=64,
                native_votes=direct_wins, matching_top_tokens=top, correct=correct,
                composed=composed, layout_pairs=repeat, max_abs_logit_delta=max_error,
                min_native_margin=margin,
                passed=direct_wins == correct == 16 and composed == repeat == 8)


def load():
    raw = REPORT.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == PIN, "record changed")
    return json.loads(raw)


if __name__ == "__main__":
    result = grade(load())
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result["passed"]:
        raise SystemExit(1)
