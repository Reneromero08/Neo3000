"""Independent checks on the frozen data. Requires the opening and local Git history."""
from collections import Counter
import hashlib
import json
import math
import unittest

import numpy as np

import blind as b
import trace_audit


def load(name):
    return json.loads((b.LAB/(name+".json")).read_bytes())


def scalar(row,query):
    v = math.fsum(float(a)*float(b) for a,b in zip(row,query,strict=True))
    return int(v>0)-int(v<0)


def tail(sums):
    # Encode the coefficients of product (1 + X^|d_i|) in a single
    # integer. Base 2^(n+1) is larger than the number of assignments.
    bits = len(sums)+1
    poly = 1
    for s in sums:
        poly += poly << (bits*abs(s))
    lower = sum(max(0,x) for x in sums)
    rest = poly >> (bits*lower)
    count = 0
    while rest:
        count += rest & ((1<<bits)-1)
        rest >>= bits
    return count/2**len(sums)


class Evidence(unittest.TestCase):
    def test_historical_interventions(self):
        case = trace_audit.run()
        flips = [case[k+"_flips"] for k in b.KEYS]
        self.assertEqual([d["f32"] for d in flips],[11,5])
        self.assertEqual([sum(d["through"][str(k)] for d in flips) for k in (4,8,11)],[0,0,4])
        self.assertEqual(sum(d["f64"]+d["last"] for d in flips),0)
        self.assertEqual(sum(case[k+"_controls"]["f32"] for k in b.KEYS),0)
        self.assertLess(max(d["delta64"] for d in flips),2.e-8)
        self.assertEqual(np.sum([d["transitions"] for d in flips],axis=0).tolist(),[9,6,11,8])

    def test_lock_order(self):
        opening = load(b.ID+"-opening")
        rev = opening["commit"]
        self.assertEqual(opening["locks"],b.seals("witness",rev))
        paths = ["lab/"+b.ROLES[k]+".json" for k in ("fit","sender","receiver","witness")]
        paths.insert(1,(b.HERE/"blind.py").relative_to(b.ROOT).as_posix())
        chain = [b.git("log","--diff-filter=A","-1","--format=%H",rev,"--",p).decode().strip()
                 for p in paths]
        self.assertTrue(all(chain))
        self.assertEqual(len(chain),len(set(chain)))
        for earlier,later in zip(chain,chain[1:]):
            self.assertEqual(b.git("merge-base",earlier,later).decode().strip(),earlier)
        self.assertNotIn(("lab/"+b.ID+"-opening.json").encode(),b.git("ls-tree","-r","--name-only",rev,"lab"))

    def test_packet_coverage(self):
        w = b.read("witness")
        for label,op,n in (("sender","57",384),("receiver","55",128)):
            d = b.read(label)
            self.assertEqual(d["tape"]["opcounts"][op],n)
            self.assertEqual(len(set(d["tape"]["packets"])),n)
            self.assertEqual(w["transport"][label]["programs"],n)
            self.assertEqual(d["resources"]["boots"],n+2)
        self.assertTrue(all(v<1.e-11 for v in w["independent_max"].values()))

    def test_scalar_scores_and_exact_tails(self):
        opening = load(b.ID+"-opening")
        keys = {k:bytes.fromhex(v) for k,v in opening["keys"].items()}
        report = load(b.ID)
        x,order = b.material(keys)
        index = {int(v):i for i,v in enumerate(order)}
        vectors = b.read("receiver")["predictions"]
        dense = b.read("witness")["dense"]
        arms = ("residual","original","linear","rotated","null","shuffled")
        for i,panel in enumerate(b.KEYS):
            d = report["panels"][panel]
            q = b.questions(keys[panel],panel)
            self.assertEqual(hashlib.sha256(q.tobytes()).hexdigest(),d["questions"])
            cases = Counter()
            flips = Counter()
            blocks = {k:[0]*64 for k in arms}
            for j,queries in enumerate(q.tolist()):
                row = i*b.N+j
                live = index[row]
                shifted = index[i*b.N+(j-8)%b.N]
                for k,query in enumerate(queries):
                    truth = scalar(x[row],query)
                    self.assertTrue(truth)
                    for name in arms:
                        if name=="null":
                            y = vectors["null"][0]
                        elif name=="shuffled":
                            y = vectors["residual"][shifted]
                        else:
                            y = vectors[name][live]
                        sign = scalar(y,query)
                        if name in dense:
                            flips[name] += int(sign!=scalar(dense[name][live],query))
                        pts = 1+sign*truth
                        cases[name,k//8] += pts
                        if k<24:
                            blocks[name][j//8] += pts
            for name in arms:
                r = d["results"][name]
                self.assertEqual(sum(blocks[name])/2,r["points"])
                for ix,fam in enumerate(("axis","pair","direction","full")):
                    self.assertEqual(cases[name,ix]/(2*8*b.N),r["by_family"][fam])
                if name in dense:
                    self.assertEqual(flips[name],d["precision"][name]["sign_changes"])
            for name in ("original","linear"):
                diffs = [u-v for u,v in zip(blocks["residual"],blocks[name],strict=True)]
                c = d["comparisons"][name]
                self.assertAlmostEqual(sum(diffs)/(2*24*b.N),c["gap"])
                self.assertEqual(tail(diffs),c["p"])


if __name__=="__main__":
    unittest.main()
