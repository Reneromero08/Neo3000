"""Audit public receipts against their predecessor seals, without any model or VM."""
from pathlib import Path
import json

import external
import qualify
import runtime as rt

LAB = Path(__file__).resolve().parents[5]/"lab"


def read(name, digest):
    b = (LAB/(name+".json")).read_bytes()
    rt.need(rt.sha(b) == digest, name)
    return json.loads(b)


def identity(result, script, boots):
    rt.need(result["guest"] == rt.MIXED and result["runtime"] == qualify.RUNTIME ==
            rt.sha(Path(rt.__file__).read_bytes()) and
            result["controller"] == rt.sha(Path(script.__file__).read_bytes()), "source")
    m = result["resources"]
    rt.need(m["boots"] == boots and m["peak"] < rt.HIGH and m["high_bytes"] == rt.HIGH and
            m["max_bytes"] == rt.LIMIT and m["oom"] == m["swap"] == 0 and
            m["minimum_available"] > 6 << 30 and int(m["memory_events"]["max"]) == 0, "resources")


def verify():
    reg = read(qualify.STUDY, "2143e21b8f5c0edbe906f4a18f17f9baec2f890e4830736aba2265e5e8ed43b2")
    identity(reg, qualify, 311)
    prev = read(qualify.ROOT+"-replay", qualify.REPLAY)["verified"]
    rt.need(reg["prior"] == qualify.REPLAY and set(prev) == set(reg["replay"]), "predecessor")
    for k, p in prev.items():
        d = reg["replay"][k]
        rt.need(d["previous"] == p["trace"] and d["rows"] == p["rows"] and
                d["programs"] == p["programs"] and d["rejected"] == p.get("rejected", 0), k)
    rt.need(len(reg["native"]) == 9, "native count")
    for k in ["A_True", "A_False", "B_True", "B_False", "C_True", "C_False", "coupled"]:
        r = qualify.expected(k)
        v = reg["native"][k]
        rt.need(v["guard"] == r["guard"] and v["raw"] == r["raw_step_sha256"], k)
    for k in ("factor", "dense"):
        rt.need(reg["native"][k]["refused"] == f"guarded_{k}_range", "overflow")

    r = read(external.ID, "fb4334fd7116a7172c43f840fadea6bfc16d60444cdacd5657a6d2edd651a3ef")
    identity(r, external, 98)
    prediction = read(external.ID+"-predictions", r["predictions"])
    rt.need(prediction == r["external"] and r["registry"] == reg["registry"] and
            r["projection"]["trace"] == prediction["projection"] and
            r["inputs"] == external.SEEDS and r["tensor"] == external.BETA, "trial")
    old = read(qualify.ROOT+"-beta", prev["beta"]["source"])
    rt.need(all(prediction["prior"][k] == old[k] for k in ("inputs", "pre", "beta", "hidden")),
            "replication")
    for tag in ("fresh", "reproduction"):
        panel = r["sections"][tag]
        for k in ("gate", "derived", "pre", "hidden"):
            a = panel[k]
            rt.need(a["differences"] == 0 and a["observed"] == a["reference"] and
                    a["words"] == (512 if k == "gate" else 32768), tag+" "+k)
        rt.need(panel["disabled"]["changed_rows"] == 32, "null effect")
    for k in ["None", "0", "8", "15"]:
        rt.need(r["decisions"][k] == dict(rollbacks=0 if k == "None" else 64, restored=True), "guard")
    print("Verified public summaries against historical and external seals. Private packets remain on CatCAS.")


if __name__ == "__main__":
    verify()
