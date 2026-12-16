import unittest
import itertools
import numpy as np
import engine as e
import loans
import score
import study as s


class TestDecision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = {k:str(i+1)*64 for i,k in enumerate(('image','world','noise','pads'))}
        cls.x = s.image(cls.keys['image'])
        cls.p = e.raw(cls.x)
        cls.z = cls.x/524288
        cal = e.calibrate(cls.z,cls.p)
        cls.h = e.hypotheses(cls.x,cls.z,cls.z,dict(j=cal,linear=cal))

    def test_exact(self):
        for x in (self.x,-self.x,self.x*0):
            np.testing.assert_array_equal(e.raw(x),score.exact(x))

    def test_joint(self):
        m = e.plan(self.p)
        self.assertTrue((m[:,:4]==[0,1,3,2]).all())
        g = score.losses(self.p)
        self.assertTrue((g[:,2,:3]==0).all())
        self.assertTrue((g[:,2,3]>0).all())

    def test_erasure(self):
        for a,b in itertools.product((-1,0,1),repeat=2):
            r = np.zeros((8,2),dtype=int)-1
            r[2] = [a,b]
            m = np.zeros(8,int)
            m[2] = 3
            v,alive = e.read(self.p[0],m,r)
            q,ref = score.reference(self.p[0],r)
            np.testing.assert_array_equal(alive,ref)
            np.testing.assert_array_equal(v,q)
            self.assertEqual(int(alive[2].sum()),2**((a<0)+(b<0)))
            self.assertEqual(bool((e.release(v)[2]<0).any()), a<0 or b<0)

    def test_refuse(self):
        for mask,r in [(3,-1),(0,1),(-1,-1),(2,2)]:
            with self.assertRaises(ValueError):
                e.read(self.p[0],np.full(8,mask),np.full((8,2),r))
        with self.assertRaises(ValueError):
            e.neural(self.z*np.nan,dict(reliability=[.8]*10))
        bad = self.p.copy()
        bad[0,0,0,0] = np.inf
        with self.assertRaises(ValueError):
            e.plan(bad)

    def test_wire(self):
        called = []
        x = self.x[0]
        _,_,_,u,t,forward = loans.job(x,lambda a:called.append(a.copy()))
        forward(u)
        self.assertFalse(called)
        forward(t[0,1:9,:16])
        self.assertEqual(len(called),1)
        forward(np.zeros_like(x))
        with self.assertRaises(ValueError):
            forward(x)
        with self.assertRaises(ValueError):
            loans.job(x,lambda a:None)[-1](x)
        _,_,_,u,t,f = loans.job(x,lambda a:None)
        f(u)
        t[0,1,1] ^= 1
        with self.assertRaises(ValueError):
            f(t[0,1:9,:16])
        with self.assertRaises(ValueError):
            loans.unpack(x)

    def test_counterfactual(self):
        other = dict(self.keys,world='a'*64,noise='b'*64)
        self.assertEqual(s.envelope('first',self.keys,{}),s.envelope('first',other,{}))
        m = e.choose(self.h)
        r = s.reports(self.keys,m)
        alt = s.reports(other,m)
        self.assertFalse(np.array_equal(r,alt))
        for row in r:
            np.testing.assert_array_equal(row,loans.unpack(loans.pack(row)))
        a = e.finish(self.h,m,r)
        self.assertFalse(np.array_equal(a['j'],e.finish(self.h,m,alt)['j']))
        alt = r.copy()
        alt[:,:,1,:] = -1
        np.testing.assert_array_equal(a['j'],e.finish(self.h,m,alt)['j'])
        m[0,0,0] ^= 1
        with self.assertRaises(ValueError):
            e.finish(self.h,m,r)

    def test_dry_score(self):
        m = e.choose(self.h)
        r = s.reports(self.keys,m)
        out = e.finish(self.h,m,r)
        def dry():
            return score.evaluate(self.x,s.states(self.keys)[0],dict(self.h,masks=m),out,r)
        result = dry()
        self.assertEqual(result['questions'],32768)
        self.assertGreater(result['matched_certs'],0)
        out['certified'][0,0,0] ^= 1
        with self.assertRaises(ValueError):
            dry()


if __name__=='__main__':
    unittest.main()
