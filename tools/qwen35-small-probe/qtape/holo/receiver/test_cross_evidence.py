"""Offline replication of chronology, numerical gates, binary decisions and exact tests."""
from collections import Counter
import json
import math
import unittest

import numpy as np

import blind as old
import cross_align as a
import cross_blind as b
import cross_score as s
from test_evidence import scalar, tail


class FrozenDonorEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((b.LAB/(a.ID+".json")).read_bytes())
        cls.opening = b.read("opening")

    def test_history(self):
        rev = self.opening["commit"]
        self.assertEqual(self.report["locks"],b.seals("witness",rev))
        paths = [["lab/neo-janchors-20261215-fit.json"],
                 [(b.HERE/"cross_align.py").relative_to(b.old.ROOT).as_posix()],
                 ["lab/"+a.ID+"-alignment.json"],
                 ["lab/"+a.ID+"-"+role+".json" for role in ("qref","sender")],
                 ["lab/"+a.ID+"-receiver.json"],["lab/"+a.ID+"-witness.json"]]
        earlier = []
        for step in paths:
            commits = [old.git("log","-1","--diff-filter=A","--format=%H",rev,"--",path).decode().strip()
                       for path in step]
            self.assertTrue(all(commits))
            for commit in commits:
                for parent in earlier:
                    self.assertNotEqual(parent,commit)
                    self.assertEqual(old.git("merge-base",parent,commit).decode().strip(),parent)
            earlier = commits
        history = old.git("ls-tree","-r","--name-only",rev,"lab").decode().splitlines()
        self.assertNotIn("lab/"+a.ID+"-opening.json",history)
        self.assertNotIn("lab/"+a.ID+".json",history)

    def test_frozen_weights(self):
        prior = json.loads((b.LAB/"neo-janchors-20261215-fit.json").read_bytes())
        self.assertEqual(prior["weights"],a.PACKAGE)
        self.assertEqual(b.read("witness")["frozen"],prior["arrays"])
        self.assertEqual(prior["decoder"],b.read("receiver")["decoder"])
        self.assertEqual(prior["count"],43952)
        self.assertEqual(b.read("alignment")["mpnet"]["model"],a.MP)

    def test_transport_and_isolation(self):
        donor,reference,receiver = [b.read(k) for k in ("sender","qref","receiver")]
        self.assertEqual(donor["inputs"],reference["inputs"])
        self.assertIn("models",donor["masked"])
        self.assertIn("bin/g-mpnet-"+a.MP[:14],reference["masked"])
        self.assertIn("bin/g-x_source-"+donor["inputs"][:14],receiver["masked"])
        self.assertNotIn(a.MASK[0],receiver["masked"])
        self.assertEqual(receiver["wire"],receiver["repaired"])
        self.assertEqual(receiver["fault_rollbacks"],1024)
        self.assertEqual(receiver["clean_rollbacks"],0)
        for role,count in ((donor,384),(receiver,128)):
            self.assertEqual(len(set(role["tape"]["packets"])),count)
            self.assertEqual(role["resources"]["boots"],count+2)

    def test_independent_questions_scores_and_p_values(self):
        keys = {k:bytes.fromhex(v) for k,v in self.opening["keys"].items()}
        x,order = b.source(keys)
        index = {int(subject):i for i,subject in enumerate(order)}
        r,w = b.read("receiver"),b.read("witness")
        arms = {**r["predictions"],**w["arms"]}
        dense = w["dense"]
        for panel_id,name in enumerate(b.KEYS):
            scores = self.report["panels"][name]
            q = old.questions(b.derive(keys)[name],name)
            self.assertEqual(a.digest(q),scores["questions"])
            sign_flips,points = Counter(),Counter()
            blocks = {k:[0]*64 for k in (*arms,"shuffled")}
            ties,totals = Counter(),Counter()
            sq = Counter()
            for i,questions in enumerate(q.tolist()):
                source = 512*panel_id+i
                loc = index[source]
                shifted = index[512*panel_id+(i-8)%512]
                predictions = {k:v[0 if k=="null" else loc] for k,v in arms.items()}
                predictions["shuffled"] = arms["residual"][shifted]
                for k,pred in predictions.items():
                    sq[k] += math.fsum((float(u)-v)**2 for u,v in zip(x[source],pred,strict=True))
                for j,question in enumerate(questions):
                    answer = scalar(x[source],question)
                    self.assertNotEqual(answer,0)
                    for key,vector in predictions.items():
                        sign = scalar(vector,question)
                        credit = 1+answer*sign
                        if key in dense:
                            sign_flips[key] += int(sign!=scalar(dense[key][loc],question))
                        points[key,j//8] += credit
                        if j<24:
                            blocks[key][i//8] += credit
                            totals[key] += credit
                            ties[key] += int(sign==0)
            for key,group in blocks.items():
                obs = scores["results"][key]
                self.assertEqual(totals[key]/2,obs["points"])
                self.assertEqual(ties[key],obs["ties"])
                self.assertAlmostEqual(sq[key]/8192,obs["mse"],places=12)
                for j,family in enumerate(("axis","pair","direction","full")):
                    self.assertEqual(points[key,j]/8192,obs["by_family"][family])
                if key in dense:
                    self.assertEqual(scores["precision"][key]["sign_changes"],sign_flips[key])
                if key in scores["comparisons"]:
                    delta = [l-r for l,r in zip(blocks["residual"],group,strict=True)]
                    contrast = scores["comparisons"][key]
                    self.assertEqual(tail(delta),contrast["p"])
                    self.assertAlmostEqual(sum(delta)/24576,contrast["gap"],places=13)

    def test_holm_family_sizes(self):
        for family,size in ((s.PRIMARY,10),(s.SECONDARY,8)):
            rows = [p["comparisons"][k] for p in self.report["panels"].values() for k in family]
            self.assertEqual(len(rows),size)
            ordered = sorted(rows,key=lambda c:c["p"])
            for i,row in enumerate(ordered):
                self.assertEqual(row["adjusted"],min(1,max((size-j)*ordered[j]["p"] for j in range(i+1))))


if __name__=="__main__":
    unittest.main()
