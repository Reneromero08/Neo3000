"""Grade the closed 0.8B job without exposing labels to either inference route."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_qwen35_fidelity import choice, scores
from qwen35_small import PILOT, ROOT, require

REPORT = ROOT / "lab/qwen35-08b-adaptive.json"
SOURCES = {
    "joint": ("LJMK", "BCAD"),
    "changed_f": ("KMJL", "BCAD"),
    "changed_g": ("LJMK", "CDBA"),
    "reordered": ("LJMK", "BCAD"),
}


def evaluate(packet):
    r, guard = packet["result"], packet["guard"]
    require(packet["mode"] == "--adaptive" and r["schema"] == "neo.qwen35.adaptive.v1"
            and r["variant"] == "0.8b" and r["backend"] == "CPU" and r["threads"] == 2
            and r["model_sha256"] == "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5"
            and r["model_bytes"] == 1516744736 and r["vocab_size"] == 248320, "wrong runtime")
    require(guard["limits"] == PILOT.limits and 0 < guard["peak_bytes"] < PILOT.stop
            and all(guard["events"][k] == 0 for k in ("max", "oom", "oom_kill")), "unsafe run")
    return grade_observations(r, probes=25)


def grade_observations(r, *, probes, sources=SOURCES):
    require(r["query_count"] == 76 and r["status"] == "observations_complete"
            and r["all_sequences_closed"] is True and r["word_returned"] is True
            and r["disabled_refused"] is True and r["adaptive_probes"] == probes
            and 0 < r["nonzero_toggles"] <= probes, "incomplete intervention")
    before = r["prefix_before"]
    require(before == r["prefix_after"] and 0 < r["prefix_tokens"] == before["kv_rows"]
            and before["kv_bytes"] == r["prefix_tokens"] * 12288
            and before["recurrent_bytes"] == 20201472, "prefix changed")
    ids = r["vault_ids"] + r["code_ids"]
    require(len(r["vault_ids"]) == len(r["code_ids"]) == 4 and len(set(ids)) == 8
            and all(type(i) is int and 0 <= i < r["vocab_size"] for i in ids), "invalid options")
    cases = r["cases"]
    require(set(cases) == set(sources) | {"direct_" + s for s in sources} | {"returned"},
            "missing case")

    def read(rows, keys, alphabet, option_ids):
        require(len(rows) == 4, "missing row")
        output, raw = "", ""
        for row, key in zip(rows, keys):
            require(row["query"] == key, "wrong feedback or question")
            y = choice(scores({k: v for k, v in row.items() if k not in ("query", "top_token")}))
            top = row["top_token"]
            require(y is not None and type(top) is int and 0 <= top < r["vocab_size"], "bad decision")
            require(top not in option_ids or option_ids[y] == top, "inconsistent token")
            output += alphabet[y]
            raw += alphabet[y] if top in option_ids else "-"
        return output, raw

    def equal(left, right):
        return sum(x == y for x, y in zip(left, right))

    def grade(name, f, g):
        case = cases[name]
        require(set(case) == ({"f", "g", "wrong_feedback"} if name == "joint" else {"f", "g"}),
                "unexpected route")
        first, raw_f = read(case["f"], "EFGH", "JKLM", r["vault_ids"])
        final, raw_g = read(case["g"], first, "ABCD", r["code_ids"])
        expected = "".join(g["JKLM".index(x)] for x in f)
        return {"vaults": first, "codes": final, "expected": expected,
                "vault_correct": equal(first, f), "correct": equal(final, expected),
                "raw_vault_correct": equal(raw_f, f), "raw_code_correct": equal(raw_g, expected),
                "raw_vaults": raw_f, "raw_codes": raw_g}

    adaptive = {s: grade(s, *source) for s, source in sources.items()}
    direct = {s: grade("direct_" + s, *source) for s, source in sources.items()}
    grade("returned", *sources["joint"])
    changed = "".join("JKLM"[("JKLM".index(v) + 1) % 4] for v in adaptive["joint"]["vaults"])
    rotated, _ = read(cases["joint"]["wrong_feedback"], changed, "ABCD", r["code_ids"])

    def parity(left, right):
        return sum(a == b for stage in ("f", "g") for a, b in zip(cases[left][stage], cases[right][stage]))

    def totals(rows):
        return {key: sum(v[key] for v in rows.values())
                for key in ("vault_correct", "correct", "raw_vault_correct", "raw_code_correct")}

    exact = sum(parity(s, "direct_" + s) for s in sources)
    returned = parity("joint", "returned")
    changed_count = 4 - equal(rotated, adaptive["joint"]["codes"])
    useful = all(totals(v)[k] == 16 for v in (adaptive, direct) for k in ("vault_correct", "correct"))
    return {"observations": adaptive, "adaptive": totals(adaptive), "direct": totals(direct),
            "exact_rows": exact, "return_rows": returned, "wrong_feedback": rotated,
            "feedback_changes": changed_count,
            "bounded_pass": useful and exact == 32 and returned == 8 and changed_count == 4}


if __name__ == "__main__":
    print(json.dumps(evaluate(json.loads(REPORT.read_bytes())), indent=2))
