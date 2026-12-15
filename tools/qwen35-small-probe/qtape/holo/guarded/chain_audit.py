"""Fail-closed public audit of the registered chain, including every negative arm."""
import hashlib
import json
from pathlib import Path

import neural_chain as n
import pipeline as p
import replay_chain as witness
import runtime as rt

LAB = Path(__file__).resolve().parents[5]/"lab"


def hash_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(r, sealed, *, coordinates=False):
    driver, worker = n, p.WORKER
    if coordinates:
        import coordinates as driver
        worker = driver.WORKER
        rt.need(r.get("driver") == driver.DRIVER == hash_file(n.__file__), "parent driver")
    freeze = json.loads(sealed)
    rt.need(rt.sha(sealed) == r["predictions"] and rt.encode(freeze)+b"\n" == sealed, "seal")
    rt.need(freeze["controller"] == r["controller"] == hash_file(driver.__file__) and
            r["pipeline"] == n.PIPE == hash_file(p.__file__) and r["runtime"] == n.RUNTIME ==
            hash_file(rt.__file__), "code")
    rt.need(r["id"] == freeze["id"] == driver.ID and freeze["image"] == r["guest"] ==
            r["image"] == p.CHAIN and r["base_guest"] == rt.MIXED and
            freeze["worker"] == worker and freeze["archive"] == r["model"]["archive"] and
            freeze["registry"] == r["registry"], "identity")
    rt.need([t["seed"] for t in freeze["panels"]] == n.SEEDS and
            freeze["panels"][0]["arms"]["live"]["packet"] == witness.FIRST and
            freeze["archive"] == "be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f",
            "panels, first packet or archive")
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
            rt.need(arm["tape"] == arm["returned"] == witness.marked(arm["seed"])
                    and arm["error"] == (2 if name=="refuse" else 0)
                    and arm["mode"] == ("live" if name=="reseed" else name)
                    and arm["lane"] == 7 and arm["seed"] == (0xDEADBEEF if name=="reseed" else 17)
                    and arm["bytes_in"] == 96+2048*n.T+2064*6144, key)
            if name == "refuse":
                rt.need(not {"activation","hidden","stages"}.intersection(arm) and
                        arm["repairs"] == 0, "output on refusal")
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
    rt.need(all((m["reads"],m["streamed"]) == (23464,1537627008) for m in r["io"]) and
            [m["mode"] for m in r["io"]] == ["inject","holo"] and
            [m["steps"] for m in r["io"]] == [11*n.T, 2*n.T+6], "network calls")
    return dict(passed=all(checks.values()), predicates=len(checks),
                failures=[k for k,v in checks.items() if not v], guest_seconds=sum(costs),
                payload_bytes=sum(a["bytes_in"] for panel in freeze["panels"] for a in panel["arms"].values()))


def replay_check(evidence, source, sealed):
    f = json.loads(sealed)
    a = evidence["resources"]
    rt.need(evidence["id"]==n.ID+"-replay" and evidence["source"]==rt.sha(source) and
            evidence["predictions"]==rt.sha(sealed) and evidence["runtime"]==n.RUNTIME and
            evidence["guest"]==witness.IMAGE and evidence["controller"]==hash_file(witness.__file__)
            and a["boots"]==13 and a["swap"]==a["oom"]==0 and a["peak"]<rt.HIGH,
            "replay identity")
    targets = {(j,k):(v["receipt"],v["packet"]) for j,row in enumerate(f["panels"])
               for k,v in row["arms"].items()}
    observed = {(q["panel"],q["arm"]):(q["receipt"],q["packet"]) for q in evidence["checks"]}
    rt.need(len(evidence["checks"])==len(targets)==12 and targets==observed,"replay coverage")
    success = all(q["independent"]==[True]*3 and q["terminal"] is True
                  for q in evidence["checks"] if q["arm"]!="refuse")
    rt.need(success==evidence["exact"],"replay verdict")
    return success


def coordinate_audit(data, sealed, source, previous, replay):
    import coordinates as trial
    rt.need(rt.sha(source)=="f0dd44afef7c04d4d1eec29fb45d47181799764b3f97e7803d3ae44b99e41099" and
            rt.sha(previous)==trial.PRIOR and json.loads(source)["predictions"]==trial.PRIOR and
            replay_check(replay,source,previous),"independent reference")
    result = audit(data,sealed,coordinates=True)
    old,new = map(json.loads,(previous,sealed))
    rt.need(new["prior"]==trial.PRIOR and old["tensors"]==new["tensors"]
            and old["registry"]==new["registry"],"tensors")
    for prior,now,comp in zip(old["panels"],new["panels"],data["comparisons"],strict=True):
        rt.need(all(now[k]==prior[k] for k in ("source","inputs","pre","seed")), "camera")
        for key,a in prior["arms"].items():
            b=now["arms"][key]
            omit={"seconds","hidden","tapped"}
            rt.need({k:v for k,v in a.items() if k not in omit}==
                    {k:v for k,v in b.items() if k not in omit},"changed guest evidence")
        stages=comp["native_vs_oracle"]
        rt.need(len(stages)==3 and all(t["words"]==36864 for t in stages) and
                [t["differences"]==0 and t["observed"]==t["reference"] for t in stages]
                ==comp["arms"]["live"]["against_native"], "native diagnostics")
    result["independent_replay"]=True
    return result


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--coordinates",action="store_true")
    args=parser.parse_args()
    raw = (LAB/(n.ID+".json")).read_bytes()
    sealed = (LAB/(n.ID+"-predictions.json")).read_bytes()
    result = audit(json.loads(raw),sealed)
    path = LAB/(n.ID+"-replay.json")
    result["independent_replay"] = (replay_check(json.loads(path.read_bytes()),raw,sealed)
                                    if path.is_file() else None)
    if args.coordinates:
        import coordinates as trial
        result=coordinate_audit(json.loads((LAB/(trial.ID+".json")).read_bytes()),
               (LAB/(trial.ID+"-predictions.json")).read_bytes(),raw,sealed,json.loads(path.read_bytes()))
    print(json.dumps(result,indent=2))
    if not result["passed"] or result["independent_replay"] is not True:
        raise SystemExit(1)
