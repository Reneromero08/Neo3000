"""Reproduce the registered public J report and cross-check all 42 decisions.

The second calculation shares the public panel generator and prediction
records. It does not call the scorer to compute labels, credits, cluster
contrasts, confidence intervals, tail probabilities or Holm decisions.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

import panels
import score_study


def require(value, why):
    if not value:
        raise ValueError(why)


def upper_tail(eighths):
    """Count subsets by weight. A selected pair contributes +v instead of -v."""
    d = [int(v) for v in eighths]
    total = sum(map(abs, d))
    threshold = (total + sum(d)) // 2
    polynomial = [1]
    for value in d:
        old = polynomial
        padding = [0] * abs(value)
        polynomial = [x+y for x, y in zip(old+padding, padding+old, strict=True)]
    require(sum(polynomial) == 1 << len(d), "tail count")
    return sum(polynomial[threshold:]) / (1 << len(d))


def signs(x, queries):
    require(x.shape == (128,16) and queries.shape == (128,2,16), "panel")
    require(np.array_equal(queries[::2], queries[1::2]), "pair identity")
    truth = []
    for item, pair in zip(x, queries, strict=True):
        used = set()
        row = []
        for count, question in enumerate(pair, 1):
            terms = np.flatnonzero(question)
            require(len(terms) == count and max(terms)<8 and used.isdisjoint(terms)
                    and np.allclose(abs(question[terms]), count**-.5), "question")
            used.update(terms)
            # Normalizing the query by a positive constant cannot change its sign.
            value = sum(item[i] if question[i] > 0 else -item[i] for i in terms)
            require(np.isfinite(value) and value != 0, "ambiguous label")
            row.append(1 if value>0 else -1)
        truth.append(row)
    return np.array(truth)


def pair_values(margins, truth):
    """Doubled credit per decision. Collapse the original subject pairs."""
    z = np.asarray(margins)
    require(z.shape == truth.shape == (128,2) and np.isfinite(z).all(), "margins")
    credit = np.where(z==0, 1, 2*((z>0)==(truth>0)))
    return credit[::2]+credit[1::2]


def intervals(eighths, sample):
    # Replicate the registered percentile method on sorted integer totals.
    totals = np.sort(eighths[sample].sum(1))
    return [(totals[499]+(totals[500]-totals[499])*.975)/512,
            (totals[19499]+(totals[19500]-totals[19499])*.025)/512]


def check_tests(expected, tests):
    require(len(expected)==42 and set(expected)==set(tests), "family")
    sample = np.random.default_rng(126909).integers(64, size=(20000,64))
    probabilities = {}
    for name,d in expected.items():
        row = tests[name]
        require(d.shape==(64,) and d.dtype.kind=="i" and np.max(abs(d))<=8, "clusters")
        probabilities[name] = upper_tail(d)
        require(row["p"]==probabilities[name] and row["minimum"]==.08 and
                row["gap"]==int(d.sum())/512 and
                np.allclose(intervals(d,sample),row["ci95"],atol=1e-13,rtol=0), name)
    # Tied p-values share the largest multiplicity in their tie group.
    passes = 0
    for name,prob in probabilities.items():
        adj = min(1.,max(v*sum(w>=v for w in probabilities.values())
                          for v in probabilities.values() if v<=prob))
        accept = adj<=.05 and int(expected[name].sum())*100>=8*512
        require(tests[name]["adjusted"]==adj and tests[name]["pass"] is accept, name)
        passes += int(accept)
    return passes


def crosscheck(report):
    require(report["id"]==panels.ID and report["clusters"]==64 and
            report["resamples"]==20000, "scope")
    opening = json.loads(panels.record("opening").read_bytes())
    expected = {}
    errors = 0
    for name in ("shift","replica"):
        x,order,q = panels.panel(bytes.fromhex(opening["keys"][name]), name)
        require(np.array_equal(np.sort(order),np.arange(128)), "permutation")
        truth = signs(x[order],q)
        path = panels.record(name+"-receiver")
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==opening["locks"][path.stem], "receiver")
        data = json.loads(raw)
        for model in "BCD":
            scores = data["scores"][model]
            summary = report["panels"][name][model]
            prefix = name+"/"+model+"/"
            values = {k:pair_values(v,truth) for k,v in scores.items()}
            for key,credit in values.items():
                require(int(credit.sum())/512==summary["arms"][key]["rate"],prefix+key)
            live = values["live"]
            for j,key in enumerate(("simple","compound")):
                expected[prefix+key] = live[:,j]*2-4
            for key in ("null","rotate","swap","cross","severed"):
                expected[prefix+key] = (live-values[key]).sum(1)
            mismatch = int(np.count_nonzero(np.sign(scores["dense"])!=np.sign(scores["live"])))
            require(mismatch==summary["dense_sign_errors"], prefix+"precision")
            errors += mismatch
    passed = check_tests(expected,report["tests"])
    require(report["transfer"] is (passed==42) and report["precision"] is (errors==0), "verdict")
    return dict(contrasts=42,passed=passed,dense_sign_errors=errors)


def run():
    public = json.loads(panels.record("report").read_bytes())
    require(public==score_study.report(), "public report differs from sealed predictions")
    return crosscheck(public)


if __name__=="__main__":
    print(json.dumps(run()))
