"""Compare frozen full-history observations after the answer-free job exits."""

from collections import Counter
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qwen35_small import BASELINE, BASELINE_SHA256, PILOT, ROOT, require


REPORT = ROOT / "lab/qwen35-08b-state-fidelity.json"
VISIBILITY = ROOT / "lab/qwen35-08b-reversible-visibility.json"
ORDER = ("joint", "changed_f", "changed_g", "reordered", "missing_f", "missing_g")
ARMS = ("own", "donor", "restored", "recurrent_only")
EMPTY = hashlib.sha256(b"").hexdigest()


def baseline():
    data = BASELINE.read_bytes()
    require(hashlib.sha256(data).hexdigest() == BASELINE_SHA256, "full-history evidence changed")
    return json.loads(data)["result"]


def scores(row, *, historical=False):
    fields = {"full_sha256", "candidate_logits"}
    require(set(row) == (fields | {"label"} if historical else fields), "unexpected readout fields")
    require(re.fullmatch("[0-9a-f]{64}", row["full_sha256"]), "invalid logit fingerprint")
    values = row["candidate_logits"]
    require(len(values) == 4 and all(type(x) in (int, float) and math.isfinite(x) for x in values),
            "invalid four-way scores")
    return values


def choice(values):
    best = max(values)
    return values.index(best) if values.count(best) == 1 else None


def probabilities(values):
    offset = max(values)
    weights = [math.exp(v - offset) for v in values]
    total = sum(weights)
    return [v / total for v in weights]


def tv(x, y):
    return sum(abs(a - b) for a, b in zip(probabilities(x), probabilities(y))) / 2


def compare(xs, ys, count=24):
    require(len(xs) == len(ys) == count, "incomplete comparison")
    distances = []
    exact = same = ties = 0
    for (left, lh), (right, rh) in zip(xs, ys):
        require(lh != rh or left == right, "equal hashes with conflicting scores")
        exact += lh == rh
        a, b = choice(left), choice(right)
        ties += a is None or b is None
        same += a is not None and a == b
        distances.append(tv(left, right))
    return {"full_hash_matches": exact, "choice_matches": same, "tied_pairs": ties,
            "mean_four_way_tv": mean(distances), "max_four_way_tv": max(distances)}


def evaluate_visibility(trial, full):
    for key, expected in {"source_prefills": 6, "source_tokens": 534, "query_count": 30,
                          "query_tokens": 900, "copies": 36, "kv_only_copies": 12, "closes": 48,
                          "anchor_index": 0}.items():
        require(trial[key] == expected, f"incorrect {key}")
    references, restricted, anchors = [], [], []
    for name in ORDER:
        case, base = trial["cases"][name], full["full"][name]
        original, reduced = case["original"], case["restricted"]
        require(original == case["restored"] == base["retained"] == base["original"] and
                trial["source_length"] == base["source_tokens"] and trial["last_token"] == base["last_token"],
                "original or returned state mismatch")
        require(re.fullmatch("[0-9a-f]{64}", case["physical_slots_sha256"]) and
                re.fullmatch("[0-9a-f]{64}", reduced["kv_sha256"]) and
                reduced == dict(original, kv_rows=1, kv_bytes=12288, kv_sha256=reduced["kv_sha256"]),
                "invalid visibility intervention")
        require(len(case["records"]) == len(base["records"]) == 4, "query count mismatch")
        for old, new in zip(base["records"], case["records"]):
            references.append((scores(old, historical=True), old["full_sha256"]))
            restricted.append((scores(new), new["full_sha256"]))
        anchor = case["anchor"]
        anchors.append((scores(anchor), anchor["full_sha256"]))
    masked = compare(references, restricted)
    control = compare(references[::4], anchors, 6)
    matched = control["full_hash_matches"] == 6
    def counts(rows):
        labels = [choice(x) for x, _ in rows]
        return {letter: labels.count(i) for i, letter in enumerate("ABCD")}

    original_counts = counts(references)
    return {"restricted": masked, "restored": control, "anchors_valid": matched,
            "exact_visible_row_fidelity": matched and masked["full_hash_matches"] == 24,
            "full_choices": original_counts, "restricted_choices": counts(restricted),
            "best_constant_matches": max(original_counts.values())}


def evaluate(packet):
    full = baseline()
    trial, guard = packet["result"], packet["guard"]
    schema = {"--fidelity": "neo.qwen35.fidelity.v1", "--visibility": "neo.qwen35.visibility.v1"}
    require(packet["reference_sha256"] == BASELINE_SHA256 and packet["mode"] in schema and
            trial["schema"] == schema[packet["mode"]] and trial["status"] == "observations_complete",
            "incorrect experiment")
    require(guard["limits"] == PILOT.limits and 0 < guard["peak_bytes"] < PILOT.stop and
            all(guard["events"][event] == 0 for event in ("max", "oom", "oom_kill")),
            "unsafe or unverified job")
    for key in ("variant", "model_sha256", "model_bytes", "backend", "threads", "label_ids"):
        require(trial[key] == full[key], f"unmatched {key}")
    require(trial["all_sequences_closed"] is True and trial["vocab_size"] == 248320 and
            set(trial["cases"]) == set(ORDER), "incomplete contact")
    if packet["mode"] == "--visibility":
        return evaluate_visibility(trial, full)
    for key, expected in {"source_prefills": 7, "source_tokens": 623, "query_count": 96,
                          "query_tokens": 2880, "copies": 103, "closes": 110, "loan_bytes": 12288}.items():
        require(trial[key] == expected, f"incorrect {key}")

    views = {key: [] for key in ("full", *ARMS)}
    for index, name in enumerate(ORDER):
        history = full["full"][name]
        case = trial["cases"][name]
        states = case["states"]
        require(trial["source_length"] == history["source_tokens"] and
                trial["last_token"] == history["last_token"] and
                case["original"] == history["retained"] == history["original"],
                "source memory differs from frozen full history")
        require(set(case["records"]) == set(states) == set(ARMS), "unexpected arms")
        other = ORDER[index - 1]
        donor_hash = trial["cases"][other]["states"]["own"]["kv_sha256"]
        own = states["own"]
        require(own["kv_rows"] == 1 and own["kv_bytes"] == trial["loan_bytes"] and
                own["kv_sha256"] != donor_hash and re.fullmatch("[0-9a-f]{64}", own["kv_sha256"]) and
                all(own[k] == case["original"][k] for k in
                    ("recurrent_row", "recurrent_bytes", "recurrent_sha256")), "invalid retained state")
        require(case["donor"] == other and case["loan_returned_sha256"] == donor_hash and
                states["donor"] == dict(own, kv_sha256=donor_hash) and states["restored"] == own,
                "broken donor or inverse")
        require(states["recurrent_only"] == dict(own, kv_sha256=EMPTY, kv_bytes=0, kv_rows=0),
                "recurrent-only control changed more than attention")
        for arm, records in {"full": history["records"], **case["records"]}.items():
            require(len(records) == 4, "missing query")
            for record in records:
                # Never consume a gold key or the baseline's saved choice.
                views[arm].append((scores(record, historical=arm == "full"), record["full_sha256"]))
    require(trial["primer_sha256"] == trial["cases"][ORDER[-1]]["states"]["own"]["kv_sha256"],
            "donor cycle did not close")
    matches = {arm: compare(views["full"], views[arm]) for arm in ARMS}
    effects = {arm: compare(views["own"], views[arm]) for arm in ARMS[1:]}
    restoration = effects["restored"]["full_hash_matches"] == 24
    exact = matches["own"]["full_hash_matches"] == 24
    causal = all(effects[arm]["full_hash_matches"] < 24 for arm in ("donor", "recurrent_only"))
    return {"queries": 24,
            "best_constant_matches": max(Counter(choice(x) for x, _ in views["full"]).values()),
            "against_full_history": matches, "against_own_row": effects,
            "post_inverse_exact": restoration, "full_history_exact": exact,
            "both_controls_change_logits": causal, "exact_reuse_gate": restoration and exact and causal}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--visibility", action="store_true", help="audit the visibility control")
    path = VISIBILITY if parser.parse_args().visibility else REPORT
    print(json.dumps(evaluate(json.loads(path.read_bytes())), indent=2, allow_nan=False))
