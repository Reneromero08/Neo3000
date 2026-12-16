"""Synthetic public controls. No weights from a trained model."""
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1]/'receiver')]
import operate as o
from test_continuation import example
import continuation as core


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w={k:v.astype(float) for k,v in example(172)[0].items()}
        rng=np.random.default_rng(123)
        cls.raw=[o.camera(rng.normal(size=(4,16)),rng.normal(size=(16,768))*.04) for _ in range(4)]
        cls.a=[core.prefix(cls.w,v.reshape(-1,768),0).reshape(v.shape) for v in cls.raw]
        cls.b=[o.fifth(core,cls.w,x) for x in cls.a]

    def test_physical(self):
        s,e,g,h,y=o.trial(core,self.w,self.a,self.b)
        self.assertEqual(g,0.)
        self.assertLess(e,1e-12)
        self.assertGreater(abs(s['active']).min(),0.)
        z=o.verify(core,self.w,self.raw,self.a,self.b,s,h,y)
        self.assertLess(max(z.values()),1.e-10)

    def test_fifth_is_nonlinear(self):
        s=o.trial(core,self.w,self.a,self.b)[0]
        self.assertGreater(abs(s['active']-s['pre5']).max(),1.e-6)
        self.assertGreater(abs(s['active']-s['left']*s['right']).max(),1.e-6)

    def test_cut(self):
        for cut in ('left','right'):
            z=o.mix(*self.a[:3],cut)
            self.assertTrue(np.array_equal(z[:,0],z[:,1]))
        with self.assertRaises(ValueError):
            o.mix(*self.a[:3],'wrong')

    def test_row(self):
        x=[v.copy() for v in self.a]
        x[0][1:]=0.
        h=o.mix(*x[:3])
        self.assertTrue(np.array_equal(h[0],o.mix(*self.a[:3])[0]))
        self.assertEqual(abs(o.delta(h)[1:]).max(),0.)

    def test_pair_flip(self):
        x,u,y=self.a[:3]
        score=o.mix(x,u,y)
        for v in (o.mix(x[:,::-1],u,y),o.mix(x,u[:,::-1],y),o.mix(x,u,y[:,::-1])):
            np.testing.assert_allclose(score,v[:,::-1],atol=1e-14,rtol=0)


if __name__=='__main__':
    unittest.main()
