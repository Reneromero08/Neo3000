"""Tests without any weights, prompts, VM or network."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import design
import exact
import review
import score
import witness

DIGITS=None


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x,cls.t,cls.d=design.sample(bytes(32),DIGITS.read_bytes())
        cls.rng=np.random.default_rng(3319)
        cls.pair=cls.x[:,:14].reshape(256,2,7,16)
        cls.y=cls.pair[:,:,[1,3]]
        cls.cues=np.take_along_axis(cls.x[:,14:],cls.t[:,5:,None],axis=1)
        cls.m,cls.base=score.classic(cls.pair,cls.cues)

    def test_material(self):
        design.verify(self.x,self.t,self.d)
        self.assertEqual(len(set(self.t[:,2:4].ravel())),192)
        self.assertRaises(ValueError,design.sample,bytes(32),b"changed")

    def test_protocol_tamper(self):
        for slot in [0,1,2,3,5,8,11,15]:
            x=self.x.copy()
            x[0,slot]*=-1
            with self.assertRaises(ValueError):
                design.verify(x,self.t,self.d)

    def test_current_and_recency_cannot_bind(self):
        for y in (self.base["current"],np.repeat(self.y[:,:,1:2,:],3,2)):
            self.assertTrue((score.pair_scores(y,self.y)["key"]==.5).all())

    def test_inversion_and_kv(self):
        for m in ("raw_lookup","signed_kv"):
            self.assertTrue((score.pair_scores(self.base[m],self.y)["key"]==1.).all())

    def test_collision(self):
        np.testing.assert_array_equal((self.m[:,0]==self.m[:,1]).all((1,2)),self.t[:,0]<64)
        z=score.pair_scores(self.base["original"],self.y)
        self.assertTrue((z["key"][self.t[:,0]<64]==.5).all())

    def test_matched_strength(self):
        for g in range(128):
            rows=self.x[self.t[:,0]==g,4:7]
            np.testing.assert_allclose(rows[0]@rows[0].T,rows[1]@rows[1].T,rtol=0,atol=1.e-14)

    def test_gate(self):
        idx=self.rng.integers(64,size=(2400,64))
        self.assertFalse(score.gate(np.zeros(64),idx,6)["passed"])
        self.assertTrue(score.gate(np.ones(64),idx,6)["passed"])
        self.assertEqual(score.exact(np.array([1.,0.,-1.]))["p"],.75)
        self.assertFalse(score.gate(-np.ones(64),idx,6)["passed"])

    def test_dyadic(self):
        x=np.eye(16)[0]
        for v,expected in ((0.,.5),(5.e-11,.5),(2.e-10,1.),(-1.,0.)):
            self.assertEqual(exact.outcome(x*v,x,-x),expected)
        self.assertRaises(ValueError,score.decision,np.array([np.nan]))

    def test_integer_limit(self):
        w=np.array([[2**26]],np.int64)
        a=np.array([[2**26]],np.int64)
        z,e=witness.product(a,w)
        self.assertEqual(int(z[0,0])*2**int(e[0,0]),2**52)
        self.assertRaises(ValueError,witness.product,a+1,w)

    def test_order_and_donor(self):
        bank=np.zeros((256,18,16))
        bank[:,:2]=self.y[:,0]
        bank[:,2:6]=self.y.reshape(256,4,16)
        for i,t in enumerate(self.t):
            for r in (0,1):
                for j,q in enumerate(t[5:]):
                    k=6+6*r+2*q
                    bank[i,k]=self.y[i,r,min(j,1)]
                    bank[i,k+1]=self.y[i,1-r,min(j,1)]
        order=self.rng.permutation(4608)
        o=bank.reshape(-1,16)[order]
        a,b,z=score.arrange(self.t,o,order)
        self.assertTrue((score.pair_scores(z[:,:,:,0],self.y)["key"]==1).all())
        self.assertTrue((score.pair_scores(z[:,:,:,1],self.y)["key"]==0).all())
        self.assertRaises(ValueError,score.arrange,self.t,o,np.zeros_like(order))
        ans=score.analyze(self.x,self.t,{k:o for k in score.ROUTES},order,
                          dict(history=[dict(distances=np.ones((2,9))) for _ in range(256)]))
        self.assertTrue(ans["addressed"] and ans["recency"])
        self.assertEqual(exact.verify(self.x,self.t,order,{"j_residual":o},ans)["j_residual"],4608)


class Locked(unittest.TestCase):
    def test_wrong_key(self):
        self.assertRaises(ValueError,review.truth,bytes(32),DIGITS.read_bytes())

    def test_counterfeit_state(self):
        n=review.read(design.path("native.json"))
        n["history"][1]["terminal"][4][1][0]="00"
        self.assertRaises(ValueError,review.checks,n)

    def test_replay(self):
        review.main(DIGITS)


if __name__=="__main__":
    DIGITS=Path(sys.argv.pop(1))
    unittest.main()
