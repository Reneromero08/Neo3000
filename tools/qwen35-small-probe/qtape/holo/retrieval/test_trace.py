"""Trace-only controls use synthetic orders and the same deterministic image transform."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import trace_review as r
import trace_score as s

DIGITS=None


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw=DIGITS.read_bytes()
        cls.x,cls.tags=r.td.build(bytes(32),raw,bytes(range(32)))
        _,past,_=r.design.sample(bytes(range(32)),raw)
        cls.seen=set(past[:,2:4].ravel())

    def test_sources(self):
        r.td.validate(self.x,self.tags)
        self.assertFalse(self.seen & set(self.tags[:,2]))
        z=self.x.copy()
        z[7,17]*=-1
        self.assertRaises(ValueError,r.td.validate,z,self.tags)

    def test_randomized_pairs(self):
        rng=np.random.default_rng(462)
        o=rng.permutation(1728)
        # Only the transmitted paired histories matter for the decision.
        z=self.x[:,[1,8,15]]
        data=np.repeat(z[:,:,None,:],3,axis=2)
        bank=data.reshape(-1,16)[o]
        ans=s.analyze(self.x,self.tags,o,dict(j_residual=bank,dense_residual=bank,
                      j_linear=bank,dense_linear=bank),{})
        self.assertTrue(ans["passed"])
        for k in ("current","original","unpatched"):
            self.assertEqual(ans["results"][k]["accuracy"][0],.5)
        self.assertEqual(ans["results"]["signed_kv"]["accuracy"][0],1.)
        self.assertEqual(ans["results"]["j_residual"]["nearest"][0][0],1.)
        # Reverse positive and negative only in the second interference condition.
        q=data.copy()
        use=self.tags[:,1]==1
        q[use]=q[use][:,[0,2,1]]
        bad=q.reshape(-1,16)[o]
        ans=s.analyze(self.x,self.tags,o,dict(j_residual=bad,dense_residual=bank,
                      j_linear=bad,dense_linear=bank),{})
        self.assertFalse(ans["passed"])
        self.assertEqual(ans["flips"]["residual"],96)

    def test_squared_matching(self):
        rng=np.random.default_rng(4433)
        z=rng.normal(size=(96,2,2,48))
        regular=np.sum((z[:,0]-z[:,1])**2,axis=(1,2))
        crossed=np.sum((z[:,0]-z[:,1,::-1])**2,axis=(1,2))
        np.testing.assert_allclose(2*s.contrast(z),crossed-regular,atol=1.e-12)
        np.testing.assert_allclose(s.contrast(z),s.contrast(z+z[:,:,:1]),atol=1.e-12)


class Evidence(unittest.TestCase):
    def test_sham_tamper(self):
        a=r.read(r.file("native.json"))
        a["history"][0]["witness"][0][0]="00"
        self.assertRaises(ValueError,r.branches,a["history"])

    def test_replay(self):
        r.main(DIGITS)


if __name__=="__main__":
    DIGITS=Path(sys.argv.pop(1))
    unittest.main()
