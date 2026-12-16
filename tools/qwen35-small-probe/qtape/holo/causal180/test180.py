import unittest
import numpy as np
import score180 as s
from trial import e,wire


class Test180(unittest.TestCase):
    def test_harmonics(self):
        a,b = e.SIGNS.T
        np.testing.assert_array_equal(s.contrast(3+2*a-7*b+4*a*b),[2,4])
        np.testing.assert_array_equal(s.contrast(1+2*a+3*b),[2,0])

    def test_wire_corruption(self):
        j = np.random.default_rng(3).normal(size=(8,32))
        chunks = wire.split(j)
        self.assertEqual(wire.join(chunks).tobytes(),j.tobytes())
        chunks[0,1,1,1] ^= 1
        with self.assertRaises(ValueError):
            wire.join(chunks)

    def test_calibration(self):
        self.assertEqual(s.tail(0,0),1)
        self.assertEqual(s.tail(3,4),5/16)
        np.testing.assert_array_equal(s.signs(np.array([-2e-8,1e-8,2e-8])),[-1,0,1])

    def test_positive_and_bypass(self):
        rng = np.random.default_rng(1772)
        x = rng.normal(size=(128,2,16))
        axes = np.broadcast_to(np.eye(16)[:2],(128,2,16))
        y = s.arithmetic(x,axes)
        a,b = e.SIGNS.T
        def table(y):
            return y[...,0,None]*a+y[...,1,None]*(a*b)
        clean = table(y)
        k,v = y.copy(),y.copy()
        k[:,:,1] = y[:,::-1,1]
        v[:,:,0] = y[:,::-1,0]
        blank = np.zeros_like(clean)
        def run(static):
            rows = [clean,table(k),table(v),clean[:,::-1],static,blank,blank,clean]
            raw = np.stack(rows,axis=1).reshape(32,4,8,2,4).swapaxes(1,2)
            return s.score(raw,x,axes,x)
        self.assertEqual(run(blank)['verdict'],'pass')
        self.assertEqual(run(clean)['verdict'],'reject')


if __name__=='__main__':
    unittest.main()
