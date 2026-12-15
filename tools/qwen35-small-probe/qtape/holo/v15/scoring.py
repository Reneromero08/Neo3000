"""Clustered one-sided exchange tests and descriptive selective prediction."""
import numpy as np
import panel as p
import statistics_j as st
import bridge


def metric(y,g):
    return dict(correct=float(y.sum()),n=int(y.size),rate=float(y.mean()),
                interval=st.interval(y.mean(1)),ties=int((y==.5).sum()),
                per_axis=np.bincount(g.ravel(),weights=y.ravel(),minlength=8).tolist())


def selective(margin,truth):
    active=margin!=0
    ok=margin*truth>0
    fail=margin*truth<0
    n=int(active.sum())
    return dict(issued=n,correct=int(ok.sum()),errors=int(fail.sum()),coverage=n/truth.size,
                precision=float(ok.sum()/n) if n else None,yield_rate=float(ok.mean()),
                both_correct=int(ok.all(1).sum()),abstentions=int((~active).sum()))


def score(r,truth,q,raw):
    table,tests,precise={},{},{}
    for k in "BC":
        margins={name:np.asarray(z) for name,z in r["arms"][k].items()}
        credits={j:st.credit(v,truth) for j,v in margins.items()}
        for j,y in credits.items():
            table[k+"_"+j]=metric(y,q)
        live=credits["live"]
        err=r["details"][k]["error"]
        agree=int((np.sign(margins["live"])==np.sign(margins["dense"])).sum())
        precise[k]=dict(sign_agreement=agree,passed=agree>=.99*truth.size and err["max"]<2e-5
                        and err["relative"]<1e-4)
        for control in ("half","shift","disabled","cross"):
            z=(live-(.5 if control=="half" else credits[control])).mean(1)
            tests[k+"_"+control]=dict(minimum=.1 if control=="half" else .08,
                  gap=float(z.mean()),ci=st.interval(z),p=st.exact(z))
    st.holm(tests)
    branch={k:all(tests[k+"_"+j]["pass"] for j in ("half","disabled","shift")) for k in "BC"}
    a=np.asarray(r["donor"])
    for name,value in [("donor",a),("raw",raw)]:
        table[name]=metric(st.credit(value,truth),q)
    sign=np.stack([np.sign(m) for m in [a,r["arms"]["B"]["live"],r["arms"]["C"]["live"]]])
    decision=np.asarray(r["decision"])
    p.c.need(np.array_equal(np.where(np.all(sign==sign[0],axis=0),sign[0],0),decision),"consensus")
    majority=np.sign(sign.sum(0))
    table["majority"]=metric(st.credit(majority,truth),q)
    summary={k:selective(np.asarray(r[k]),truth) for k in ("decision","wrong","fault")}
    decision_gates=dict(precision=all(x["passed"] for x in precise.values()),transfer=all(branch.values()),
                        private=all(branch.values()) and all(tests[k+"_cross"]["pass"] for k in "BC"))
    return dict(table=table,tests=tests,precision=precise,heads=branch,gates=decision_gates,
                consensus=summary,n_positive=int((truth>0).sum()),n_by_axis=np.bincount(q.ravel()).tolist())


def raw_baseline(subjects,q):
    bank,_=np.linalg.qr(p.c.sensor(np.eye(16),"A").astype(float).T)
    train=p.c.training()[:p.c.CAL]
    u,v=(p.c.sensor(x,"A")@bank for x in (train,subjects))
    return np.take_along_axis(bridge.ridge(u,train,v),q,1)
