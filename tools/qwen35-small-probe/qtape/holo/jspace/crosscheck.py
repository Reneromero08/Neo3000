"""Independent outcome accountant. No imports from the acquisition or main scorer."""
from collections import Counter
from fractions import Fraction
import hashlib
import hmac
import json
from math import comb, factorial, isclose
from pathlib import Path

import numpy as np

ID = "neo-jspace-20261215"
LAB = Path(__file__).resolve().parents[5]/"lab"


def load(stage):
    return json.loads((LAB/(ID+"-"+stage+".json")).read_bytes())


def need(value,name):
    if not value:
        raise ValueError(name)


def targets(key):
    # Signs are unchanged by positive magnitude and the final row normalization.
    def stream(tag):
        digest = hmac.new(key,(ID+"/"+tag).encode(),hashlib.sha256).digest()
        return np.random.Generator(np.random.PCG64(int.from_bytes(digest,"little")))
    gen = stream("subject")
    gen.random(1024)
    sign = gen.choice([-1,1],(128,8))
    axes = stream("axes").random((128,8)).tolist()
    order = stream("order").permutation(128)
    return [[int(sign[i,j]) for j in sorted(range(8),key=axis.__getitem__)[:2]]
            for i,axis in zip(order,axes,strict=True)]


def tail(deltas):
    # Each nonzero difference is an independent signed atom under the null.
    # Group by magnitude and convolve binomials, all counts exact.
    weights = Counter(abs(x) for x in deltas if x)
    counts = {0:1}
    for weight,n in weights.items():
        partial = Counter()
        for s,v in counts.items():
            for i in range(n+1):
                partial[s+weight*(2*i-n)] += v*comb(n,i)
        counts = partial
    return Fraction(sum(m for k,m in counts.items() if k>=sum(deltas)),sum(counts.values()))


def main():
    opening,report,receiver,native = map(load,["opening","report","receiver","native"])
    truth = targets(bytes.fromhex(opening["key"]))
    scores = {"half":[[1,1]]*128}
    for source in [receiver["arms"],native["arms"],{"ridge":receiver["ridge"]}]:
        for role,outputs in source.items():
            for label,pairs in outputs.items():
                key = role+"_"+label
                wins = [[2 if a*b>0 else 0 if a*b<0 else 1 for a,b in zip(t,p,strict=True)]
                        for t,p in zip(truth,pairs,strict=True)]
                need(sum(map(sum,wins))/2==report["arms"][key]["points"],key)
                scores[key] = wins
    eligible = [[a==0 and w==2 and r==2 for a,w,r in zip(x,y,z,strict=True)]
                for x,y,z in zip(scores["B_native"],scores["B_weaker"],scores["ridge_A"],strict=True)]
    need(sum(map(any,eligible))==report["recovery"]["subjects"],"eligible")
    tests = report["tests"]
    need(len(tests)==9,"family")
    ps = {}
    for name,v in tests.items():
        rescue = name.startswith("rescue")
        dif = []
        for i,(x,y) in enumerate(zip(scores[v["a"]],scores[v["b"]],strict=True)):
            keep = eligible[i] if rescue else [True,True]
            if any(keep):
                dif.append(sum(a-b for a,b,m in zip(x,y,keep,strict=True) if m)*(2//sum(keep)))
        need(len(dif)==v["n"],name)
        if dif:
            need(isclose(sum(dif)/(4*len(dif)),v["gap"],abs_tol=1e-12),name)
        ps[name] = Fraction(1) if rescue and len(dif)<20 else tail(dif)
        need(float(ps[name])==v["p"],name)
    peak = Fraction(0)
    for i,k in enumerate(sorted(ps,key=ps.get)):
        peak = max(peak,min(Fraction(1),ps[k]*(9-i)))
        need(isclose(float(peak),tests[k]["adjusted"]),k)
    print(len(scores)-1,"arm totals and all nine paired tests agree")
    for role in "BC":
        h = native["retrieval"][role]["J"]["ranks"].count(1)
        # For a fixed top-1 assignment, union over sets of h matching rows.
        print(role,h,"top-one matches, two-head permutation bound",min(1.,2/factorial(h)))


if __name__=="__main__":
    main()
