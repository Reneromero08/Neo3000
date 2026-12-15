"""Alternative answer generation and exact accounting for pre-attention contact."""
from fractions import Fraction
import hashlib
import hmac
from math import isclose

import numpy as np

from crosscheck import ID,load,need,tail


def main():
    result = load("entry-report")
    key = bytes.fromhex(load("entry-opening")["key"])
    received = load("entry-receiver")

    def rng(label):
        seed = hmac.new(key,(ID+"-entry/"+label).encode(),hashlib.sha256).digest()
        return np.random.Generator(np.random.PCG64(int.from_bytes(seed,"little")))
    gen = rng("subject")
    gen.random(128*8)
    original = gen.choice([-1,1],(128,8)).tolist()
    axes = rng("axes").random((128,8)).tolist()
    order = rng("order").permutation(128)
    correct = [[original[i][j] for j in sorted(range(8),key=x.__getitem__)[:2]]
               for x,i in zip(axes,order,strict=True)]
    counts = {}
    arms = {r+"_"+k:m for r,b in received["arms"].items() for k,m in b.items()}
    arms["donor"] = received["donor"]
    for name,pairs in arms.items():
        points = [sum(2 if u*v>0 else 0 if u*v<0 else 1 for u,v in zip(answers,row,strict=True))
                  for answers,row in zip(correct,pairs,strict=True)]
        need(sum(points)/2==result["arms"][name]["points"],"totals")
        counts[name] = points
    ps = {}
    tests = result["tests"]
    for k in "BC":
        for control in ["half","shift","disabled","late","cross"]:
            label = k+"_"+control
            comparator = [2]*128 if control=="half" else counts[label]
            diff = [a-b for a,b in zip(counts[k+"_early"],comparator,strict=True)]
            p = tail(diff)
            need(float(p)==tests[label]["p"] and sum(diff)/512==tests[label]["gap"],label)
            ps[label] = p
    peak = Fraction(0)
    for i,k in enumerate(sorted(ps,key=ps.get)):
        peak = max(peak,min(Fraction(1),ps[k]*(10-i)))
        need(isclose(float(peak),tests[k]["adjusted"]),k)
    print(len(counts),"neural and ridge totals and all ten paired tests agree")


if __name__=="__main__":
    main()
