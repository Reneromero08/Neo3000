"""Descriptive diagnostics on the published commitments. No changes to the gates."""
import json
import numpy as np

import panel as p
import scoring


def matched(score,truth,size):
    v=score.ravel()
    index=np.argsort(-abs(v),kind="stable")[:size]
    return int((v[index]*truth.ravel()[index]>0).sum())


def evaluate():
    key=bytes.fromhex(json.loads(p.path("opening").read_bytes())["key"])
    g,q,order=p.panel(key)
    t=np.sign(np.take_along_axis(g[order],q,1))
    d=json.loads(p.path("receiver").read_bytes())
    raw=scoring.raw_baseline(g[order],q)
    a=np.asarray(d["donor"])
    vote=np.asarray(d["decision"])
    issued=(vote!=0)
    size=int(issued.sum())
    result=dict(n_issued=size,donor_at_same_count=matched(a,t,size),raw_at_same_count=matched(raw,t,size),
                donor_correct_on_abstentions=int(((a*t>0)&~issued).sum()))
    # Resample whole objects, preserving the dependence of the two questions and of coverage on inputs.
    rng=np.random.default_rng(105811)
    idx=rng.integers(0,len(g),size=(20000,len(g)))
    correct=(vote*t>0)
    precision=correct.sum(1)[idx].sum(1)/issued.sum(1)[idx].sum(1)
    result.update(precision_interval=np.quantile(precision,[.025,.975]).tolist(),
                  coverage_interval=scoring.st.interval(issued.mean(1)),
                  yield_interval=scoring.st.interval(correct.mean(1)))
    disagree=t[:,0]!=t[:,1]
    result["opposite_pairs"]=int(disagree.sum())
    for k in "BC":
        arm=d["arms"][k]
        live=np.asarray(arm["live"])
        crossed=np.asarray(arm["cross"])
        y=live*t>0
        result[k]=dict(correct_both=int(y.all(1).sum()),
                      opposite_live=int(y[disagree].sum()),opposite_cross=int((crossed*t>0)[disagree].sum()),
                      repairs_over_donor=int((y&(a*t<0)).sum()),losses_to_donor=int((~y&(a*t>0)).sum()),
                      live_min_margin=float(abs(live).min()),
                      dense_max_delta=float(abs(live-np.asarray(arm["dense"])).max()))
    return result


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
