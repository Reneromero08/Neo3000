"""Joint scientific verdicts. Keep failures in all denominators, even after refusal."""
import math
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import seal166 as ev
import checkwire
from seal166 import p,d,check,sha
import evaluate as classic

N=32
INDEX=np.random.default_rng(166016).integers(N,size=(50000,N))
NAMES=("base","middle","late","order","disabled")


def stats(x):
    check(x.shape==(N,8) and np.isfinite(x).all(),"independent scenes")
    means=x.mean(1)
    lo,hi=np.quantile(means[INDEX].mean(1),[.025,.975])
    return dict(total=x.size,points=float(x.sum()),mean=float(means.mean()),ci95=[float(lo),float(hi)])


def pair(y,z,delta,allow_y,allow_z):
    a=classic.vote(y,delta)*allow_y
    b=classic.vote(z,-delta)*allow_z
    win=(a==1)&(b==1)
    pos=int((win.sum(1)>4).sum())
    neg=int((win.sum(1)<4).sum())
    n=pos+neg
    pv=sum(math.comb(n,k) for k in range(pos,n+1))/2**n
    joint=stats(win)
    return dict(first=stats(a),second=stats(b),both=joint,positive=pos,negative=neg,tied=N-n,p=pv,
                pass_threshold=bool(joint["mean"]>=.75 and joint["ci95"][0]>.50 and pv<.025))


def ordered(x):
    """Loans alternate fresh-first and reuse-first. Normalize only for scoring."""
    x=x.reshape((32,12)+x.shape[1:]).copy()
    x[1::2,:10]=x[1::2,[5,6,7,8,9,0,1,2,3,4]]
    return x


def trials(taps):
    return {key:ordered(z.reshape((384,3)+z.shape[1:])) for key,z in taps.items()}


def intent(rows,labels):
    values=[]
    paths=[]
    direct=[]
    isolated=[]
    for (k,q,perm,v,ks,qs,vs),(end,action,physical,other,query,new) in zip(rows,labels,strict=True):
        check(np.array_equal(physical[perm],other),"presentation")
        for l,r,part in [(0,1,1),(1,2,2)]:
            check(np.array_equal((v[l]!=v[r]).any(1),physical//8==part) and
                  np.array_equal(v[l,:,16:],v[r,:,16:]),"only the targeted relation changed")
        check(np.array_equal(v[2,:,:16],v[3,:,:16]) and
              np.array_equal((v[2]!=v[3]).any(1),physical<16),"only the actions changed")
        target=[]
        route=[]
        controls=[]
        for mode in range(5):
            images=new if mode in (2,3) else end
            mid=query^(mode in (1,2,3))
            target.append(np.stack([classic.target(images[j],action[i]^(mode==3))
                                    for i,j in zip(query,mid,strict=True)]))
            last=np.full(8,24) if mode==4 else 16+mid
            route.append(np.argsort(physical)[np.stack([query,8+query,last])])
            keys,records=classic.compact(k,v[mode])
            controls.append(classic.raw_path(keys,q,records))
        for a,b in [(0,1),(1,2),(2,3)]:
            check(np.all(np.linalg.norm(target[a]-target[b],axis=1)>1.e-8),"distinct alternatives")
        isolated.append([classic.raw_path(k,q,v[0],np.isin(physical//8,keep)) for keep in
                         [(0,),(1,),(2,),(0,1),(0,2),(1,2)]])
        values.append(target)
        paths.append(route)
        direct.append(controls)
    return (np.array(values),np.array(paths),np.ldexp(np.array(direct).astype(float),-24),
            np.ldexp(np.array(isolated).astype(float),-24))


def decisions(y,targets,ok):
    def contrast(i,j):
        return pair(y[:,i],y[:,j],targets[:,i]-targets[:,j],ok[:,i],ok[:,j])
    return dict(middle=contrast(0,1),late=contrast(1,2),order=contrast(2,3),
                disabled=stats(classic.vote(y[:,4],targets[:,0]-targets[:,1])*ok[:,4]))


def probes(labels,t):
    status=t["status"][:,11]
    expected=[]
    targets=[]
    observed=[]
    twin=[]
    for i,(_,_,layout,_,order,_) in enumerate(labels):
        exp=np.zeros((3,8),dtype="u1")
        for hop in range(3):
            for start,flag in ((0,2),(3,1)):
                exp[hop,hop+start]=flag
                exp[hop+1:,hop+start]=5
        expected.append(exp[:,order])
        pair=np.argsort(order)[6:]
        chosen=t["choice"][i,11,0,pair]
        passed=status[i,0,pair]==0
        targets.append(bool(passed[0] and layout[chosen[0]]==7))
        observed.append(bool(passed[1] and layout[chosen[1]]==7))
        twin.append(all(np.array_equal(t[key][i,11,:,pair[0]],t[key][i,11,:,pair[1]])
                        for key in ("choice","reply","status","proposal")))
    expected=np.stack(expected)
    idx=expected>0
    stops=idx & (expected!=5)
    counts={}
    for name,code in [("overlap",2),("empty",1)]:
        counts[name]=[int(((expected[:,j]==code)&(status[:,j]==code)).sum()) for j in range(3)]
    counts.update(ontime=int((expected[stops]==status[stops]).sum()),scheduled=int(stops.sum()),
                  alias_indistinguishable=sum(twin),false_source_accepted=sum(targets),
                  genuine_accepted=sum(observed),matched_lanes=int((status==expected).all(1).sum()))
    # An alias can be refused with its twin. It is not an in-envelope failure.
    # Include the required prefix before a targeted refusal.
    targeted=idx.any(1)
    counts["passed"]=bool(np.all(((status==expected).all(1)) | ~targeted) and all(twin))
    return counts


def work(t,ok,steps):
    needs=np.array([i.bit_count() for i in range(256)])[t["need"]]
    active=(t["status"]!=5).sum(-1)
    hits=active-needs
    check((hits>=0).all() and not hits[:,:5].any() and not hits[:,10:].any(),"cache requests")
    check(steps==8+32*64+int(needs.sum())+int(ok.sum()),"all model calls charged")
    arms={}
    for s,name in ((0,"fresh"),(5,"reuse")):
        calls=needs[:,s:s+5].sum((0,2))
        terminal=ok[:,s:s+5].sum((0,2))
        arms[name]=dict(queries=calls.tolist(),terminal=terminal.tolist(),enroll=1024,
                        hits=hits[:,s:s+5].sum((0,2)).tolist(),
                        cumulative=(1024+np.cumsum(calls+terminal)).tolist())
    a=np.array(arms["fresh"]["cumulative"])
    b=np.array(arms["reuse"]["cumulative"])
    fraction=1-b/a
    per_scene=(needs[:,:5].sum((1,2))-needs[:,5:10].sum((1,2)))
    denom=32+needs[:,:5].sum((1,2))+ok[:,:5].sum((1,2))
    paired=np.quantile(per_scene[INDEX].sum(1)/denom[INDEX].sum(1),[.025,.975])
    arms.update(fraction_saved=fraction.tolist(),saved=int(a[-1]-b[-1]),ci95=paired.tolist(),
                charged_total=steps,bookend=8,physical_enroll=2048,
                all_query_calls=int(needs.sum()),all_terminal_calls=int(ok.sum()),
                accepted_reads=int((t["status"]==0).sum()),cache_lookups=int(active[:,5:10].sum()))
    return arms


def assess(rows,labels,rec,banks,taps,traffic):
    t=trials(taps)
    target,ideal,raw,isolated=intent(rows,labels)
    ok=t["status"][:,:,2]==0
    changed={}
    match=all(np.array_equal(t[k][:,:5],t[k][:,5:10]) for k in ("choice","status","reply"))
    psame=all(np.array_equal(t[k][:,0],t[k][:,10]) for k in ("status","reply"))
    for a,b,name in ((0,1,"middle"),(1,2,"late"),(2,3,"order")):
        changed[name]=(t["reply"][:,a]!=t["reply"][:,b]).any(-1).sum((0,2)).tolist()
    prefix=all(np.array_equal(t[k][:,a,:n],t[k][:,b,:n]) for k in ("status","reply")
               for a,b,n in [(0,1,1),(1,2,2),(2,3,2)])
    intended=np.concatenate((ideal,ideal,np.stack([np.argsort(label[3])[np.stack(
        [label[4],8+label[4],16+label[4]])] for label in labels])[:,None]),axis=1)
    check(intended.shape==(32,11,3,8),"plan")
    admitted=t["status"][:,:11]==0
    bad=(t["choice"][:,:11]!=intended)&admitted
    mismatches=np.argwhere(bad).tolist()
    exact=(t["reply"][:,:4,2]==np.rint(target[:,:4]*2**24)).all(-1)
    outputs={}
    order=np.argsort(banks["order"]["order"])
    for name,y in banks["outputs"].items():
        pred=y[order]
        z=ordered(pred[:-1].reshape(384,8,16))
        match=bool(match and np.array_equal(z[:,:5],z[:,5:10]))
        psame=bool(psame and np.array_equal(z[:,0],z[:,10]))
        outputs[name]=decisions(z[:,5:10],target,ok[:,5:10])
        outputs[name]["fresh"]=decisions(z[:,:5],target,ok[:,:5])
        outputs[name]["constant"]=stats(classic.vote(np.broadcast_to(pred[-1],target[:,0].shape),
                                                     target[:,0]-target[:,1]))
    compact=decisions(raw,target,np.ones_like(ok[:,:5]))
    compact["restricted"]={name:stats(classic.vote(isolated[:,i],target[:,0]-target[:,1]))
                           for i,name in enumerate(("F","G","H","FG","FH","GH"))}
    checks=probes(labels,t)
    calls=work(t,ok,rec["chain"]["io"][0]["steps"])
    coverage={k:stats(ok[:,i+5]) for i,k in enumerate(NAMES)}
    released=(t["status"][:,:5]==0)
    fresh_hits=(t["need"][:,5:10,:,None] & (1<<np.arange(8)))==0
    hit_release=fresh_hits & (t["status"][:,5:10]==0)
    moved=(t["reply"][:,6:10]!=t["reply"][:,5:9]).any(-1)
    hit_changes=int((hit_release[:,1:] & moved).sum())
    consulted_but_changed=int((hit_release[:,1:] & moved & released[:,0:4]).sum())
    # A stale replay of the preceding value must fail whenever this count is positive.
    calls.update(hits_followed_by_changed_reply=hit_changes,
                 changed_among_consecutive_admissions=consulted_but_changed,
                 hit_changes_by_table=(hit_release[:,1:] & moved).sum((0,2,3)).tolist())
    primary=outputs["residual"]
    gate=dict(word_and_status_parity=bool(match),physical_presentation=bool(psame),prefix=bool(prefix),
              admitted_route_accuracy=not mismatches,admitted_Q24=bool(exact[ok[:,:4]].all()),
              stress=checks["passed"],base=coverage["base"]["mean"]>=.90,
              middle=primary["middle"]["pass_threshold"],order=primary["order"]["pass_threshold"],
              disabled=primary["disabled"]["mean"]<=.60,work=calls["fraction_saved"][-1]>=.25)
    return dict(id=p.ID,verdict="accept" if all(gate.values()) else "reject",gates=gate,
                coverage=coverage,comparisons=outputs,raw=compact,stress=checks,work=calls,changes=changed,
                witness_mismatches=mismatches,ordinary_admissions=int(admitted.sum()),
                main_reuse_statuses=np.bincount(t["status"][:,5:10].ravel(),minlength=6).tolist(),
                matched_words=int(t["reply"][:,:5].size),wire_words=int(t["reply"].size),
                loans=sum(z["receipt"]["loans"] for z in rec["chain"]["events"]),
                traffic=traffic,resources={k:r["resources"] for k,r in rec.items()})


def replay(exe=None):
    opened=ev.read(d.file("opening.json"))
    ev.seal(opened["seal"])
    rec,banks,pads=ev.verify()
    key=bytes.fromhex(opened["key"])
    data,labels=d.sample(key)
    check(d.design(key,data,pads)==ev.read(d.file("design.json")) and
          sha(d.file("design.json").read_bytes())==opened["design"],"design")
    taps,traffic=checkwire.replay(data,rec,banks,pads,exe)
    return dict(seal=opened["seal"],**assess(p.split(data),labels,rec,banks,taps,traffic))


if __name__=="__main__":
    result=replay(sys.argv[1] if len(sys.argv)>1 else None)
    dest=d.file("results.json")
    if dest.exists():
        check(ev.read(dest)==result,"changed diagnosis")
    else:
        check(len(sys.argv)==2,"sanitizer required for first score")
        d.store(dest,result)
    print(result["verdict"],result["gates"])
    print(result["work"])
