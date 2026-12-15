"""Offline verification for two separate Neo CPU processes. No model access."""

from collections import defaultdict
import hashlib
from itertools import combinations, permutations, product
import json
from pathlib import Path
import random
import resource
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_catalytic_bridge import LAB, PANEL, PANEL_SHA, compile_source, query_index, verified_json
from qwen35_small import RESERVE, host_check, require


ENGINE = LAB.parent / "build/qwen35-small-cpu/neo-adaptive"
LIMIT = 192 << 20
PERMS = tuple(permutations(range(4)))
EDITS = tuple(combinations(range(4), 2))
FIXED_SIX = ((0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (2, 0))
WALK = (2, 1, 0, 2, 0, 1, 2, 0) * 3


def invoke(mode, records):
    """Pass only the selected wire representation. One bounded process per stage."""
    require(mode in ("capture", "project") and 1 <= len(records) <= 576, "invalid batch")
    width = 8 if mode == "capture" else 5
    require(all(len(row) == width and set(row) <= set("0123") for row in records), "bad wire")
    host_check(RESERVE + LIMIT)
    proc = subprocess.run([ENGINE, mode], text=True, input="\n".join(records) + "\n",
                          capture_output=True, timeout=30, env={"LC_ALL": "C", "OMP_NUM_THREADS": "1"})
    require(proc.returncode == 0, f"{mode} failed: {proc.stderr[:200]}")
    report = json.loads(proc.stdout)
    require(report["mode"] == mode and report["closed"] is True and report["fault_restored"] is True
            and report["walk_rolled_back"] is True
            and 0 < report["buffer_bytes"] < LIMIT and len(report["rows"]) == len(records),
            "incomplete native run")
    # Four base reads, six independent edits with inverse, then 24 chained edits.
    expected = len(records) * (256 * 5 if mode == "capture" else 4 + 6 * 14 + len(WALK) * 9)
    require(report["probes"] == expected and 0 < report["nonzero_toggles"] <= expected,
            "wrong native work")
    return report


def digits(values):
    return "".join(map(str, values))


def swap(g, edit):
    i, j = edit
    changed = list(g)
    changed[i], changed[j] = changed[j], changed[i]
    return tuple(changed)


def direct(f, g):
    return digits(g[i] for i in f)


def transcript(columns):
    """Independent table oracle. Column order is JK, JL, JM, KL, KM, LM."""
    a, b, c = (columns[i][i] for i in range(3))
    tails = {(True, False, False): (2, 4), (False, True, False): (1, 3),
             (False, False, True): (0, 3)}
    left, right = tails.get((a == b, a == c, b == c), (0, 1))
    return a + b + c + columns[left][3] + columns[right][3]


def fixed_comparison(views):
    """All distinct five-question sets. Repetition or reordering cannot add information."""
    columns = {(i, x): tuple(row[i][x] for row in views) for i in range(6) for x in range(4)}

    def separates(schedule):
        seen = set()
        for outcome in zip(*(columns[q] for q in schedule)):
            if outcome in seen:
                return False
            seen.add(outcome)
        return True

    count = 0
    for schedule in combinations(columns, 5):
        require(not separates(schedule), "found a fixed five-probe solution")
        count += 1
    require(count == 42504 and separates(FIXED_SIX), "invalid fixed comparison")
    return {"five_tested": count, "five_solved": 0, "six_solved": True}


def order_comparison(views):
    """Exact four-phase version of Eigen Buddy's circular order for the first three reads.

    Give each order bucket the best possible pair of Z questions in hindsight.
    The upper bound distinguishes transcripts even if their first three digits
    have equal order. This tests the routing statistic, not a learned network.
    """
    buckets = defaultdict(list)
    for row in views:
        first = row[0][0] + row[1][1] + row[2][2]
        # Nine times the squared circular order of 1, i, -1, -i.
        key = (first.count("0") - first.count("2")) ** 2 + (first.count("1") - first.count("3")) ** 2
        buckets[key].append((first, tuple(col[3] for col in row)))
    return sum(max(len({(first, z[i], z[j]) for first, z in group})
                   for i, j in combinations(range(6), 2)) for group in buckets.values())


def panel_check():
    """Only the two indexed sections enter capture. Grade after projection exits."""
    tasks = verified_json(LAB / f"{PANEL}.json", PANEL_SHA)["tasks"]
    pairs = [compile_source(t["source"]["module_f"], t["source"]["module_g"]) for t in tasks]
    captured = invoke("capture", [digits(s.f + s.g) for _, s in pairs])
    result = invoke("project", [row["code"] for row in captured["rows"]])
    total = 0
    for task, (names, _), row in zip(tasks, pairs, result["rows"]):
        for question in task["queries"]:
            item = query_index(names, question)
            require("ABCD"[int(row["base"][item])] == question["expected"], "panel mismatch")
            total += 1
    require(total == 16, "panel coverage")
    return total


def check_walk(f, g, trace, codes):
    """A compact classical control ranks the two permutations in ten bits."""
    initial = PERMS.index(f) * 24 + PERMS.index(g)
    rank = initial
    visited = set()
    require(len(trace) == 9 * len(WALK), "incomplete walk")
    for step, left in enumerate(WALK):
        a, b = divmod(rank, 24)
        updated = swap(PERMS[b], (left, left + 1))
        rank = a * 24 + PERMS.index(updated)
        visited.add(rank)
        observed = trace[9 * step:9 * step + 9]
        require(observed == codes[PERMS[a], updated] + direct(PERMS[a], updated),
                "walk disagrees with compact control")
    require(len(visited) == 24 and rank == initial, "walk coverage or closure")


def verify():
    worlds = list(product(PERMS, repeat=2))
    random.Random(418).shuffle(worlds)
    raw = invoke("capture", [digits(f + g) for f, g in worlds])
    records = raw.pop("rows")
    codes = {w: row["code"] for w, row in zip(worlds, records)}
    require(len(set(codes.values())) == 576, "indistinguishable histories")
    # Break all ordering links between inputs and outputs. No source, ordinal,
    # expected response or edit label passes to the second executable.
    shuffled = list(codes.values())
    random.Random(892).shuffle(shuffled)
    replay = invoke("project", shuffled)
    projected = dict(zip(shuffled, replay.pop("rows")))
    require(raw["buffer_bytes"] == replay["buffer_bytes"], "different geometry")

    views = []
    for (f, g), record in zip(worlds, records):
        row = projected[codes[f, g]]
        columns = [direct(f, swap(g, edit)) for edit in EDITS]
        views.append(columns)
        require(record["code"] == transcript(columns) and record["disabled"] == str(g[0]) * 5,
                "incorrect intervention")
        require(row["base"] == direct(f, g) and len(row["edits"]) == 6, "base projection")
        for edit, answer, change in zip(EDITS, columns, row["edits"]):
            # Two independent checks: exact output and agreement with a fresh
            # acquisition of the edited source. A correct answer alone is insufficient.
            require(change == {"code": codes[f, swap(g, edit)], "answers": answer}, "wrong advance")
        check_walk(f, g, row["orbit"], codes)

    classes = len({direct(f, g) for f, g in worlds})
    disabled = len({row["disabled"] for row in records})
    require(classes == 24 and disabled == 4, "weak control changed")
    with ENGINE.open("rb") as stream:
        binary_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "scope": "synthetic_cpu_hybrid_cache", "model_calls": 0,
        "histories": len(worlds), "code_bits": 10, "current_only_classes": classes,
        "disabled_classes": disabled, "seeds": 256, "capture": raw, "projection": replay,
        "edit_returns": len(worlds) * 6, "late_answers": len(worlds) * 28,
        "walks": len(worlds), "steps_per_walk": len(WALK),
        "walk_answers": len(worlds) * len(WALK) * 4, "classical_rank_bits": 10,
        "panel_answers": panel_check(), "fixed": fixed_comparison(views),
        "circular_order_best_classes": order_comparison(views),
        "engine_sha256": binary_sha256,
    }


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("usage: python3 -IB scripts/check_adaptive_inference.py")
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(x for x in (LIMIT, soft, hard) if x != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    report = verify()
    report["max_rss_kib"] = {"checker": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                             "largest_child": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
    print(json.dumps(report, indent=2, sort_keys=True))
