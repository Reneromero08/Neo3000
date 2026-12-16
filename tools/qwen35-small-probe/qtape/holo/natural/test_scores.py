"""Known-positive and deliberately wrong anonymous predictions. No challenge data."""
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import score as s
from score import d,w,rx


def mock(wrong=False):
    _,x=d.sample(bytes(32))
    j=np.random.default_rng(771).uniform(-.5,.5,(d.N,3,32,32))
    j[:,1]=j[:,0]
    taps={}
    rows=dict(single=x[:,2],zero=np.zeros((1,16)))
    for n in w.SIZES:
        label=np.stack([[w.probes(n,w.inputs(r,n,f)[2],i) for i in range(2)]
                        for f,r in enumerate(j)]).copy()
        if wrong:
            label[:,:,1]^=1
        addr=np.concatenate((label,label[:,:,:1]^1),axis=2)
        f=np.arange(d.N)[:,None,None,None]
        for seed in (0,1):
            key=str(seed)+"_"+str(n)
            taps["r"+key]=label.astype("u1")
            taps["v"+key]=np.rint(j[:,2][f,addr]*2**24).astype("<i4")
            rows["v"+key]=x[:,2][f,addr]
    order=np.random.default_rng(887).permutation(rx.ROWS)
    y=np.concatenate([rows[k].reshape(-1,16) for k in rx.LAYOUT])[order]
    b={"taps":taps,"outputs":dict(linear=y,residual=y),"order":dict(order=order)}
    return x,j,b


class Score(unittest.TestCase):
    def test_positive(self):
        z=s.adjudicate(*mock())
        self.assertTrue(z["mechanical"] and z["natural"])
        self.assertEqual(z["scalar_votes"],5760*14)
        self.assertEqual(z["levels"]["32/8192"]["image"]["versus_chance"]["p"],2**-48)

    def test_wrong_cue(self):
        z=s.adjudicate(*mock(True))
        self.assertTrue(z["mechanical"])
        self.assertFalse(any(z["gates"].values()))

    def test_exact_tamper(self):
        x,j,b=mock()
        b["taps"]["v0_4"][0,0,0,0,0]^=1
        with self.assertRaisesRegex(ValueError,"Q24"):
            s.adjudicate(x,j,b)

    def test_refuse_drift(self):
        x,j,b=mock()
        b["outputs"]["linear"][np.where(b["order"]["order"]==d.N*32)[0],0]+=1
        with self.assertRaisesRegex(ValueError,"origin"):
            s.adjudicate(x,j,b)

    def test_ties(self):
        np.testing.assert_array_equal(s.decision(np.array([-1,-1e-10,0,1e-10,1])),[0,.5,.5,.5,1])
        idx=np.zeros((50,48),int)
        self.assertEqual(s.compare(np.ones(48),1,idx)["p"],1.)
        self.assertEqual(s.compare(np.arange(48),46,idx)["negative"],46)


if __name__=="__main__":
    unittest.main()
