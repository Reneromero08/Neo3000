"""Post-opening sensitivity checks on the fresh panel. No new predictions or tuning."""
import json

import numpy as np

import capture as c
import entry_local as el
import statistics_j as st


def auc(scores,truth):
    pos,neg = scores[truth>0],scores[truth<0]
    c.need(min(len(pos),len(neg))>0,"missing class")
    s = pos[:,None]-neg[None,:]
    return float(((s>0)+.5*(s==0)).mean())


def summarize():
    head,rec = (json.loads(el.path(x).read_bytes()) for x in ("opening","receiver"))
    c.need(c.sha(el.path("receiver").read_bytes())==head["records"]["receiver"],"receipt")
    x,_,q,order = el.sample(bytes.fromhex(head["key"]))
    g = x[order]
    truth = np.sign(np.take_along_axis(g,q,1))
    diff = truth[:,0]!=truth[:,1]
    rows = np.arange(c.N)
    early,tests,out,targets = {},{},{},[]
    for k in "BC":
        arms = rec["arms"][k]
        pred = np.asarray(arms["fixed"])
        score = st.credit(pred,truth)
        reverse = st.credit(pred[:,::-1],truth)
        delta = (score-reverse).mean(1)
        tests[k] = dict(gap=float(delta.mean()),minimum=0,p=st.exact(delta),ci=st.interval(delta))
        early[k] = st.credit(np.asarray(arms["early"]),truth)
        within = [auc(pred[q==j],truth[q==j]) for j in range(8)]
        out[k] = dict(fixed=int(score.sum()),exchanged=int(reverse.sum()),
                      both_opposite=int((score[diff].sum(1)==2).sum()),
                      neither_opposite=int((score[diff].sum(1)==0).sum()),
                      both_early=int((early[k].sum(1)==2).sum()),
                      early_by_axis=np.bincount(q.ravel(),weights=early[k].ravel()).tolist(),
                      fixed_auc_by_axis=within,macro_auc=float(np.mean(within)))
        targets.extend([np.sign(arms["early"]),np.sign(pred),np.sign(pred)-np.sign(pred[:,::-1])])
    st.holm(tests)
    # This sharp null preserves both queries, their intercepts and each intact object.
    votes = np.column_stack([z.ravel() for z in targets])
    observed = truth.ravel() @ votes
    rng = np.random.default_rng(903001)
    exceed = np.zeros(6,dtype=int)
    for _ in range(100):
        new = np.stack([rng.permutation(rows) for __ in range(200)])
        y = np.sign(g[new[:,:,None],q[None,:,:]])
        exceed += (y.reshape(200,-1) @ votes>=observed).sum(0)
    overlap = early["B"]*early["C"]
    return dict(fixed=out,tests=tests,opposite=int(diff.sum()),n_by_axis=np.bincount(q.ravel()).tolist(),
                common_decisions=int(overlap.sum()),both_subjects=int((overlap.sum(1)==2).sum()),
                raw_permutation_p=dict(zip(["B_early","B_fixed","B_fixed_gap","C_early","C_fixed",
                                            "C_fixed_gap"],((1+exceed)/20001).tolist(),strict=True)))


if __name__=="__main__":
    print(json.dumps(summarize(),separators=(",",":"),allow_nan=False))
