"""Public fixtures only. No trial material required."""
import itertools
import unittest

import numpy as np

import outcome_audit as audit
import panels
import score_study as scoring


class IndependentScore(unittest.TestCase):
    def test_tail_with_zeros_and_ties(self):
        for d in [(0,)*6,(-6,3,3,0,0,7),(-8,-1,1,5,6),(-7,-7,1,0,3)]:
            signs=itertools.product((-1,1),repeat=len(d))
            exact=sum(np.dot(s,d)>=sum(d) for s in signs)/2**len(d)
            self.assertEqual(audit.upper_tail(d),exact)
        self.assertEqual(audit.upper_tail([8]*64),2.**-64)

    def test_label_credits(self):
        for name in panels.KEYS:
            x,i,q=panels.draw(bytes(32),name)
            t=audit.signs(x[i],q)
            np.testing.assert_array_equal(t,np.sign((x[i,None,:]*q).sum(2)))
            a=t.astype(float)
            a[0::2,0]=0
            a[1::2,1]*=-1
            expected=np.tile([3,2],(64,1))
            np.testing.assert_array_equal(audit.pair_values(a,t),expected)
            q[0,1]*=-1
            with self.assertRaises(ValueError):
                audit.signs(x[i],q)

    def test_full_family_and_modified_decisions(self):
        rng=np.random.default_rng(741)
        data={str(i):rng.integers(-8+i%8,9,size=64) for i in range(40)}
        data.update(zero=np.zeros(64,dtype=int),same=data["3"])
        tests={k:scoring.contrast(np.repeat(d/8,2),0.) for k,d in data.items()}
        scoring.st.holm(tests)
        n=audit.check_tests(data,tests)
        self.assertEqual(n,sum(t["pass"] for t in tests.values()))
        self.assertTrue(0<n<42)
        tests["zero"]["pass"]=True
        with self.assertRaises(ValueError):
            audit.check_tests(data,tests)
        tests["zero"]["pass"]=False
        tests["0"]["ci95"][0]+=.0001
        with self.assertRaises(ValueError):
            audit.check_tests(data,tests)

    def test_opened_decisions_and_rejection(self):
        import copy
        import json
        import final_audit
        final_audit.chronology()
        report=json.loads(panels.record("report").read_bytes())
        verdict=audit.crosscheck(report)
        self.assertEqual(verdict,dict(contrasts=42,passed=13,dense_sign_errors=16))
        for key in ("transfer","precision"):
            with self.assertRaisesRegex(ValueError,"verdict"):
                audit.crosscheck(dict(report,**{key:True}))
        invalid=copy.deepcopy(report)
        invalid["panels"]["shift"]["D"]["dense_sign_errors"]=0
        with self.assertRaisesRegex(ValueError,"precision"):
            audit.crosscheck(invalid)
        transitions=final_audit.decision_changes()
        for k,expected in [("shift",(6,5)),("replica",(4,1))]:
            d=transitions[k]["D"]
            self.assertEqual((d["from_correct"],d["to_correct"]),expected)
            for m in "BC":
                self.assertEqual(transitions[k][m]["flips_by_query"],[0,0])
