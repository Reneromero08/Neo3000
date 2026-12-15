import itertools
import unittest

import numpy as np

import blind
import decoder
import score
import trial
import witness


class TestTrial(unittest.TestCase):
    def test_fp64_transport(self):
        r = np.random.default_rng(3)
        x = r.standard_normal((128,32))
        x[0,:5] = [0.,-0.,np.nextafter(0.,1.),np.finfo(float).max,-np.finfo(float).max]
        a = trial.limbs(x)
        self.assertEqual(x.tobytes(),trial.recover(a).tobytes())
        fault = trial.perturb(a)
        self.assertTrue(((a!=fault).sum(1)==1).all())
        with self.assertRaises(ValueError):
            trial.recover(fault)

    def test_computation_independent(self):
        rng = np.random.default_rng(111)
        p = dict(original=rng.normal(size=(33,16)),linear=rng.normal(size=(33,16)),
                 whiten=rng.normal(size=(33,32)),scale=rng.uniform(size=16))
        for i in range(4):
            for k,v in enumerate(decoder.init(rng,32+i%2,16)):
                p[f"m{i}_{k}"] = v
        x = rng.normal(size=(20,32))
        expect = witness.reference(x,p)
        for k,v in decoder.predict(x,p).items():
            np.testing.assert_allclose(expect[k],v,rtol=0,atol=2e-13)

    def test_questions(self):
        a = bytes(32)
        for panel in blind.KEYS:
            q = blind.questions(a,panel)
            self.assertEqual(q.shape,(blind.N,32,16))
            np.testing.assert_allclose(np.linalg.norm(q,axis=2),1,atol=1e-14)
            self.assertTrue((np.count_nonzero(q,axis=2)==np.repeat([1,2,8,16],8)).all())
            self.assertTrue((np.abs(q[:,:8,:8]).sum(1)==1).all())
            x = blind.objects(a,panel)
            self.assertTrue((score.score(x,q,x)[0]==1).all())
            self.assertTrue((score.score(-x,q,x)[0]==0).all())
            self.assertTrue((score.score(np.zeros_like(x),q,x)[0]==.5).all())
        with self.assertRaises(ValueError):
            blind.material({k:a for k in blind.KEYS})

    def test_randomization_enumeration(self):
        for v in [[-4,-3,2,8,0],[-7,9,5],[-3,2],[0]*7,[3]*8]:
            expected = np.mean([np.dot(v,k)>=sum(v) for k in itertools.product((-1,1),repeat=len(v))])
            self.assertEqual(score.exact(v),expected)
        with self.assertRaises(ValueError):
            score.exact([.5,2])

    def test_multiple_comparisons(self):
        items = [dict(p=k) for k in (.02,.04,.011,.5)]
        score.holm(items)
        self.assertEqual([d["adjusted"] for d in items],[.06,.08,.044,.5])


if __name__=="__main__":
    unittest.main()
