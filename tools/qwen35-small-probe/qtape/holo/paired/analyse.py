"""Score the two-world blind transfer. No CatCAS service or model required."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import custody as c
from custody import check, paired, sha
import compact


def equal(x,y):
    return np.array_equal(x,y)


def physical(rows, labels, taps, terminal, trace):
    t={k:z.reshape((32,6,3)+z.shape[1:]) for k,z in taps.items()}
    target, ideal, raw, isolated = c.legacy.intent(rows,labels)
    # Include the presentation-permuted table in all admission checks.
    perm = np.stack([np.argsort(z[3])[np.stack([z[4],8+z[4],16+z[4]])] for z in labels])
    routes = np.concatenate((ideal,perm[:,None]),axis=1)
    released=t["status"]==0
    wrong=np.argwhere(released & (t["choice"]!=routes))
    ok=released[:,:,2]
    x=t["reply"]
    prefix=all(equal(t[tag][:,a,:n],t[tag][:,b,:n]) for tag in ("status","reply")
               for a,b,n in ((0,1,1),(1,2,2),(2,3,2)))
    j=terminal.reshape(32,6,8,32)
    presentation=equal(j[:,0],j[:,5]) and all(equal(t[tag][:,0],t[tag][:,5]) for tag in ("status","reply"))
    exact=equal(x[:,:4,2][ok[:,:4]],np.rint(target[:,:4][ok[:,:4]]*2**24))
    # Offline compact controls get identical observations and edits. They cannot see a target.
    enc=dict(zip(map(bytes,trace["x"]), c.cw.key(trace["j"]), strict=True))
    lru=np.zeros(5,int)
    q14_wrong=0
    q14_paths=np.zeros(5,int)
    for n,(k,q,_,tables,*_) in enumerate(rows):
        alt, misses=compact.execute(k,q,tables,lambda a:enc[a.tobytes()])
        lru+=misses
        for key,v in alt.items():
            check(equal(v,t[key][n,:5]), "ordinary LRU parity "+key)
        base,_=compact.execute(k,q,tables)
        enabled=base["status"]==0
        q14_paths+=enabled[:,2].sum(1)
        q14_wrong+=int(((base["choice"]!=ideal[n]) & enabled).sum())
    lookups=np.array([i.bit_count() for i in range(256)])[t["need"]]
    calls=lookups.sum((0,2))
    active=(t["status"]!=5).sum((0,2,3))
    check(len(trace["back"])==1024+int(calls.sum())+int(ok.sum()),"all steps")
    changes={str(b): (x[:,b]!=x[:,b-1]).any(-1).sum((0,2)).tolist() for b in range(1,5)}
    result=dict(gates=dict(prefix=prefix,presentation=presentation,correct_admissions=not len(wrong),
                           exact_completed=exact),wrong=wrong.tolist(),admitted=int(released.sum()),
                counts=np.bincount(t["status"].ravel(),minlength=6).tolist(),
                completed=ok.sum((0,2)).tolist(),changed=changes,words=x.size,
                calls=dict(reference=8,enroll=1024,query=calls.tolist(),saved=(active-calls).tolist(),
                           terminal=int(ok.sum()),actual=len(trace["back"])+8,distinct=len(trace["x"])),
                compact=dict(lru_queries=lru.tolist(),lru_matched_words=int(x[:,:5].size),
                             witness_only_complete=q14_paths.tolist(),witness_only_wrong=q14_wrong))
    return result,target,raw,isolated


def score(target,raw,isolated,q,ok,order,outputs):
    """Unshuffle after opening. Zero a refusal even when a frozen head has an intercept."""
    def unpack(role,k):
        a=outputs[role][k]
        ix=order[role][:len(a)]
        check(equal(np.sort(ix),np.arange(len(a))), "permutation")
        return a[np.argsort(ix)]
    def crossed(a):
        return np.einsum("siwd,sipd->siwp",a,q)
    def restore(scores, valid):
        return np.where(valid[...,None],scores,0.)
    def table(x):
        return x[:,:2].transpose(0,2,1,3)
    truth=crossed(table(target))
    full=np.ones_like(ok)
    mask=np.roll(ok,-1,axis=1)
    shape=paired.SHAPE
    live, wrong, changed=unpack("neural","score").reshape((3,)+shape)
    cut=unpack("neural","cut").reshape(shape)
    fingerprints=unpack("neural","sealed").reshape(shape+(32,))
    check(equal(fingerprints[:,:,0],fingerprints[:,:,1]) and equal(cut[:,:,0],cut[:,:,1]),
          "edge cut query drift")
    states=unpack("neural","states")[:1024].reshape(shape+(32,))
    live,wrong,changed,cut=restore(live,ok),restore(wrong,mask),restore(changed,ok),restore(cut,ok)
    main=paired.evaluate(truth,ok,live,cut,wrong,mask,changed)
    results={}
    def baseline(name,values,valid):
        m=paired.endpoint(restore(values,valid),truth,valid)
        results[name]=paired.report(m)
        return m
    baseline("cut",cut,ok)
    baseline("next_message",wrong,mask)
    baseline("next_query",changed,ok)
    baseline("camera",unpack("camera","score").reshape(shape),ok)
    for head in ("residual","linear"):
        baseline(head,crossed(unpack("direct",head).reshape(32,8,2,16)),ok)
    baseline("compact",crossed(table(raw)),full)
    # Additional diagnostics. G disabled replaces B, with truth fixed to the original pair.
    baseline("compact_disable_G",crossed(raw[:,[0,4]].transpose(0,2,1,3)),full)
    partial={}
    for i,name in enumerate(("F","G","H","FG","FH","GH")):
        y=np.einsum("sid,sipd->sip",isolated[:,i],q)
        partial[name]=paired.stats(paired.compare(y,truth[:,:,0]))
    both=ok.all(2)
    delta=paired.mixed(live)
    return dict(decision=main,controls=results,partial_base=partial,
                actual_pairs=int(both.sum()),distinct_query_states=int(((states[:,:,0]!=states[:,:,1]).any(-1)
                    & both[...,None]).sum()),edge_cut_identical=int(cut[:,:,0].size),
                mixed_abs_quantiles=np.quantile(abs(delta[both]),[0,.1,.5,.9,1]).tolist() if both.any() else [],
                truth_digest=sha(truth.tobytes()))


def analyse(exe=None):
    opened=c.read("opening.json")
    roles=c.verify(opened["seal"])
    design,wire=c.read("design.json"),c.read("wire.json")
    scene,probe=[bytes.fromhex(opened[k]) for k in ("scene","probe")]
    source,labels=c.scenes(scene)
    check(c.plan(design["code"],scene,probe,source,c.data(c.path("owners.bin")))==design and
          opened["wire"]==sha(c.data(c.path("wire.json"))),"committed keys")
    r,taps,terminal,trace,traffic=c.live(source,exe)
    packets,order,q,ok=c.arrange(taps,terminal,probe)
    check(wire==c.packet(wire["live_seal"],packets),"reconstructed wire")
    measured,target,raw,isolated=physical(c.p.split(source),labels,taps,terminal,trace)
    scores=score(target,raw,isolated,q,ok,order,{k:z[1] for k,z in roles.items()})
    errors={k:v[0]["errors"] for k,v in roles.items()}
    decision=scores["decision"]
    numeric=all(all(0<=a<tol for a,tol in zip(errors[k],[1.e-8,1.e-9,1.e-9,1.e-8],strict=True))
                for k in ("neural","camera"))
    gates=dict(**measured["gates"],fp64=numeric,independent_wire=True,owner_returns=True,
               cut_invariant=True,mixed=decision["primary"])
    return dict(id=c.NAME,seal=opened["seal"],verdict="accept" if all(gates.values()) else "reject",
                gates=gates,absolute_criterion=decision["absolute_criterion"],sensor=measured,**scores,
                serial=traffic,loans=int(sum(v["receipt"]["loans"] for v in r["events"])),
                errors=errors,roles={k:v["resources"] for k,v in
                    dict(live=r,**{k:y[0] for k,y in roles.items()}).items()})


if __name__=="__main__":
    result=analyse(sys.argv[1] if len(sys.argv)==2 else None)
    if c.path("results.json").exists():
        check(result==c.read("results.json"),"result drift")
    else:
        check(len(sys.argv)==2,"first score must include sanitized replay")
        c.save("results.json",result)
    print(result["verdict"], result["gates"], "absolute", result["absolute_criterion"])
    print(result["decision"]["base"])
