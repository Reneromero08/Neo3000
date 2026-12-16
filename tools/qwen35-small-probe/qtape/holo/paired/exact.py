"""Supplementary arithmetic sensitivity, independent of the registered verdict.

Operate on the actually represented binary inputs, including the received
FP64 scores. These are not exact real-valued model activations. Derive the
diagonal maps directly and avoid cancellation in all signed comparisons.
"""
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import custody as c


def target(pixels, action):
    # A quarter-turn followed by a left-right flip reflects across the
    # anti-diagonal. Reversing them reflects across the main diagonal.
    return [F(float(pixels[4*j+i if action else 4*(3-j)+(3-i)]))
            for i in range(4) for j in range(4)]


def dot(x,y):
    return sum(a * F(float(b)) for a,b in zip(x,y,strict=True))


def delta(x):
    return x[0][0] + x[1][1] - x[1][0] - x[0][1]


def points(x,y):
    c.check(y != 0, "degenerate target")
    return .5 if abs(x) <= F(1.e-8) else float(x*y > 0)


def audit(labels, probes, ok, scores):
    totals = dict(mixed=0., ranking=0., absolute=0., discordant_joint=0., discordant_flips=0.)
    question_count = admitted = reversals = 0
    truths, effects = [], []
    query_power = difference_power = 0.
    buckets = np.zeros(32)
    for scene, (end, action, _, _, query, _) in enumerate(labels):
        for lane, origin in enumerate(query):
            x = [target(end[int(origin)^world], int(action[origin])) for world in range(2)]
            truth = [[dot(v,q) for q in probes[scene,lane]] for v in x]
            signal = [[F(float(f)) for f in row] for row in scores[scene,lane]]
            valid = ok[scene,lane]
            truths.append(abs(delta(truth)))
            if all(valid):
                effects.append(abs(delta(signal)))
                pt = points(delta(signal),delta(truth))
                totals["mixed"] += pt
                buckets[scene] += pt
            for probe in range(2):
                t,u = [r[probe] for r in truth]
                y,z = [r[probe] for r in signal]
                a,b = points(y,t)*bool(valid[0]), points(z,u)*bool(valid[1])
                totals["absolute"] += a+b
                question_count += int(t*u < 0)
                if not all(valid):
                    continue
                admitted += 1
                flipped = y*z < 0 and min(abs(y),abs(z)) > F(1.e-8)
                reversals += int(flipped)
                totals["ranking"] += points(y-z,t-u)
                query_power += float((y+z)/2)**2
                difference_power += float((y-z)/2)**2
                if t*u < 0:
                    totals["discordant_joint"] += float(a==b==1.)
                    totals["discordant_flips"] += int(flipped)
    return dict(points=totals, discordant=question_count, admitted_probe_pairs=admitted,
                sign_changes=reversals, min_abs_true_mixed=float(min(truths)),
                min_abs_admitted_mixed=float(min(effects)) if effects else None,
                by_scene=buckets.tolist(), mixed_near_zero=sum(v<=F(1.e-8) for v in effects),
                paired_difference_energy_fraction=difference_power/(difference_power+query_power)
                if difference_power+query_power else None)


def execute():
    stats = c.read("results.json")
    key = c.read("opening.json")
    _, labels = c.scenes(bytes.fromhex(key["scene"]))
    seed = bytes.fromhex(key["probe"])
    q = c.rng(seed,b"isotropic").standard_normal((32,8,2,16))
    q /= np.sqrt(np.sum(q*q,axis=3,keepdims=True))
    # Read only the primary shuffled scores. Scatter each back by permutation.
    bank = c.arrays("neural-out",c.read("neural.json")["output"])
    grid = np.empty(1024, dtype=float)
    grid[c.rng(seed,b"neural").permutation(1024)] = bank["score"][:1024]
    taps = c.arrays("taps",c.read("live.json")["taps"])
    status = taps["status"].reshape(32,6,3,8)
    ok = status[:,:2,2,:].transpose(0,2,1)==0
    report = audit(labels,q,ok,grid.reshape(32,8,2,2))
    ref = stats["decision"]["base"]
    report["registered_counts_match"] = all(ref[k]["points"]==v for k,v in report["points"].items()) and (
           ref["mixed_ties"]==report["mixed_near_zero"] and ref["discordant_joint"]["n"]==report["discordant"])
    report["registered_sha256"] = c.sha(c.data(c.path("results.json")))
    return report


if __name__ == "__main__":
    v = execute()
    if c.path("exact.json").exists():
        c.check(c.read("exact.json")==v,"changed arithmetic")
    else:
        c.save("exact.json", v)
    print(v)
