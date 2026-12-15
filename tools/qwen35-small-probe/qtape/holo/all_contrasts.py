"""Exploratory sensitivity after unblinding. Average all balanced questions per
image. Statistical resampling still uses only images, never question count.
"""
from itertools import combinations
import json
import sys

import numpy as np

import cross_audit as second
import image_audit as first
import image_channel as c
import linear_control
import within_digit


def masks():
    choices = np.array(list(combinations(range(16),8)))
    q = -np.ones((len(choices),16))
    q[np.arange(len(q))[:,None],choices] = 1
    c.check(q.shape == (12870,16) and np.all(q.sum(1)==0), "balanced")
    c.check(np.array_equal(15*(q.T@q), len(q)*(16*np.eye(16)-1)), "covariance")
    return q


def mse(e):
    return (16*(e**2).sum(-1) - e.sum(-1)**2)/15


def errors(z, truth, q):
    e = truth[:,None,:]-z[None,:,:]
    grid = mse(e)
    # Fully independent numerical check of every registered pairing.
    enumerated = ((q @ (truth-z).T)**2).mean(0)
    c.check(np.allclose(enumerated,grid.diagonal(),rtol=1e-10,atol=1e-12),"quadratic form")
    return grid


def panel(path, revised, q):
    module = second if revised else first
    key = bytes.fromhex(json.loads(module.artifact("opening").read_bytes())["seed"])
    data = module.design(path,key)
    x,y,_ = data
    n,l,m = c.SPLIT
    if revised:
        seal,table = second.recover(data)
        main = table["recovered_recovered"]
        pred = {k:v["aligned"] for k,v in table.items()}
        pred.update({"disabled":main["suppressed"],"shift":np.roll(main["aligned"],1,axis=0),
                     "identity":main["identity"],"wrong":main["wrong"]})
        name = "recovered_recovered"
        sender = second.read(second.artifact("sender"))["channels"]["recovered"]
    else:
        pred,seal = first.recover(data)
        name = "aligned"
        pred["shift"] = np.roll(pred[name],1,axis=0)
        sender = second.read(first.artifact("sender"))
    c.check(seal==second.read(module.artifact("seal")),"prediction drift")
    pred["linear_linear"] = linear_control.solve(data,None)["aligned"]
    pred["sender_linear"] = linear_control.solve(data,sender)["aligned"]
    # Construct spatial targets independently of the primary reshape.
    rows = x.reshape(-1,8,8).astype(float)
    total = rows.sum((1,2))
    frac = np.array([rows[:,i:i+2,j:j+2].sum((1,2))/total
                     for i in range(0,8,2) for j in range(0,8,2)]).T
    train,labels = frac[n:n+l],y[n:n+l]
    oracle = np.stack([train[labels==j].mean(0) for j in range(10)])[y[-m:]]
    truth = frac[-m:]
    baseline = mse(truth-train.mean(0))
    fields = {k:v[:,10:] for k,v in pred.items()}
    fields["true_class_prototype"] = oracle
    # Non-neural reference from the same raw pixels and training split.
    z = c.sensor(x[:n],x)
    pc = z @ c.principal(z[:n],8).T
    fields["pixels"] = c.knn(pc[n:n+l],pc[-m:],train)
    scores = {}
    losses = {}
    # In each resample, recompute the baseline denominator on paired images.
    ix = np.random.default_rng(672013).integers(0,m,size=(20000,m))
    denom = baseline[ix].sum(1)
    for arm,z in fields.items():
        grid = errors(z,truth,q)
        loss = grid.diagonal()
        losses[arm] = loss
        scores[arm] = dict(skill=float(1-loss.sum()/baseline.sum()),
                           interval=np.percentile(1-loss[ix].sum(1)/denom,[2.5,97.5]).tolist())
        if arm in {name,"true_class_prototype","native_native","linear_linear","sender_linear"}:
            scores[arm]["within_digit"] = {k:v for k,v in within_digit.conditional(grid,y[-m:]).items()
                                            if k in {"p","reduction"}}
    gains = {}
    for arm,loss in losses.items():
        if arm==name:
            continue
        delta = loss-losses[name]
        gains[arm] = dict(mean=float(delta.sum()/baseline.sum()),
                          interval=np.percentile(delta[ix].sum(1)/denom,[2.5,97.5]).tolist())
    return dict(images=m,questions=len(q),method=name,arms=scores,paired_skill_gain=gains)


def run(path):
    q = masks()
    return {label:panel(path,k,q) for k,label in enumerate(("initial","followup"))}


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2,allow_nan=False))
