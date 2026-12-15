"""Finite-sample paired item tests. No independence assumption between questions."""
from collections import Counter
import numpy as np

BOOT = 20000


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def exact(d):
    """Upper tail under independent sign exchange within subjects, including equality."""
    scaled = np.rint(4*d).astype(int)
    require(np.array_equal(scaled/4,d),"quarter lattice")
    counts = Counter({0:1})
    for magnitude in abs(scaled):
        new = Counter()
        for k,v in counts.items():
            new[k+int(magnitude)] += v
            new[k-int(magnitude)] += v
        counts = new
    return sum(n for k,n in counts.items() if k>=scaled.sum())/2**len(scaled)


def interval(x):
    if not len(x):
        return None
    rng = np.random.default_rng(126909)
    avg = []
    for _ in range(20):
        avg.append(x[rng.integers(len(x),size=(BOOT//20,len(x)))].mean(1))
    return np.quantile(np.concatenate(avg),[.025,.975]).tolist()


def holm(rows):
    prior = 0.
    for i,name in enumerate(sorted(rows,key=lambda k:rows[k]["p"])):
        r = rows[name]
        prior = max(prior,min(1.,r["p"]*(len(rows)-i)))
        r["adjusted"] = float(prior)
        r["pass"] = bool(r["adjusted"]<=.05 and r["gap"] is not None and r["gap"]>=r["minimum"])


def subject_means(x,mask):
    count = mask.sum(1)
    keep = count>0
    return (x*mask).sum(1)[keep]/count[keep]


def credit(margin,truth):
    require(np.shape(margin)==truth.shape and np.isfinite(margin).all() and
            (abs(truth)==1).all(),"outcomes")
    return .5+.5*np.sign(margin*truth)


def results(truth,arms,retrieval,valid):
    require(truth.shape==(128,2),"panel")
    scores = {k:credit(np.asarray(v),truth) for k,v in arms.items()}
    t = {k:dict(points=float(s.sum()),n=int(s.size),rate=float(s.mean()),
                ties=int((s==.5).sum()),ci=interval(s.mean(1))) for k,s in scores.items()}
    recovery = (scores["B_native"]==0)&(scores["B_weaker"]==1)&(scores["ridge_A"]==1)
    tests = {}

    def contrast(name,a,b,min_gap=.08,mask=None,support=1):
        y = scores[a]
        z = scores[b] if b in scores else np.full_like(y,.5)
        if b not in scores:
            require(b=="half","missing comparison")
        if mask is None:
            mask = np.ones_like(y,dtype=bool)
        dif = subject_means(y-z,mask)
        tests[name] = dict(a=a,b=b,n=len(dif),decisions=int(mask.sum()),minimum=min_gap,
                           gap=float(dif.mean()) if len(dif) else None,ci=interval(dif),
                           p=exact(dif) if len(dif)>=support else 1.,supported=len(dif)>=support)

    contrast("above_half","B_paired32","half",.10)
    contrast("subject","B_paired32","B_shift")
    contrast("pairing","B_paired32","B_wrong")
    contrast("query","B_paired32","B_paired32_cross")
    for k in "BC":
        contrast("shared_"+k,k+"_J",k+"_Jshift")
    contrast("bridge","C_bridge","C_bridge_shift")
    for k in ("shift","wrong"):
        contrast("rescue_"+k,"B_paired32","B_"+k,mask=recovery,support=20)
    holm(tests)
    passes = lambda *names: all(tests[k]["pass"] for k in names)
    transfer = passes("above_half","subject","pairing")
    share = all(t[k+"_J"]["rate"]>=.6 and retrieval[k]["J"]["top1"]>=32 for k in "BC")
    best = max(t[k]["rate"] for k in t if k.startswith(("ridge_","raw_")))
    gates = dict(transfer=transfer,query_increment=passes("query"),
                 private_routing=transfer and passes("query"),
                 common_J=share and passes("shared_B","shared_C"),
                 bridge=t["C_bridge"]["rate"]>=.6 and passes("bridge"),
                 recovery=passes("rescue_shift","rescue_wrong"),
                 exceeds_best_linear=t["B_paired32"]["rate"]>best,
                 transport_numerical=all(v["accepted"] for v in valid.values()))
    n = int(recovery.sum())
    rescue = dict(subjects=int(recovery.any(1).sum()),decisions=n,
                  native_misses=int((scores["B_native"]==0).sum()),
                  cue_rescues=int(((scores["B_native"]==0)&(scores["B_weaker"]==1)).sum()),
                  points={k:float(scores["B_"+k][recovery].sum()) for k in
                          ("paired32","shift","wrong","paired32_cross","self32","decoy")})
    # Report reverse effects too, including corruption among previously correct cases.
    n0 = scores["B_native"]
    s = scores["B_paired32"]
    transition = dict(helped=int(((n0==0)&(s==1)).sum()),hurt=int(((n0==1)&(s==0)).sum()))
    return dict(arms=t,tests=tests,gates=gates,recovery=rescue,transition=transition,
                positives=int((truth>0).sum()),by_axis_count=None)


def identity_test(g,q,margins,permutations=19999):
    """Monte Carlo sharp subject-null, independent of shifted-message comparisons.

    Reassign the complete eight-property subject, holding each receiver's two
    requested axes, decoy and sealed predictions fixed. No axis is re-sampled.
    """
    names = ["B_paired32","B_J","C_J","C_bridge","B_paired32_fixed","B_unpaired"]
    votes = np.column_stack([np.sign(margins[name]).ravel() for name in names])
    rows = np.arange(len(g))
    def totals(indices):
        target = np.sign(g[indices[:,:,None],q[None,:,:]])
        return target.reshape(len(indices),-1) @ votes
    observed = totals(rows[None,:])[0]
    exceed = np.zeros_like(observed)
    rng = np.random.default_rng(935102)
    for i in range(0,permutations,250):
        indices = np.stack([rng.permutation(rows) for _ in range(min(250,permutations-i))])
        exceed += (totals(indices)>=observed).sum(0)
    return {name:dict(exceed=int(h),draws=permutations,p=float((1+h)/(permutations+1)))
            for name,h in zip(names,exceed,strict=True)}


def routing_slices(g,q,margins):
    truth = np.sign(np.take_along_axis(g,q,1))
    out = {}
    for name in ["B_paired32","B_J","C_J","B_self32"]:
        a,b = (credit(np.asarray(margins[name+suffix]),truth) for suffix in ("","_cross"))
        out[name] = {}
        for match in (False,True):
            keep = (truth[:,0]==truth[:,1])==match
            out[name]["same" if match else "opposite"] = dict(
                n=int(keep.sum()),own=float(a[keep].sum()),cross=float(b[keep].sum()),
                both=int(np.all(a[keep]==1,axis=1).sum()))
    return out
