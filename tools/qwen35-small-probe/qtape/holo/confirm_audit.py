"""Final holdout. No labels for test items in either wire. Keep the old splits fixed."""
from contextlib import contextmanager
import gzip
import io
import json
from pathlib import Path
import sys

import numpy as np

import all_contrasts
import confirm
import cross_audit as previous
import image_audit as first
import image_channel as c
import linear_control
import minilm
import uncertainty
import within_digit

DOMAIN = previous.DOMAIN+b"confirm\0"
SPLIT = (512,768,261)


@contextmanager
def final_size():
    # Standalone single-threaded coordinator. Scope the old pure wire helpers
    # to a different number of rows. Nothing in a historical record is edited.
    prior = c.SPLIT
    try:
        c.SPLIT = SPLIT
        yield
    finally:
        c.SPLIT = prior


def design(path, secret):
    old = bytes.fromhex(previous.read(first.artifact("opening"))["seed"])
    later = bytes.fromhex(previous.read(previous.artifact("opening"))["seed"])
    a = first.design(path,old)
    b = previous.design(path,later)
    used = set(map(bytes,np.vstack((a[0],b[0][-128:]))))
    all_rows = np.loadtxt(io.BytesIO(gzip.decompress(Path(path).read_bytes())),delimiter=",",dtype=np.uint8)
    rest = np.stack([row for row in all_rows if bytes(row[:64]) not in used])
    n,l,m = SPLIT
    c.check(len(used)==1536 and len(rest)==m, "exhaustion")
    selected = rest[first.draw(secret,b"selection").permutation(m)]
    order = first.draw(secret,b"present").permutation(m)
    cycle = first.draw(secret,b"cycle").permutation(m)
    second = order.copy()
    second[cycle] = order[np.roll(cycle,1)]
    c.check(np.all(order!=second),"fixed slot")
    return (np.vstack((a[0][:n+l],selected[:,:64])),np.r_[a[1][:n+l],selected[:,64]],
            np.stack([order,second]))


def artifact(tag):
    return first.LAB / (confirm.STUDY+"-"+tag+".json")


def transport(data, sender=None):
    with final_size():
        if sender is None:
            return first.wire(data)
        return previous.wire(data,sender)


def recover(data):
    n,l,m = SPLIT
    a,b = (previous.read(artifact(k)) for k in ("sender","receiver"))
    controller = c.digest(Path(confirm.__file__).read_bytes())
    for role,d,raw in (("sender",a,transport(data)),("receiver",b,transport(data,a))):
        c.check(d["study"]==confirm.STUDY and d["role"]==role and d["encoders"]==confirm.ENCODERS
                and d["controller"]==controller and d["commitment"]==confirm.COMMIT
                and d["minimum_available"]>6 << 30 and d["swap"]==d["oom"]==0
                and c.digest(raw)==d["inputs"],"identity, resource or input")
    c.check(a["inputs"]==confirm.INPUT and [w["observations"] for w in a["workers"]]==[n+m]
            and len(a["boots"])==2*m,"sender accounting")
    for j,row in enumerate(a["boots"]):
        c.check(row["scores"]==16 and row["disabled"]==(j>=m)==(row["mid"]==row["tape"])
                and (j<m or row["profile"]==c.digest(bytes(16*8))),"tape")
    c.check(b["encoder"]==minilm.CHECKPOINT and b["observations"]==[n+l]+([l]+[m]*10)*2
            and b["reference_error"]["maximum"] < 3e-4,"encoder")
    old_a,old_b = (previous.read(previous.artifact(k)) for k in ("sender","receiver"))
    c.check(a["bank"]==old_a["bank"] and b["hidden"]==old_b["hidden"],"frame changed")
    for k in ("native","recovered"):
        c.check(a["channels"][k]["frame"]==old_a["channels"][k]["frame"],"sender calibration")
    c.check(b["conditions"].keys()==old_b["conditions"].keys(),"scope")
    seal = dict(id=confirm.STUDY,commitment=confirm.COMMIT,controller=controller,
                hashes={role:c.digest(artifact(role).read_bytes()) for role in ("sender","receiver")},
                predictions={},order_error=0.)
    table = {}
    for name,entry in b["conditions"].items():
        old = old_b["conditions"][name]
        c.check(all(entry[k]==old[k] for k in ("map_hash","calibration","fit_error","orthogonality"))
                and entry["predictions"].keys()==old["predictions"].keys(),"changed transform")
        scores = {}
        for label,values in entry["predictions"].items():
            x,y = (block[p.argsort()] for block,p in zip(c.finite(values,(2,m,26)),data[2],strict=True))
            err = float(np.max(np.abs(x-y)))
            c.check(err < 1e-5 and np.array_equal(x[:,:10].argmax(1),y[:,:10].argmax(1)), "order")
            if label=="suppressed":
                c.check(np.ptp(x,axis=0).max()<1e-5,"disabled channel")
            scores[label] = x
            seal["order_error"] = max(seal["order_error"],err)
        table[name] = scores
        seal["predictions"][name] = {k:c.bind(v) for k,v in scores.items()}
    return seal,table


def half_step(scores,mean):
    out = np.asarray(scores,float).copy()
    out[:,10:] = (out[:,10:] + mean)/2
    return out


def compare(truth,mean,raw,corrected):
    """All images paired in a bootstrap, never signs as independent samples."""
    base,old,new = [all_contrasts.mse(truth-v) for v in (mean,raw,corrected)]
    rng = np.random.default_rng(672013)
    estimates,gains = [],[]
    m = len(truth)
    for _ in range(40):
        ix = rng.integers(0,m,size=(500,m))
        denom = base[ix].sum(1)
        estimates.extend(1-new[ix].sum(1)/denom)
        gains.extend((old-new)[ix].sum(1)/denom)
    return dict(skill=float(1-new.sum()/base.sum()),
                interval=np.percentile(estimates,[2.5,97.5]).tolist(),
                gain=float((old-new).sum()/base.sum()),
                gain_interval=np.percentile(gains,[2.5,97.5]).tolist())


def summarize(arms,labels,truth,mean,signs,q):
    baseline = all_contrasts.mse(truth-mean).sum()
    private = (((truth-mean)*signs).sum(1)**2).sum()
    summary = {}
    for name,p in arms.items():
        z = p[:,10:]
        hits = int((p[:,:10].argmax(1)==labels).sum())
        err = all_contrasts.errors(z,truth,q)
        selected = (((truth-z)*signs).sum(1)**2).sum()
        summary[name] = dict(hits=hits,skill=float(1-selected/private),
                             exhaustive=float(1-np.trace(err)/baseline))
    return summary


def gates(scores,private,within,paired):
    chosen = scores["aligned"]
    rivals = [v for k,v in scores.items() if k!="aligned"]
    c.check(len(rivals)==4,"negative controls")
    return dict(recognition=bool(chosen["hits"]>=107 and
                chosen["hits"]-max(r["hits"] for r in rivals)>=.20*SPLIT[2]),
                private=bool(chosen["skill"]>=.12 and
                chosen["skill"]-max(r["skill"] for r in rivals)>=.10),
                random_pairing=max(private)<=.005,
                exhaustive=bool(chosen["exhaustive"]>=.12 and
                chosen["exhaustive"]-max(r["exhaustive"] for r in rivals)>=.10
                and paired["interval"][0]>0),
                within_digit=within["reduction"]>=.05 and within["p"]<=.005,
                correction=paired["gain_interval"][0]>0)


def grade(data,key):
    seal,table = recover(data)
    c.check(seal==previous.read(artifact("seal")),"changed predictions")
    x,y,_ = data
    n,l,m = SPLIT
    train = c.targets(x[n:n+l],y[n:n+l])
    mean = train[:,10:].mean(0)
    truth = c.targets(x[-m:],y[-m:])[:,10:]
    labels = y[-m:]
    signs = np.where(first.draw(key,b"contrasts").random((m,16)).argsort(1)<8,1.,-1.)
    q = all_contrasts.masks()
    raw = table["recovered_recovered"].copy()
    raw["shift"] = np.roll(raw["aligned"],1,axis=0)
    corrected = {k:half_step(v,mean) for k,v in raw.items()}
    z = corrected["aligned"][:,10:]
    paired = compare(truth,mean,raw["aligned"][:,10:],z)
    within = within_digit.conditional(all_contrasts.errors(z,truth,q),labels)
    before = summarize(raw,labels,truth,mean,signs,q)
    after = summarize(corrected,labels,truth,mean,signs,q)
    c.check(abs(after["aligned"]["exhaustive"]-paired["skill"]) < 1e-10,"paired denominator")
    pred = {k:v["aligned"] for k,v in table.items()}
    sender = previous.read(artifact("sender"))["channels"]["recovered"]
    with final_size():
        ref,hits = linear_control.evaluate(corrected,data,key)
        pred["linear_linear"] = linear_control.solve(data,None)["aligned"]
        pred["sender_linear"] = linear_control.solve(data,sender)["aligned"]
    for name,row in ref["arms"].items():
        c.check(after[name]["hits"]==row["hits"] and abs(after[name]["skill"]-row["skill"])<1e-10,
                "independent private check")
    coords = c.sensor(x[:n],x)
    pcs = coords @ c.principal(coords[:n],8).T
    pred["pixels"] = c.knn(pcs[n:n+l],pcs[-m:],train)
    original = summarize(pred,labels,truth,mean,signs,q)
    fixed = summarize({k:half_step(v,mean) for k,v in pred.items()},labels,truth,mean,signs,q)
    c.check(original["recovered_recovered"]==before["aligned"]
            and fixed["recovered_recovered"]==after["aligned"],"comparison")
    decision = gates(after,ref["permutation"],within,paired)
    return dict(raw=before,corrected=after,exhaustive_comparison=paired,
                recognition_interval=uncertainty.exact_interval(after["aligned"]["hits"],m),
                within_digit=within,permutation=ref["permutation"],criteria=decision,
                comparisons=dict(raw=original,corrected=fixed),
                discordance={k:uncertainty.discordance(hits,v[:,:10].argmax(1)==labels) for k,v in pred.items()},
                passed=all(decision.values()))


def main(argv):
    op,path,*args = argv
    key = bytes.fromhex(previous.read(artifact("opening"))["seed"]) if op=="verify" else Path(args[0]).read_bytes()
    c.check(len(key)==32 and c.digest(DOMAIN+key)==confirm.COMMIT,"seed")
    data = design(path,key)
    if op=="receiver":
        raw = transport(data,previous.read(artifact("sender")))
        with Path(args[1]).open("xb") as f:
            f.write(raw)
        return dict(request=c.digest(raw),extent=len(raw))
    if op=="seal":
        return recover(data)[0]
    if op in ("open","verify"):
        result = grade(data,key)
        if op=="verify":
            c.check(result==previous.read(artifact("opening"))["result"],"published grade")
            return result
        return dict(seed=key.hex(),result=result)
    raise ValueError(op)


if __name__=="__main__":
    print(json.dumps(main(sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
