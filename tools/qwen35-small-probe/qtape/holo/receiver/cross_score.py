"""Score locked donor predictions against unreleased queries. No model dependencies."""
import json
import sys

import numpy as np

import blind as old
import cross_blind as b
import cross_align as a
import score as prior
import emitter
from cross_align import ID,need,digest,sha

PRIMARY = ("unaligned","wrong_pair","rotated","null","shuffled")
SECONDARY = ("linear","direct","raw_aligned","raw_inverse")
BOOT = (123760,123761)


def distinct(x):
    previous = json.loads((b.LAB/(old.ID+"-opening.json")).read_bytes())
    former,_ = old.material({k:bytes.fromhex(v) for k,v in previous["keys"].items()})
    z = a.anchors()
    history = prior.distinct(np.vstack((x,z,former)))
    return dict(earlier=history["prior_rows"]+len(former),public=len(z),new=len(x),overlap=0)


def audit(locks,x,order):
    records = {k:b.read(k) for k in b.ROLES}
    align,s,q,r,w = records.values()
    fit = json.loads((b.LAB/"neo-janchors-20261215-fit.json").read_bytes())
    need(w["frozen"]==fit["arrays"] and w["order"]==digest(order) and
         all(v<1e-11 for v in w["independent"].values()) and max(w["fit_errors"].values())<1e-9
         and w["ols"]<1e-10 and w["camera"]<1e-6,"witness")
    need(align["inputs"]==digest(a.anchors()) and s["mapping"]==align["mapping"] and
         align["certificate"]["orthogonality"]<1e-10 and align["certificate"]["radius_error"]<1e-10
         and align["certificate"]["trace_gap"]<1e-10,"map")
    for z,count in ((align["mpnet"],a.PUBLIC),(s["capture"],a.N)):
        need(z["model"]==a.MP and z["rows"]==count and z["ref32"]<.001 and z["ref64"]<1e-9,"donor")
    for z in (align["qwen"],q["qwen"]):
        cap = z["capture"]
        need(cap["worker"]==emitter.CUT and cap["references"]==16 and cap["late"]==2 and
             z["error"]["max"]<2e-5,"reference")
    need(w["messages"]["qwen"]==q["qwen"]["j"] and s["error"]["max"]<2e-5 and
         s["integer"]==s["repeat"] and s["null"]==sha(bytes(a.N*32*8)),"wire precision")
    need(r["received"]==r["wire"]==r["repaired"]==sha(b.channel(x,order)) and
         r["fault_rollbacks"]==a.N and r["clean_rollbacks"]==0 and r["registry"]==s["registry"],"wire")
    source = "bin/g-x_source-"+digest(x)[:14]
    model = "bin/g-mpnet-"+a.MP[:14]
    deny = {source,model,"models",a.MASK[1],"relay/neo-guarded-j-20261215-parameters.npz"}
    deny.update("relay/"+ID+suffix for suffix in ("-map.npz","-controls.npz","-pairs.npz",
                "-sender.json","-sender.trace","-qref.json","-baseline.npz","-hidden.npz","-alignment.json"))
    need(set(r["masked"])==deny and all(set(a.MASK)<=set(d["masked"]) for d in (align,s,q))
         and model in q["masked"] and "models" in s["masked"] and
         "relay/"+ID+"-controls.npz" in s["masked"],"isolation")
    for label,d,op,rows,n in (("sender",s,"57",3072,384),("receiver",r,"55",2048,128)):
        t = d["tape"]
        witness = w["transport"][label]
        need(witness["programs"]==t["programs"]==t["opcounts"][op]==len(set(t["packets"]))==n
             and witness["rows"]==t["rows"]==rows and d["resources"]["boots"]==n+2
             and d["guest"]==t["guest"]==fit["guest"],"packets")
    for label,d in records.items():
        u = d["resources"]
        need(digest_record(label)==locks[label] and u["oom"]==u["swap"]==0 and
             u["peak"]<u["high_bytes"]==6<<30 and u["max_bytes"]==8<<30 and
             u["minimum_available"]>6<<30 and (label in ("sender","receiver") or u["boots"]==0),"resources")
    return records


def digest_record(label):
    return sha(b.location(label).read_bytes())


def evaluate(x,q,output,dense,seed):
    stats = prior.evaluate(x,q,output,dense,seed)
    boots = np.random.default_rng(seed).integers(stats["groups"],size=(prior.REPS,stats["groups"]))
    predictions = dict(output,shuffled=np.roll(output["residual"],prior.BLOCK,axis=0))
    credits = {k:prior.score(y,q,x)[0] for k,y in predictions.items()}
    contrasts = {k:prior.contrast(credits["residual"],credits[k],boots) for k in (*PRIMARY,*SECONDARY,"qwen")}
    stats["comparisons"] = contrasts
    return stats


def decide(panels):
    for family,threshold in ((PRIMARY,.10),(SECONDARY,.01)):
        rows = [p["comparisons"][name] for p in panels.values() for name in family]
        prior.holm(rows)
        for row in rows:
            gap = row["gap"]>=threshold if family==PRIMARY else row["gap"]>threshold
            row["pass"] = bool(gap and row["ci95"][0]>0 and row["adjusted"]<.05)
    gates = dict(accuracy=True,improvements=True,reconstruction=True,parity=True,
                 provenance=True,transport=True,freeze=True)
    for p in panels.values():
        v = p["results"]["residual"]
        gates["accuracy"] &= v["rate"]>=.70 and v["ci95"][0]>.60
        gates["improvements"] &= all(p["comparisons"][name]["pass"] for name in PRIMARY)
        gates["reconstruction"] &= all(v["mse"]<p["results"][name]["mse"] for name in PRIMARY)
        gates["parity"] &= p["precision"]["residual"]["sign_changes"]==0
    additional = {name:all(p["comparisons"][name]["pass"] for p in panels.values()) for name in SECONDARY}
    retention = all(p["comparisons"]["qwen"]["ci95"][0]>-.03 for p in panels.values())
    return dict(gates=gates,transfer=all(gates.values()),qwen_noninferior=retention,superiority=additional)


def assemble():
    opening = b.read("opening")
    rev = opening["commit"]
    locks = b.seals("witness",rev)
    need(locks==opening["locks"] and old.git("merge-base",rev,"HEAD").decode().strip()==rev,"history")
    keys = {k:bytes.fromhex(v) for k,v in opening["keys"].items()}
    x,order = b.source(keys)
    unique = distinct(x)
    data = audit(locks,x,order)
    w = data["witness"]
    inv = np.argsort(order)
    predictions = {**data["receiver"]["predictions"],**w["arms"]}
    vectors = {k:np.broadcast_to(v,(a.N,16))[inv] for k,v in predictions.items()}
    dense = {k:np.asarray(v)[inv] for k,v in w["dense"].items()}
    sub = b.derive(keys)
    panels = {}
    for i,label in enumerate(b.KEYS):
        sl = slice(i*old.N,(i+1)*old.N)
        q = old.questions(sub[label],label)
        panels[label] = evaluate(x[sl],q,{k:v[sl] for k,v in vectors.items()},
                                 {k:v[sl] for k,v in dense.items()},BOOT[i])
    jobs = {k:d["resources"] for k,d in data.items()}
    aggregate = {k:sum(u[k] for u in jobs.values()) for k in ("boots","elapsed","oom","swap")}
    aggregate.update(minimum_available=min(u["minimum_available"] for u in jobs.values()),
                     peak=max(u["peak"] for u in jobs.values()))
    return dict(id=ID,controller=locks["cross_score.py"],commit=rev,locks=locks,panels=panels,
                distinct=unique,jobs=jobs,resources=aggregate,**decide(panels))


def main():
    report = assemble()
    raw = (json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    path = b.LAB/(ID+".json")
    if sys.argv[1:]==["seal"]:
        with path.open("xb") as f:
            f.write(raw)
    else:
        need(len(sys.argv)==1,"usage")
    need(path.read_bytes()==raw,"report")
    print(path.name,sha(raw))
    print({k:report[k] for k in ("gates","transfer","qwen_noninferior","superiority")})
    for k,p in report["panels"].items():
        print(k,{name:round(r["rate"],6) for name,r in p["results"].items()})


if __name__=="__main__":
    main()
