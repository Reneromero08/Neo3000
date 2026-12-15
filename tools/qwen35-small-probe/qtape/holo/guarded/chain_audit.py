"""Fail-closed public audit of the registered chain, including every negative arm."""
import hashlib
import json
from pathlib import Path

import neural_chain as n
import pipeline as p
import runtime as rt

LAB = Path(__file__).resolve().parents[5]/"lab"


def hash_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(r, sealed):
    freeze = json.loads(sealed)
    rt.need(rt.sha(sealed) == r["predictions"] and rt.encode(freeze)+b"\n" == sealed, "seal")
    rt.need(freeze["controller"] == r["controller"] == hash_file(n.__file__) and
            r["pipeline"] == n.PIPE == hash_file(p.__file__) and r["runtime"] == n.RUNTIME ==
            hash_file(rt.__file__), "code")
    rt.need(r["id"] == freeze["id"] == n.ID and freeze["image"] == r["guest"] ==
            r["image"] == p.CHAIN and r["base_guest"] == rt.MIXED and
            freeze["worker"] == p.WORKER and freeze["archive"] == r["model"]["archive"] and
            freeze["registry"] == r["registry"], "identity")
    rt.need([t["seed"] for t in freeze["panels"]] == n.SEEDS, "panels")
    checks, packets, costs = {}, [], []
    for j, (panel, comparison) in enumerate(zip(freeze["panels"], r["comparisons"], strict=True)):
        arms = panel["arms"]
        tests = comparison["arms"]
        expected = set(p.MODES if j == 0 else ["live", "history_off"]) | {"reseed"}
        rt.need(set(arms) == expected and set(tests) == expected-{"refuse"}, "missing controls")
        live = arms["live"]
        rt.need(len(comparison["native_hidden"]["steps"]) == n.T and
                len(comparison["native_stages"]) == 3, "scope")
        for name, arm in arms.items():
            key = f"{j}/{name}"
            packets.append(arm["packet"])
            costs.append(arm["seconds"])
            rt.need(arm["tape"] == arm["returned"] and arm["error"] == (2 if name=="refuse" else 0)
                    and arm["mode"] == ("live" if name=="reseed" else name)
                    and arm["lane"] == 7 and arm["seed"] == (0xDEADBEEF if name=="reseed" else 17)
                    and arm["bytes_in"] == 96+2048*n.T+2064*6144, key)
            if name == "refuse":
                rt.need("activation" not in arm and "hidden" not in arm, "output on refusal")
                continue
            q = tests[name]
            rt.need(len(arm["hidden"]["steps"]) == n.T and len(arm["stages"]) == 3, "positions")
            match = [a==b for a,b in zip(arm["hidden"]["steps"],
                                         comparison["native_hidden"]["steps"], strict=True)]
            stages = [a==b for a,b in zip(arm["stages"],comparison["native_stages"],strict=True)]
            rt.need(match == q["hidden_equal"] and stages == q["against_native"] and
                    q["terminal"]["observed"] == arm["activation"] and
                    q["terminal"]["words"] == n.T*6144 and q["terminal"]["reference"] ==
                    tests["live"]["terminal"]["reference"], "digest linkage")
            checks[key+"/oracle"] = q["against_oracle"] == [True]*3
            checks[key+"/tap"] = (q["tapped_equal"] and comparison["pre"]["differences"] == 0 and
                                  arm["tapped"] == panel["pre"] == comparison["pre"]["reference"])
            checks[key+"/rollback"] = arm["repairs"] == int(name=="guarded")
            if name in ("live", "guarded", "reseed"):
                checks[key+"/exact"] = (all(match) and all(stages) and
                    q["terminal"]["differences"] == 0 and
                    arm["activation"] == live["activation"] == q["terminal"]["reference"] and
                    arm["hidden"]["all"] == comparison["native_hidden"]["all"])
            else:
                checks[key+"/causal"] = (not all(match) and q["terminal"]["differences"] > 0 and
                                           arm["activation"] != live["activation"])
                if name == "history_off":
                    checks[key+"/past"] = match[0] and not all(match[1:])
    a = r["resources"]
    rt.need(len(set(packets)) == len(packets) == 12 and a["boots"] == len(packets)+3 and
            a["oom"] == a["swap"] == 0 and a["peak"] < a["high_bytes"] == rt.HIGH
            and a["max_bytes"] == rt.LIMIT and a["minimum_available"] > 6 << 30, "resources")
    rt.need([m["mode"] for m in r["io"]] == ["inject","holo"] and
            [m["steps"] for m in r["io"]] == [11*n.T, 2*n.T+6], "network calls")
    return dict(passed=all(checks.values()), predicates=len(checks),
                failures=[k for k,v in checks.items() if not v], guest_seconds=sum(costs),
                payload_bytes=sum(a["bytes_in"] for panel in freeze["panels"] for a in panel["arms"].values()))


if __name__ == "__main__":
    data = json.loads((LAB/(n.ID+".json")).read_bytes())
    print(json.dumps(audit(data, (LAB/(n.ID+"-predictions.json")).read_bytes()), indent=2))
