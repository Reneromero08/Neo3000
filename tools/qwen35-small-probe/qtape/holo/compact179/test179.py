import sys
import unittest
import numpy as np
import custody179 as s
from custody179 import c,fit
sys.path.insert(0,str(s.HERE.parent/'jonly'))
import channel


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank,_ = fit.fitbank()
        rng = np.random.default_rng(179)
        cls.j,cls.z = rng.normal(size=(8,32)),rng.normal(size=(8,16))

    def test_grad(self):
        x,y = self.j,self.z
        k = x[:3].copy()*.2
        d = x[3:6]*.1
        h = 1.e-5
        a,b = [fit.solve(k+sign*h*d,x,y)[0] for sign in (1,-1)]
        self.assertAlmostEqual((a-b)/(2*h),np.sum(fit.solve(k,x,y)[1]*d),places=7)

    def test_exact(self):
        b = self.bank
        self.assertEqual({k:v.nbytes for k,v in b.items()},c.SIZES)
        t = fit.get('jonly-178-fit','kernel')
        full = t[:-12].reshape(248,48)
        self.assertEqual(c.expand('exact',b['exact'])[0].tobytes(),full.tobytes())
        d,p = c.read(self.j,self.z,b)
        orig = channel.blend(self.z,channel.direction('kernel',channel.unit(self.j),full,2.),.75)
        for i in [0,1]:
            self.assertEqual(d[i].tobytes(),orig.tobytes())
            self.assertEqual(p[i].tobytes(),p[0].tobytes())
        with self.assertRaises(ValueError):
            fit.integers(np.array([[1.,2.**-50]]))
        with self.assertRaises(ValueError):
            c.expand('half',b['half'].copy())

    def test_isolation(self):
        d,_ = c.read(self.j,self.z,self.bank)
        other = dict(self.bank,half=self.bank['refined'])
        alt,_ = c.read(self.j,self.z,other)
        self.assertEqual([k for k,a,b in zip(c.ALL,d,alt) if not np.array_equal(a,b)],['half'])

    def test_wire(self):
        parts = c.split(self.j)
        self.assertEqual(c.join(parts).tobytes(),self.j.tobytes())
        parts[0,1,0,0] ^= 1
        with self.assertRaises(ValueError):
            c.join(parts)
        data = [t[:,1:9,:16].copy() for _,_,_,_,t,_ in c.install_jobs(self.bank,[])]
        loaded = c.install(data,self.bank)
        for name in c.LOADED:
            self.assertEqual(loaded[name].tobytes(),self.bank[name].tobytes())
        for index in (0,-1):
            data[index].flat[index] ^= 1
            with self.assertRaises(ValueError):
                c.install(data,self.bank)
            data[index].flat[index] ^= 1


if __name__=='__main__':
    unittest.main()
