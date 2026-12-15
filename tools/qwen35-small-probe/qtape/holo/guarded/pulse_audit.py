"""Verify both eight-step counterfactuals. Reads public artifacts only."""
import json
from pathlib import Path
import sys

import numpy as np

import coordinates as cfg
import neural_chain as n
import pipeline
import pulse
import replay_chain as w
import runtime as rt

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[4]/"lab"
sys.path.insert(0,str(HERE.parent/"jspace"))
try:
    import capture
finally:
    sys.path.pop(0)


def delta(a,b):
    rt.need(len(a["steps"])==len(b["steps"])==8,"steps")
    mask=[i+1 for i,(u,v) in enumerate(zip(a["steps"],b["steps"],strict=True)) if u!=v]
    rt.need(bool(mask)==(a["all"]!=b["all"]),"digest contradiction")
    return mask


def equal(d,size):
    return (d["words"]==size and d["changed_rows"]==d["differences"]==0 and
            d["reference"]==d["observed"] and len(d["reference"])==64)


def audit(r,sealed,parent):
    f=json.loads(sealed)
    rt.need(rt.sha(sealed)==r["predictions"] and rt.encode(f)+b"\n"==sealed,"seal")
    for key,ref,file in [("controller",f["controller"],pulse),("coordinates",pulse.COORD,cfg),
                         ("independent",pulse.INDEPENDENT,w),("runtime",cfg.RUNTIME,rt),
                         ("pipeline",n.PIPE,pipeline),("driver",cfg.DRIVER,n)]:
        rt.need(r[key]==ref==rt.sha(Path(file.__file__).read_bytes()),key)
    rt.need(f["id"]==r["id"]==pulse.ID and f["image"]==r["guest"]==w.IMAGE==pipeline.CHAIN and
            r["base_guest"]==rt.MIXED and f["worker"]==cfg.WORKER and
            f["archive"]==parent["archive"]==r["model"]["archive"] and
            f["registry"]==parent["registry"]==r["registry"] and f["tensors"]==parent["tensors"],
            "worker, archive or image")
    rt.need(tuple(v["seed"] for v in f["panels"])==pulse.SEEDS and
            [(m["mode"],m["steps"]) for m in r["io"]]==[("inject",100),("holo",38)] and
            all(m["reads"]==23464 and m["streamed"]==1537627008 for m in r["io"]),"scope")
    resources=r["resources"]
    rt.need(resources["oom"]==resources["swap"]==0 and resources["boots"]==11 and
            resources["minimum_available"]>6<<30 and resources["peak"]<resources["high_bytes"]==rt.HIGH
            and resources["max_bytes"]==rt.LIMIT, "accounting")
    checks={}
    masks={}
    packets=[]
    elapsed=0.
    for panel,gold in zip(f["panels"],r["truth"],strict=True):
        seed=panel["seed"]
        arms,paths=panel["arms"],panel["paths"]
        rt.need(set(arms)==set(pulse.ARMS) and set(paths)==set(arms)|set(pulse.CROSSED) and
                set(gold)=={"A","B"}, "arm set")
        x=pulse.rows(capture.sensor(capture.objects(np.random.default_rng(seed),9),"A"))
        rt.need(panel["inputs"]=={s:n.tracking(capture,v) for s,v in x.items()},"inputs")
        def check(k,ok):
            checks[str(seed)+"/"+k]=bool(ok)
        for s,g in gold.items():
            rt.need(set(g["terminal"])==({"A","repair","reseed"} if s=="A" else {"B"}),
                    "terminal set")
            check(s+"/normalization",equal(g["norm"],8192) and panel["norm"][s]==g["norm"]["reference"])
            check(s+"/oracle",len(g["words"])==len(g["rows"])==len(g["digests"])==3 and
                  g["digests"]==g["independent"] and all(equal(d,49152) and d["observed"]==v["all"]
                  for d,v in zip(g["words"],g["rows"],strict=True)))
        for name,a in arms.items():
            host="B" if name=="B" else "A"
            tape_seed=0xdeadbeef if name=="reseed" else 17
            rt.need(a["origin"]==host and a["mode"]==("guarded" if name=="repair" else "live") and
                    a["seed"]==tape_seed and a["error"]==0 and a["lane"]==7 and
                    a["bytes_in"]==96+2048*8+2064*6144,"packet")
            elapsed+=a["seconds"]
            packets.append(a["packet"])
            check(name+"/closure",a["returned"]==a["tape"]==w.marked(tape_seed))
            check(name+"/repairs",a["repairs"]==int(name=="repair"))
            g=gold[host]
            check(name+"/stages",a["stages"]==g["digests"] and a["activation_rows"]==g["rows"][2])
            t=g["terminal"][name]
            check(name+"/native",equal(t,49152) and a["activation"]==t["observed"]==g["rows"][2]["all"]
                  and paths[name]["hidden"]==g["hidden"])
        for key,v in paths.items():
            host,signal = pulse.CROSSED[key] if key in pulse.CROSSED else (arms[key]["origin"],key)
            rt.need(v["source"]==panel["inputs"][host]["all"] and
                    v["signal"]==arms[signal]["activation"] and v["norm"]==panel["norm"][host],"crossed arm")
        a,b=panel["reset"]
        for singleton,s in zip((a,b),("A","B"),strict=True):
            rt.need(singleton["signal"]==arms[s]["activation_rows"]["steps"][-1] and
                    singleton["source"]==panel["inputs"]["A"]["steps"][-1] and
                    singleton["hidden"]["steps"]==[singleton["hidden"]["all"]],"singleton")
        check("reset",a==b)
        observations={}
        def contrast(key,left,right,expected):
            observations[key]=delta(left,right)
            check(key,observations[key]==expected)
        contrast("input",panel["inputs"]["A"],panel["inputs"]["B"],[4])
        for j,kind in enumerate(("qkv","conv","silu")):
            contrast(kind,gold["A"]["rows"][j],gold["B"]["rows"][j],[4] if j==0 else [4,5,6,7])
        for left,right in (("A","B"),("A","A_by_B"),("B","B_by_A")):
            contrast(left+"/"+right,paths[left]["hidden"],paths[right]["hidden"],[4,5,6,7,8])
        masks[seed]=observations
    rt.need(len(set(packets))==8,"packet uniqueness")
    return dict(passed=all(checks.values()),predicates=len(checks),failures=[k for k,v in checks.items() if not v],
                masks=masks,guest_seconds=elapsed)


def read():
    raw=(LAB/(n.ID+"-predictions.json")).read_bytes()
    rt.need(rt.sha(raw)==cfg.PRIOR,"parent")
    return audit(json.loads((LAB/(pulse.ID+".json")).read_bytes()),
                 (LAB/(pulse.ID+"-predictions.json")).read_bytes(),json.loads(raw))


if __name__=="__main__":
    summary=read()
    print(json.dumps(summary))
    if not summary["passed"]:
        raise SystemExit(1)
