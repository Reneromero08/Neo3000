"""Audit the two V11 head selections offline. No model, emulator, SSH or rebuild required."""
import argparse
import json
import math
from pathlib import Path
import runpy
import struct

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[3] / "lab"
V10 = runpy.run_path(str(HERE.parents[3] / "scripts/check_qtape.py"))
V11 = runpy.run_path(str(HERE / "lab.py"))
digest, decision, need = V10["digest"], V10["decision"], V10["need"]
word, zero, host = V10["word"], V10["ZERO"], V10["CHECK"]
COMMIT = "8e67d206d82262bf0cb1a379d74f675c727cf613"
BOTH = "031efbf6ee601b499aa0dab7ec86ed05dd1e2494aab86a8147405ec612bef923"
RECORD = LAB / "qwen35-08b-v11-modules.json"
PIN = "5082e1054db2ed554dd2676382685404c742de7255b02e3cfad2f2ce734a299a"


def deployment(packet, matrix=None):
    manifest = packet["manifest"]
    need(packet["id"] == V11["ID"] and manifest["commit"] == COMMIT and
         packet["model"] == host["GGUF"] and packet["qemu"] == host["BIND"][host["QEMU"]]
         and packet["returncode"] == 0, "identity or failed contact")
    files = manifest["files"]
    need(set(files) == V11["IMAGES"] | {"transport", "service", "worker", "runner"}, "inventory")
    for key, (name, sha) in files.items():
        word(sha)
        base = {"transport": "neo10-runner", "service": "neo10-service",
                "worker": "neo10-worker"}.get(key, "neo11-" + key)
        need(name == f"bin/{base}-{sha[:14]}", "content address")
        if matrix and key in V11["IMAGES"]:
            need(V11["sha"](matrix/key/"kernel.elf") == sha, "rebuilt image " + key)
    need(files["both"][1] == BOTH and files["runner"][1] == V11["sha"](HERE/"lab.py")
         and all(files[k][1] == V11[k.upper()] for k in ("transport", "worker", "service")),
         "component hashes")
    gate = packet["guard"]
    need(gate["initial_available_bytes"] > 6 << 30 and gate["min_available_bytes"] > 2 << 30
         and gate["swap_peak_bytes"] == 0 and gate["events"]["oom"] == gate["events"]["oom_kill"] == 0,
         "memory guard")
    pre = packet["preflight"]
    need(pre["frontier"] == dict(
        equal_transcript="8506afa765b20d3a6e926ed11809a2fbe004ceac17868be720499710a5712979",
        legacy_chain="782eae70117a3a075c64a0a4ac8347e4afd91b63404fd5144ff8f6a35adaed8f",
        add=dict(opcode=401, value=20), replace=dict(opcode=1, value=13),
        rejected=["removed_late", "missing_late", "nested", "length", "empty", "too_many", "trailing"]),
        "frontier adapter")
    need(pre["admission"] == dict(absent_lexer=54, absent_head=54, unlinked_tiles=54,
         unlinked_rows=54, unknown_lexer=54, abi=50, roles=53, duplicate=50, model=55,
         late_generation=56, wrong_panel=57), "admission checks")
    need(pre["controls"] == ["lex_rows", "undo_200", "lex_tiles", "undo_201", "undo_lex",
                             "flip", "alternate", "stale", "cross_plan"], "integrity controls")


def grade(packet, matrix=None):
    deployment(packet, matrix)
    run = packet["result"]
    base = V10["load"]()["result"]
    need(run["rules_sha"] == packet["preflight"]["rules_sha"] == base["rules_sha"] and
         run["bank_sha"] == base["banks"] and set(run["arms"]) == {"200", "201"}, "model or arm")
    domain = word(run["domain"])
    correct = composed = direct = top = merges = 0
    identical = changed = 0
    delta, margin = 0., math.inf
    compare = ("key", "tokens", "merges", "ids", "hidden", "exact", "vote", "bpe_mid", "scores")
    for head in (200, 201):
        boots = run["arms"][str(head)]
        need(len(boots) == 2, "two stages per selection")
        parent = None
        for i, stage in enumerate(boots):
            cap = bytes.fromhex(stage["capsule"])
            panel = V11["program"](domain, i+1, head=head)[1]
            prior = zero if parent is None else parent[192:]
            # Both arms must actually start from V10 layout zero, including the bus.
            original = base["stages"][i]
            tape = bytes.fromhex(original["capsule"])[48:80]
            header = b"NEO10BPE" + struct.pack("<II", i+1, 0) + prior + tape + word(host["GGUF"]) + panel
            need(len(cap) == 224 and cap[:144] == header and cap[180:192] == bytes(12)
                 and cap[192:] == digest(cap[:192]), "continuation or plan binding")
            need(len(stage["rows"]) == 4 and stage["returned_bytes"] == 16384
                 and stage["work_sha"] == original["work_sha"], "tape return")
            keys, values = (b"JKLM", b"BCDA") if i else (b"EFGH", b"LMKJ")
            text = host["table"](keys, values)
            trace = digest(zero + digest(text))
            for j, row in enumerate(stage["rows"]):
                q = parent[176+j] if i else j
                need(row["key"] == chr(keys[q]) and 0 < row["tokens"] < len(text)+4 and
                     row["tokens"] + row["merges"] == len(text)+4, "wrong key or BPE")
                merges += row["merges"]
                for name in ("bpe_mid", "head_mid"):
                    need(word(row[name]) != word(stage["work_sha"]), "no loan write")
                for name in ("ids", "hidden", "exact"):
                    trace = digest(trace + word(row[name]))
                exact, native, vote = row["scores"], row["native"], row["vote"]
                need(len(exact) == len(native) == 4 and all(map(math.isfinite, exact + native))
                     and cap[176+j] == vote == decision(exact), "nonfinite or wrong vote")
                delta = max(delta, max(abs(a-b) for a, b in zip(native, exact, strict=True)))
                margin = min(margin, sorted(native)[-1] - sorted(native)[-2])
                direct += vote == decision(native)
                top += row["top"] == host["LABELS"][i][vote]
                answer = "ABCD"[vote] if i else "JKLM"[vote]
                correct += answer == chr(values[q])
                if i:
                    composed += answer == "DACB"[j]
                if head == 201:
                    peer = run["arms"]["200"][i]["rows"][j]
                    identical += all(row[k] == peer[k] for k in compare)
                    changed += row["head_mid"] != peer["head_mid"]
            need(cap[144:176] == trace, "broken transcript")
            parent = cap
    return dict(boots=4, returned_bytes=65536, bpe_merges=merges,
                exact_dots_checked_live=64, native_votes=direct, matching_top_tokens=top,
                correct=correct, composed=composed, logical_pairs=identical,
                distinct_head_writes=changed, max_abs_logit_delta=delta, min_native_margin=margin,
                passed=direct == correct == 16 and identical == changed == composed == 8)


def load():
    raw = RECORD.read_bytes()
    need(digest(raw).hex() == PIN, "record changed")
    return json.loads(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, help="also compare all eight rebuilt ELF files")
    stats = grade(load(), parser.parse_args().matrix)
    print(json.dumps(stats, indent=2, allow_nan=False))
    if not stats["passed"]:
        raise SystemExit(1)
