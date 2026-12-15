"""Secondary test. Does the message preserve shape beyond the class label?

Only run after opening the image test. No fitting on the held-out data.
"""
import json
import sys

import numpy as np

import image_audit as audit
import image_channel as c


def conditional(errors, labels, draws=9999):
    """errors[i, j] assigns prediction j to row i, keeping query i fixed."""
    labels = np.asarray(labels)
    count = labels.size
    c.finite(errors, (count, count))
    groups = [np.flatnonzero(labels == k) for k in np.unique(labels)]
    if max(map(len, groups)) < 2:
        raise ValueError("no testable within-class pairs")
    observed = np.trace(errors)
    # Exact expectation under the product of within-class permutation groups.
    expected = sum(errors[np.ix_(idx,idx)].sum()/len(idx) for idx in groups)
    if expected <= 0:
        raise ValueError("zero conditional variance")
    rng = np.random.default_rng(84437)
    order = np.arange(count)
    trials = 1
    for _ in range(draws):
        for idx in groups:
            order[idx] = rng.permutation(idx)
        trials += int(errors[np.arange(count),order].sum() <= observed+1e-12)
    return dict(sse=float(observed), within_null=float(expected),
                reduction=float(1-observed/expected), p=trials/(draws+1),
                group_sizes=list(map(len,groups)))


def run(source):
    opening = json.loads(audit.artifact("opening").read_bytes())
    key = bytes.fromhex(opening["seed"])
    data = audit.design(source, key)
    x, y, _ = data
    n, l, m = c.SPLIT
    pred, seal = audit.recover(data)
    c.check(json.loads(audit.artifact("seal").read_bytes()) == seal, "unbound data")
    # Sum 2x2 tiles via explicit slicing instead of the primary reshape.
    raw = x.reshape(-1, 8, 8).astype(float)
    patches = np.array([raw[:,i:i+2,j:j+2].sum((1,2)) for i in range(0,8,2)
                        for j in range(0,8,2)]).T
    patches /= patches.sum(1)[:,None]
    rank = audit.draw(key, b"contrasts").random((m,16)).argsort(axis=1)
    queries = 2*(rank < 8).astype(float)-1
    targets = (patches[-m:]*queries).sum(1)
    # Give the baseline access to the TRUE digit but never the test image.
    train, labels = patches[n:n+l], y[n:n+l]
    prototype = np.stack([train[labels == j].mean(0) for j in range(10)])
    oracle_error = targets-(prototype[y[-m:]]*queries).sum(1)
    denominator = np.sum((targets-queries @ train.mean(0))**2)
    answer = dict(oracle_prototype_sse=float(oracle_error @ oracle_error))
    for arm in ("aligned","compact","suppressed"):
        estimates = pred[arm]
        errors = (targets[:,None]-queries @ estimates[:,10:].T)**2
        outcome = conditional(errors, y[-m:])
        stored = opening["result"]["arms"][arm]
        c.check(abs(1-outcome["sse"]/denominator - stored["skill"]) < 1e-10, "grade")
        c.check(int((estimates[:,:10].argmax(1)==y[-m:]).sum()) == stored["hits"], "count")
        answer[arm] = outcome
    a = answer["aligned"]
    answer["beyond_class"] = bool(a["p"] <= .005 and a["reduction"] >= .05)
    return answer


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
