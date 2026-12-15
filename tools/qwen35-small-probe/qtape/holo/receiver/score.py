"""Open the frozen study. All inference ends before question generation."""
import json
import re
import sys

import numpy as np

import blind as b
import emitter as e
import trial
from blind import LAB, ID, N, need, sha

ARMS = ("residual","linear","original")
FAMILIES = ("axis","pair","direction","full")
REPS = 30000
BLOCK = 8


def exact(delta):
    """One-sided sign exchange of entire eight-object groups on the half-credit lattice."""
    v = np.asarray(delta)
    need(v.ndim==1 and np.array_equal(v,v.astype(int)),"lattice")
    counts = {0:1}
    for x in abs(v.astype(int)).tolist():
        more = {}
        for t,n in counts.items():
            for u in (t+x,t-x):
                more[u] = more.get(u,0)+n
        counts = more
    return sum(n for k,n in counts.items() if k>=int(v.sum()))/2**len(v)


def holm(items):
    high = 0.
    for i,row in enumerate(sorted(items,key=lambda x:x["p"])):
        high = min(1.,max(high,(len(items)-i)*row["p"]))
        row["adjusted"] = high


def intervals(values,resamples):
    means = np.asarray(values)[resamples].mean(1)
    return np.quantile(means,[.025,.975]).tolist()


def score(pred,q,x):
    need(pred.shape==x.shape==(N,16) and q.shape==(N,32,16) and np.isfinite(pred).all(),"panel")
    truth = np.sum(q*x[:,None,:],axis=2)
    need(np.isfinite(truth).all() and (truth!=0).all(),"query")
    margin = np.sum(q*pred[:,None,:],axis=2)
    return (1.+np.sign(truth)*np.sign(margin))*.5,margin


def describe(credit,pred,x,boots):
    prim = credit[:,:24]
    grouped = prim.reshape(N//BLOCK,-1).mean(1)
    return dict(rate=float(prim.mean()),points=float(prim.sum()),ties=int((prim==.5).sum()),
                n=prim.size,ci95=intervals(grouped,boots),
                by_family={k:float(credit[:,i*8:i*8+8].mean()) for i,k in enumerate(FAMILIES)},
                mse=float(np.mean((pred-x)**2)),signal_mse=float(np.mean((pred[:,:8]-x[:,:8])**2)),
                cosine=float(np.mean((x*pred).sum(1)/np.maximum(1e-30,np.linalg.norm(pred,axis=1)))))


def contrast(a,c,boots):
    v = a[:,:24]-c[:,:24]
    block = v.reshape(N//BLOCK,-1)
    delta = block.mean(1)
    return dict(gap=float(v.mean()),ci95=intervals(delta,boots),p=exact(2*block.sum(1)),
                groups_positive=int((delta>0).sum()),groups_negative=int((delta<0).sum()),
                wins=int((v>0).sum()),losses=int((v<0).sum()),unchanged=int((v==0).sum()),
                by_family={k:float((a-c)[:,i*8:i*8+8].mean()) for i,k in enumerate(FAMILIES)})


def evaluate(x,q,output,dense,seed):
    count = N//BLOCK
    boots = np.random.default_rng(seed).integers(count,size=(REPS,count))
    predictions = dict(output,shuffled=np.roll(output["residual"],BLOCK,axis=0))
    stats,credits,parity = {},{},{}
    for name,pred in predictions.items():
        credit,margin = score(pred,q,x)
        credits[name] = credit
        stats[name] = describe(credit,pred,x,boots)
        if name in ARMS:
            other,ref = score(dense[name],q,x)
            mismatch = np.sign(margin)!=np.sign(ref)
            parity[name] = dict(sign_changes=int(mismatch.sum()),out_of=margin.size,
                                maximum=float(abs(margin-ref).max()),minimum_live=float(abs(margin).min()),
                                dense_rate=float(other[:,:24].mean()),
                                flips=np.argwhere(mismatch).tolist())
    comparisons = {k:contrast(credits["residual"],credits[k],boots) for k in ARMS[1:]}
    return dict(results=stats,precision=parity,comparisons=comparisons,questions=sha(q.tobytes()),
                source=sha(x.tobytes()),groups=count)


def audit(locks,x,order):
    data = {k:b.read(k) for k in b.ROLES}
    a,f,s,r,w = data.values()
    for label,rec in data.items():
        u = rec["resources"]
        need(u["oom"]==u["swap"]==0 and u["peak"]<u["high_bytes"]==6<<30 and
             u["max_bytes"]==8<<30 and u["minimum_available"]>6<<30,"resources "+label)
    need(a["train"]==8192 and a["validation"]==1024 and a["capture"]["references"]==576 and
         a["capture"]["worker"]==e.CUT and a["capture"]["late"]==2 and
         a["source"]==sha(e.anchors().tobytes()) and a["error"]["max"]<2e-5,"public")
    v = f["validation"]
    need(v["alpha"]==(.0,.00001,.0001,.001,.01,.1,1.)[np.argmin([p["mse"] for p in v["grid"]])]
         and v["epoch"]==min(v["path"],key=lambda row:row["mse"])["epoch"],"selection")
    prior = json.loads((LAB/"neo-guarded-j-20261215-calibration.json").read_bytes())
    need(f["arrays"]["original"]==prior["arrays"]["direct"],"original map")
    for rec in (a,f,s,r):
        need(rec["calibration"]==e.CAL and rec["runtime"]==e.RUNTIME,"fixed frame")
    need(sha((LAB/"neo-guarded-j-20261215-calibration.json").read_bytes())==e.CAL,"prior")
    need(s["capture"]["worker"]==e.CUT and s["capture"]["references"]==16 and
         s["capture"]["late"]==2 and s["capture"]["archive"]==a["capture"]["archive"] and
         s["registry"]==r["registry"] and s["error"]["max"]<2e-5,"sender")
    need(sha(b.wire(x,order))==r["wire"]==r["received"]==r["repaired"] and
         r["clean_rollbacks"]==0 and r["fault_rollbacks"]==2*N,"receiver")
    need(w["integer"]==trial.WITNESS and max(w["independent_max"].values())<1e-11 and
         w["order"]==sha(order.astype("<i8").tobytes()),"independent")
    for key,d,op,nrows,programs in (("sender",s,"57",6*N,384),("receiver",r,"55",4*N,128)):
        t = d["tape"]
        y = w["transport"][key]
        need(y["programs"]==t["programs"]==len(t["packets"])==t["opcounts"][op]==programs and
             y["rows"]==t["rows"]==nrows and d["resources"]["boots"]==programs+2 and
             d["guest"]==t["guest"]==prior["guest"] and d["fit"]==locks["fit"],"transport")
    for k in ("capture","fit","witness"):
        need(data[k]["resources"]["boots"]==0,"unexpected boot")
    return data


def distinct(x):
    # Compare with the previous two exposed panels and every public training vector.
    sys.path.insert(0,str(b.HERE.parent/"guarded"))
    try:
        import panels
    finally:
        sys.path.pop(0)
    keys = json.loads((LAB/(panels.ID+"-opening.json")).read_bytes())["keys"]
    prior = [panels.panel(bytes.fromhex(k),label)[0] for label,k in keys.items()]
    rng = np.random.default_rng(420091)
    signal = rng.uniform(.75,1.25,(576,8))*rng.choice([-1.,1.],(576,8))*np.linspace(1.3,.75,8)
    original = np.column_stack([signal,rng.normal(0,.20,(576,8))])
    original /= np.linalg.norm(original,axis=1,keepdims=True)
    cal = np.vstack([original,e.anchors(),*prior])
    overlap = len(set(map(tuple,x)) & set(map(tuple,cal)))
    need(not overlap and len(np.unique(x,axis=0))==len(x),"overlap")
    return dict(prior_rows=len(cal),duplicates=overlap)


def assemble():
    opening = json.loads((LAB/(ID+"-opening.json")).read_bytes())
    rev = opening["commit"]
    need(re.fullmatch(r"[0-9a-f]{40}",rev) and b.git("merge-base",rev,"HEAD").decode().strip()==rev,
         "prediction ancestor")
    locks = b.seals("witness",rev)
    need(locks==opening["locks"],"prediction locks")
    keys = {k:bytes.fromhex(v) for k,v in opening["keys"].items()}
    x,order = b.material(keys)
    unique = distinct(x)
    data = audit(locks,x,order)
    inv = np.argsort(order)
    outputs = {k:np.broadcast_to(np.asarray(v,float),(2*N,16))[inv]
               for k,v in data["receiver"]["predictions"].items()}
    dense = {k:np.asarray(v,float)[inv] for k,v in data["witness"]["dense"].items()}
    need(set(dense)==set(ARMS),"reference inventory")
    panels = {}
    for i,k in enumerate(b.KEYS):
        sl = slice(i*N,(i+1)*N)
        q = b.questions(keys[k],k)
        panels[k] = evaluate(x[sl],q,{a:t[sl] for a,t in outputs.items()},
                             {a:t[sl] for a,t in dense.items()},4093+i)
    contrasts = [row for p in panels.values() for row in p["comparisons"].values()]
    holm(contrasts)
    for row in contrasts:
        row["pass"] = bool(row["gap"]>=.01 and row["adjusted"]<.05 and row["ci95"][0]>0.)
    gates = dict(accuracy=all(row["pass"] for row in contrasts),
                 controls=all(max(d["results"][k]["rate"] for k in ("shuffled","null","rotated"))<.60
                              and d["results"]["residual"]["rate"]>.60 for d in panels.values()),
                 reconstruction=all(d["results"]["residual"]["mse"]<d["results"][k]["mse"]
                                    for d in panels.values() for k in ARMS[1:]),
                 parity=all(d["precision"][k]["sign_changes"]==0 for d in panels.values() for k in ARMS),
                 transport=True, provenance=True)
    summary = {k:d["resources"] for k,d in data.items()}
    resources = {k:sum(a[k] for a in summary.values()) for k in ("boots","elapsed","oom","swap")}
    resources.update(minimum_available=min(a["minimum_available"] for a in summary.values()),
                     peak=max(a["peak"] for a in summary.values()))
    return dict(id=ID,controller=locks["score.py"],locks=locks,commit=rev,distinct=unique,panels=panels,
                gates=gates,passed=all(gates.values()),jobs=summary,resources=resources)


def main():
    record = assemble()
    path = LAB/(ID+".json")
    raw = (json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    if sys.argv[1:]==["seal"]:
        with path.open("xb") as f:
            f.write(raw)
    else:
        need(len(sys.argv)==1,"usage")
    need(path.read_bytes()==raw,"report")
    print(path.name,sha(raw),record["gates"])
    for label,d in record["panels"].items():
        print(label,{k:round(v["rate"],6) for k,v in d["results"].items()})
        for k,v in d["comparisons"].items():
            print("vs",k,"gap",v["gap"],"95%",v["ci95"],"Holm",v["adjusted"],"pass",v["pass"])


if __name__=="__main__":
    main()
