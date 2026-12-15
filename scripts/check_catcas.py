"""Offline scorer. No keys or reports are sent to the remote inference process."""
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catcas_job import EXPERIMENT, MODEL_SHA, ARMS, STARTUP, require, sha
from check_qwen35_adaptive import REPORT as PREDECESSOR, SOURCES, grade_observations
from check_qwen35_fidelity import scores

REPORT = PREDECESSOR.with_name("qwen35-08b-catcas-port.json")
STARTUP_REPORT = PREDECESSOR.with_name("qwen35-08b-catcas-startup.json")
NEW_PAIR = {"joint": ("MJKL", "DABC"), "changed_f": ("LKJM", "DABC"),
            "changed_g": ("MJKL", "ACDB"), "reordered": ("MJKL", "DABC")}
PRIOR_SHA = "80a6e1cd2cbc128a6e3256c45a940d372fa1ad415f442eab54c5436e141993f7"


def evaluate(packet):
    require(hashlib.sha256(PREDECESSOR.read_bytes()).hexdigest() == PRIOR_SHA, "predecessor changed")
    if packet["id"] == STARTUP:
        return evaluate_startup(packet)
    require(packet["id"] == EXPERIMENT, "unknown study")
    return grade_arm(packet, packet)


def grade_arm(packet, trial, arm=None):
    r, g, d = trial["result"], trial["guard"], packet["deployment"]
    schema = "neo.catcas.startup.v1" if arm else "neo.catcas.port.v1"
    require(trial["returncode"] == 0 and r["schema"] == schema
            and r["model_sha256"] == MODEL_SHA and r["model_bytes"] == 1516744736
            and r["variant"] == "0.8b" and r["vocab_size"] == 248320, "wrong model")
    require(r["threads"] == 6 and g["cpu_set"] == list(range(6))
            and g["limits"] == {"memory.max": "max", "memory.high": "max", "memory.swap.max": "max"}
            and all(g["events"][k] == 0 for k in ("oom", "oom_kill", "high", "max"))
            and g["peak_bytes"] > 0 and g["child_peak_rss_bytes"] > 0 and g["min_available_bytes"] > 2 << 30,
            "bad service receipt")
    require(packet["preflight"]["bf16_test"] == "passed"
            and packet["preflight"]["backend"] == d["backend"] == r["backend"] == r["device"]["backend"]
            and re.fullmatch("[0-9a-f]{40}", d["commit"]), "backend receipt")
    require(r["backend"] == "Vulkan+CPU" and "1050" in r["device"]["device"]
            and packet["preflight"]["device"] == r["device"]["device"]
            and r["gpu_tensor_bytes"] > 800 << 20, "missing discrete GPU weights")
    require(d["files"].keys() == {"worker", "port", "factors", "qemu", "driver", "display", "icd"}
            and all(re.fullmatch("[0-9a-f]{64}", item["sha256"]) for item in d["files"].values()),
            "incomplete manifest")
    require((r["projected_vectors"], r["prefix_tokens"], r["table_tokens"], r["query_tokens"])
            == (40, 65, 342, 152), "incomplete work")
    require(r["vault_ids"] == [604, 710, 436, 380] and r["code_ids"] == [357, 417, 351, 414],
            "wrong embedding bank")
    grade = grade_observations(r, probes=5, sources=NEW_PAIR if arm else SOURCES)
    observations = grade["observations"]
    original = observations["joint"]["codes"]
    for name in ("changed_f", "changed_g", "reordered"):
        grade[name + "_changes"] = sum(a != b for a, b in zip(original, observations[name]["codes"]))

    def by_key(rows):
        return {row["query"]: row for row in rows}

    cases = r["cases"]
    joint = by_key(cases["joint"]["g"])
    grade["same_key_parity"] = (len(joint) == 4 and joint == by_key(cases["joint"]["wrong_feedback"])
                                == by_key(cases["changed_f"]["g"]))
    grade["exact_pass"] = (grade["bounded_pass"] and grade["same_key_parity"]
                           and grade["changed_f_changes"] == grade["changed_g_changes"] == 4
                           and grade["reordered_changes"] == 0
                           and all(n == 16 for arm in ("adaptive", "direct") for n in grade[arm].values()))
    return grade


def evaluate_startup(packet):
    require(sha(REPORT) == "fd0b7d7af96d9064bd746fc95cb79faa3d64bd9ef86fec323149de0032a2fba1", "CatCAS predecessor changed")
    require(tuple(packet["arms"]) == ARMS, "missing or reordered arm")
    grades, panels = {}, {}
    for name, trial in packet["arms"].items():
        grade = grade_arm(packet, trial, name)
        r = trial["result"]
        first = "direct_joint" if name.endswith("_native") else "joint"
        require(r["arm"] == name and r["first"] == first, "first route changed")
        if name.startswith("practice_"):
            require(r["practice"]["tokens"] == 21, "wrong practice cost")
            scores({k: v for k, v in r["practice"].items() if k != "tokens"})
        else:
            require(r["practice"] is None, "unexpected practice")
        c = panels[name] = r["cases"]
        f_match = sum(a == b for a, b in zip(c[first]["f"], c["returned"]["f"]))
        later = "joint" if first == "direct_joint" else "direct_joint"
        later_match = sum(a == b for stage in ("f", "g")
                          for a, b in zip(c[later][stage], c["returned"][stage]))
        grades[name] = {k: grade[k] for k in ("adaptive", "direct", "exact_rows", "return_rows",
                                               "feedback_changes", "same_key_parity", "exact_pass")}
        grades[name].update(first_f_vs_return=f_match, other_vs_return=later_match)
    practice = all(grades[n]["exact_pass"] for n in ARMS if n.startswith("practice_"))
    same = panels["practice_native"] == panels["practice_projected"]
    cold = all(grades[n]["first_f_vs_return"] < 4 and grades[n]["other_vs_return"] == 8
               for n in ARMS if n.startswith("cold_"))
    return {"arms": grades, "practice_pass": practice, "practice_panels_equal": same,
            "both_cold_first_only": cold, "startup_supported": cold and practice and same}


if __name__ == "__main__":
    path = STARTUP_REPORT if sys.argv[1:] == ["--startup"] else REPORT
    print(json.dumps(evaluate(json.loads(path.read_bytes())), indent=2, allow_nan=False))
