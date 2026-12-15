"""Public custody and result audit. Reading checked-in receipts needs no model or SSH."""
import json

import numpy as np

import panel as p
import secondary
import verify_v15 as v

c=p.c
FROZEN="30b1d80888ff0264685a6d89e9e1644dd00f2a1d"
SEAL="cd9fb73a259aa2d28d01b415c44697e39c6c2c05"
REPLAY="3048d4c515300568d2621c5097ab788df7f2b702"


def load(name):
    return json.loads(p.path(name).read_bytes())


def check_beta(b):
    build=json.loads((p.HERE/"beta_build.json").read_bytes())
    c.need(build["artifacts"]["worker"]==b["worker"] and
           build["builder"]==c.sha((p.HERE/"build_beta.py").read_bytes()),"executable")
    c.need(b["probe"]==c.REF and b["bytes"]==32768 and b["offset"]==10961696+508694656 and
           b["archive"]==load("sender")["archive"] and b["guest"]==load("sender")["guest"],"model")
    c.need([(r["mode"],r["rows"]) for r in b["log"]]==[("holo",44),("inject",332)] and
           all((t["reads"],t["streamed"])==(23464,1537627008) for t in b["log"]),"stream")
    x=c.objects(np.random.default_rng(151557),32)
    g,_,_=p.panel(bytes.fromhex(load("opening")["key"]))
    c.need(c.digest(x)==b["subjects"] and c.digest(c.sensor(x,"A"))==b["inputs"]
           and len(np.unique(np.vstack([x,g,c.training()]),axis=0))==736,"inputs")
    for lane,d in b["controls"].items():
        c.need(d["base"]==d["selected"]==b["beta"] and d["rolled"]==(0 if lane=="None" else 32),"ULP")
    results=b["arms"]
    c.need(set(results)=={"rank6","rank12","rank16","radix","disabled"},"arms")
    for name,a in results.items():
        gate,hidden=a["gate"],a["hidden"]
        for field,target,raw in [("guard","beta",gate),("hidden_guard","hidden",hidden)]:
            guard=a[field]
            c.need(guard["base"]==guard["selected"]==b[target] and guard["draft"]==raw["digest"] and
                   guard["accepted"]==raw["equal_rows"]==32-guard["rolled"],"selection")
            equal=raw["digest"]==b[target]
            c.need(equal==(raw["equal_rows"]==32)==(raw["max_ulp"]==0)==(raw["changed_words"]==0),"equality")
        c.need(a["guarded"]["digest"]==b["hidden"] and a["guarded"]["equal_rows"]==32,"guarded")
        if name!="disabled":
            c.need(a["output"]==a["seed_replay"],"seeds")
        if "rank" in a:
            d=np.asarray(b["spectrum"])
            rank=a["rank"]
            c.need(rank*1040*4==a["factor_bytes"] and abs(a["discarded"]-sum(d[rank:]**2)/sum(d**2))<1e-14,
                   "storage and energy")
        num=max(gate["relative"],hidden["relative"])<1e-4
        exact=num and gate["equal_rows"]==hidden["equal_rows"]==32
        c.need((num,exact,exact and a.get("factor_bytes",32768)<32768)==
               (a["numerical"],a["precise"],a["compact"]),"precision gates")
    c.need(b["checks"]==dict(exact=results["radix"]["precise"],rollback=True,
           compact=any(r["compact"] for r in results.values()),sensitive=results["disabled"]["hidden"]["equal_rows"]==0),
           "verdict")

def audit():
    v.main()
    for x,y in [(v.SEAL,FROZEN),(FROZEN,SEAL),(SEAL,REPLAY),(REPLAY,"HEAD")]:
        v.git("merge-base","--is-ancestor",x,y)
    for name in "BETA.md beta.py build_beta.py beta_io.py beta_build.json radix.py".split():
        v.pinned(FROZEN,p.HERE/name)
    for file in "witness.py replay.py".split():
        v.pinned(REPLAY,p.HERE/file)
    for file in "capture frames bridge neural protocol statistics_j custody entry_local".split():
        v.pinned(v.REG,p.HERE.parent/"jspace"/(file+".py"))
    c.need(not v.git("ls-tree",FROZEN,"--","lab/"+p.path("beta").name),"beta premature")
    for role,rev in [("beta",SEAL),("replay",REPLAY)]:
        v.pinned(rev,p.path(role))
    c.need(c.sha(p.path("source_check").read_bytes())==
           "1b405c285d166cc4c3e5404d868acd119c9224b842f85e7334d5ecbbc4b23ade","source digest")
    for role in ("beta","replay","source_check"):
        val=load(role)
        c.need(val["role"]==role and val["id"]==p.ID and not (val["swap"] or val["oom"]) and
               val["minimum_available"]>6*2**30 and
               val["controller"]==c.sha((p.HERE/(role+".py")).read_bytes()),"controller")
    b=load("beta")
    check_beta(b)
    source=load("source_check")
    c.need(source["packets"]==64 and source["archive"]==b["archive"]
           and source["source"]==c.sha(p.path("beta").read_bytes()) and
           source["derived"]=={k:b[k] for k in ("subjects","inputs","pre","rounded","tensor","beta")},"operands")
    replay=load("replay")["verified"]
    count=rows=0
    for role in ["controls","sender","receiver","beta"]:
        d=load(role)
        receipt=replay[role]
        c.need(receipt["source"]==c.sha(p.path(role).read_bytes()) and
               all(receipt[k]==d[k] for k in ("programs","trace","rows")) and
               d["programs"]==len(d["packets"])==sum(d["opcounts"].values()),"saved replay")
        count+=d["programs"]
        rows+=d["rows"]
    c.need((count,rows)==(300,4931),"coverage")
    print("guest programs",count,"rows",rows,"projection",b["checks"])
    print("same coverage",secondary.evaluate()["donor_at_same_count"])


if __name__=="__main__":
    audit()
