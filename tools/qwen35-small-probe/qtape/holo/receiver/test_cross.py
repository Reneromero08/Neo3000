"""Synthetic and public conformance. No key access, model load or guest."""
import copy
import inspect
import unittest
import numpy as np

import cross_align as a
import cross_blind as b
import cross_replay as w
import cross_score as s
import score
import test_evidence


class Cross(unittest.TestCase):
    def test_paired_recovery(self):
        r = np.random.default_rng(12)
        h = r.normal(size=(512,32))
        u,_ = np.linalg.qr(r.normal(size=(32,32)))
        j = h@u*1.8+np.linspace(.3,.9,32)
        p,_ = a.align(h,j,32)
        obs = (h-p["center"])@p["basis"]@p["emit"]+p["mean"]
        np.testing.assert_allclose(obs,j,atol=1e-12)
        self.assertLess(max(w.verify_fit(h,j,p).values()),1e-11)
        p["emit"] *= .999
        with self.assertRaises(ValueError):
            w.verify_fit(h,j,p)

    def test_bad_pairing_and_rank_loss(self):
        r = np.random.default_rng(120)
        h = r.normal(size=(256,32))
        j = r.normal(size=(256,32))
        p,_ = a.align(h,j,32)
        wrong,_ = a.rotate((h-p["center"])@p["basis"],np.roll(j,3,axis=0))
        p["emit"] = wrong*p["gain"]
        with self.assertRaises(ValueError):
            w.verify_fit(h,j,p)
        with self.assertRaises(ValueError):
            a.align(np.ones_like(h),j,32)

    def test_alignment_inputs_and_lock(self):
        self.assertEqual(tuple(inspect.signature(a.align).parameters),("hidden","j","k"))
        with self.assertRaises(ValueError):
            b.derive(dict.fromkeys(b.KEYS,bytes(32)))
        self.assertEqual(b.read("alignment")["inputs"],a.digest(a.anchors()))
        r = b.read("alignment")
        r["package"] = "1"*64
        with self.assertRaises(ValueError):
            b.verify_role(r,"alignment",{"cross_align.py":r["controller"]})

    def test_degree_of_freedom(self):
        x = b.old.objects(bytes(32),"shift")
        q = b.old.questions(bytes(32),"shift")
        arms = dict(residual=x,original=x,linear=x,raw_inverse=x,raw_aligned=x,
                    qwen=x,direct=x,wrong_pair=-x,unaligned=-x,rotated=-x,null=np.zeros_like(x))
        dense = {k:x for k in ("residual","original","linear")}
        p = s.evaluate(x,q,arms,dense,2)
        self.assertEqual(p["groups"],64)
        reports = {"shift":p,"replica":copy.deepcopy(p)}
        d = s.decide(reports)
        self.assertTrue(d["transfer"] and d["qwen_noninferior"])
        self.assertFalse(any(d["superiority"].values()))
        reports["shift"]["precision"]["residual"]["sign_changes"] = 1
        self.assertFalse(s.decide(reports)["transfer"])
        reports["shift"]["precision"]["residual"]["sign_changes"] = 0
        reports["shift"]["comparisons"]["wrong_pair"]["gap"] = .099
        self.assertFalse(s.decide(reports)["transfer"])

    def test_tails(self):
        r = np.random.default_rng(12)
        for n in (4,12,64):
            v = r.integers(-24,45,n).tolist()
            self.assertEqual(score.exact(v),test_evidence.tail(v))


if __name__=="__main__":
    unittest.main()
