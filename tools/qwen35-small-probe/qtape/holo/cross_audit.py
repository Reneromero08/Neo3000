"""Independent 128-image challenge from the 389 never used in the first study."""
import gzip
import io
import json
from pathlib import Path
import sys

import numpy as np

import image_audit as prior
import image_channel as c

DOMAIN = prior.DOMAIN + b"sensor-recovery-v1\0"


def design(path, key):
    original = bytes.fromhex(json.loads(prior.artifact("opening").read_bytes())["seed"])
    first = prior.design(path, original)
    rows = np.loadtxt(io.BytesIO(gzip.decompress(Path(path).read_bytes())), delimiter=",", dtype=np.uint8)
    old = prior.draw(original, b"selection").permutation(len(rows))
    n, l, m = c.SPLIT
    take = prior.draw(key, b"selection").permutation(old[n+l+m:])[:m]
    order = prior.draw(key, b"present").permutation(m)
    cycle = prior.draw(key, b"cycle").permutation(m)
    second = order.copy()
    second[cycle] = order[np.roll(cycle,1)]
    c.check(not set(take).intersection(old[:n+l+m]) and np.all(order != second), "separation")
    selected = rows[np.r_[old[:n+l], take]]
    c.check(np.array_equal(selected[:n+l,:64], first[0][:n+l]), "training changed")
    return selected[:,:64], selected[:,64], np.stack([order,second])


import crossfit as cf
import linear_control as control
import minilm
import uncertainty as stats


def artifact(tag):
    return prior.LAB / (cf.STUDY+"-"+tag+".json")


def read(path):
    return json.loads(path.read_bytes())


def wire(data, sender):
    packet = {}
    for mode in cf.MODES:
        d = json.loads(prior.wire(data,sender["channels"][mode]))
        packet[mode] = {k:d.pop(k) for k in ("frame","messages")}
    d["channels"] = packet
    return json.dumps(d,separators=(",",":"),allow_nan=False).encode()


def recover(data):
    a,b = (read(artifact(k)) for k in ("sender","receiver"))
    for k,d,raw in (("sender",a,prior.wire(data)),("receiver",b,wire(data,a))):
        c.check(d["study"]==cf.STUDY and d["role"]==k and d["prior"]==cf.PREVIOUS
                and d["controller"]==c.digest(Path(cf.__file__).read_bytes())
                and d["commitment"]==cf.COMMIT and d["inputs"]==c.digest(raw)
                and d["minimum_available"] > 6 << 30 and d["swap"]==d["oom"]==0, "provenance")
    c.check(a["inputs"]==cf.INPUT and len(a["boots"])==256 and
            [w["observations"] for w in a["workers"]]==[640],"sender")
    for j,r in enumerate(a["boots"]):
        c.check(r["scores"]==16 and r["disabled"]==(j>=128)==(r["tape"]==r["mid"])
                and (j<128 or r["profile"]==c.digest(bytes(128))),"guest")
    c.check(b["observations"]==[1280]+([768]+[128]*10)*2 and
            b["reference_error"]["maximum"]<.0003 and b["encoder"]==minilm.CHECKPOINT,"receiver")
    old = read(prior.artifact("receiver"))
    c.check(a["channels"]["native"]["frame"]==read(prior.artifact("sender"))["frame"]
            and b["hidden"]==old["hidden"],"training data")
    c.check(set(b["conditions"])=={x+"_"+y for x in cf.MODES for y in cf.MODES},"cells")
    table = {}
    seal = dict(study=cf.STUDY,commitment=cf.COMMIT,hashes={k:c.digest(artifact(k).read_bytes())
                for k in ("sender","receiver")},predictions={},max_order_error=0.)
    for name,cell in b["conditions"].items():
        u,v = name.split("_")
        if u==v=="native":
            c.check(cell["map_hash"]==old["map_hash"] and cell["calibration"]==old["calibration"],
                    "changed native map")
        arms = cell["predictions"]
        c.check(set(arms)==(set(c.ARMS)-{"compact"} if u==v else {"aligned"})
                and cell["orthogonality"]<1e-10, "arms")
        row = {}
        for k,values in arms.items():
            a0,b0 = (x[p.argsort()] for x,p in zip(c.finite(values,(2,128,26)),data[2],strict=True))
            err = float(abs(a0-b0).max())
            c.check(err<1e-5 and np.array_equal(a0[:,:10].argmax(1),b0[:,:10].argmax(1)),"order")
            if k=="suppressed":
                c.check(np.ptp(a0,axis=0).max()<1e-5,"suppression")
            row[k] = a0
            seal["max_order_error"] = max(seal["max_order_error"],err)
        seal["predictions"][name] = {k:c.bind(x) for k,x in row.items()}
        table[name] = row
    return seal,table


def score(data, key):
    seal,table = recover(data)
    c.check(seal==read(artifact("seal")),"unbound predictions")
    x,y,_ = data
    n,l,m = c.SPLIT
    baseline = c.sensor(x[:n],x) @ c.principal(c.sensor(x[:n],x[:n]),8).T
    train = c.targets(x[n:n+l],y[n:n+l])
    test = c.targets(x[-m:],y[-m:])[:,10:]
    masks = np.where(prior.draw(key,b"contrasts").random((m,16)).argsort(1)<8,1.,-1.)
    avg = train[:,10:].mean(0)
    norm = np.sum(((test-avg)*masks).sum(1)**2)
    table["pixels"] = dict(aligned=c.knn(baseline[n:n+l],baseline[-m:],train))
    new = read(artifact("sender"))["channels"]["recovered"]
    table["recovered_linear"] = control.solve(data,new)
    table["linear_linear"] = control.solve(data,None)
    record = read(artifact("receiver"))
    results,hits,errors = {},{},{}
    for name, row in table.items():
        pred = row["aligned"]
        hits[name] = (pred[:,:10].argmax(1) == y[-m:])
        errors[name] = (((test-pred[:,10:])*masks).sum(1)**2)*m/norm
        entry = dict(hits=int(hits[name].sum()),skill=float(1-errors[name].mean()),
                     interval=stats.exact_interval(int(hits[name].sum()),m))
        if name in record["conditions"]:
            entry["fit_error"] = record["conditions"][name]["fit_error"]
        if "suppressed" in row:
            row["shift"] = np.roll(pred,1,axis=0)
            detail,check = control.evaluate(row,data,key)
            c.check(np.array_equal(check,hits[name]) and
                    abs(entry["skill"]-detail["arms"]["aligned"]["skill"])<1e-10,"secondary")
            k = detail["conditional"]
            entry.update(detail,beyond_class=bool(k["p"]<=.005 and k["reduction"]>=.05))
        results[name] = entry
    a,b = "recovered_recovered","native_native"
    main,ref = results[a],results[b]
    gate = (main["joint"] and main["hits"]-ref["hits"]>=13 and main["skill"]-ref["skill"]>=.10
            and main["fit_error"]<ref["fit_error"])
    comparisons = {k:dict(hit_test=stats.discordance(hits[a],hits[k]),
                         skill_gain=stats.paired(errors[k]-errors[a])) for k in results if k!=a}
    return dict(conditions=results,paired=comparisons,intervention=bool(gate))


def main(argv):
    op,path,*args = argv
    key = bytes.fromhex(read(artifact("opening"))["seed"]) if op=="verify" else Path(args[0]).read_bytes()
    c.check(len(key)==32 and c.digest(DOMAIN+key)==cf.COMMIT, "key")
    data = design(path,key)
    if op=="receiver":
        raw = wire(data,read(artifact("sender")))
        with Path(args[1]).open("xb") as f:
            f.write(raw)
        return dict(request=c.digest(raw),extent=len(raw))
    if op=="seal":
        return recover(data)[0]
    if op in ("open","verify"):
        result = score(data,key)
        if op=="verify":
            c.check(result==read(artifact("opening"))["result"], "published outcome")
            return result
        return dict(seed=key.hex(),result=result)
    raise ValueError(op)


if __name__=="__main__":
    print(json.dumps(main(sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
