import inspect
import unittest
from unittest.mock import patch
import numpy as np
import capture
import blind181 as b
import score181 as s
import audit181 as a
import prepare as p
import receiver181 as f
import fit181


class Qualify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blob=b.frozen()
        cls.weights=f.unpack(cls.blob)

    def test_derivative(self):
        g=np.random.default_rng(24)
        x,c,target,_=fit181.sample(g,51)
        w=[v.copy() for v in self.weights]
        gradients=fit181.gradients(w,x,c,target)
        def loss():
            return .5*np.mean((f.forward(w,x,c)[0]-target)**2)
        for t,grad in zip(w,gradients,strict=True):
            u=g.standard_normal(t.shape)
            u/=np.linalg.norm(u)
            t+=1.e-6*u
            plus=loss()
            t-=2.e-6*u
            minus=loss()
            t+=1.e-6*u
            self.assertAlmostEqual(float(np.sum(u*grad)),float((plus-minus)/2e-6),8)

    def test_reference(self):
        g=np.random.default_rng(19)
        v,_=p.late(g,p.generate(g,3,1))
        for q in v:
            z=p.f.unit(g.standard_normal((8,16)))
            actual=f.read(z,q,self.weights)
            compare=a.reference(z,q,self.blob)
            for k in actual:
                np.testing.assert_allclose(actual[k],compare[k],atol=1e-12,rtol=0)
            flipped=q.copy()
            flipped[4:,:8]*=-1
            wrong=f.read(z,flipped,self.weights)
            np.testing.assert_array_equal(wrong['states'],actual['states'])
            np.testing.assert_allclose(wrong['margins'][0],actual['margins'][-1],atol=1e-14,rtol=0)
            q[:4]*=0
            with self.assertRaises(ValueError):
                f.read(z,q,self.weights)

    def test_known_utility_and_null(self):
        rng=np.random.default_rng(181023)
        n=64
        x=p.f.unit(rng.normal(size=(n,8,16)))
        axes=p.generate(rng,n,n)
        q,first=p.late(rng,axes)
        data=[f.read(v,k,self.weights) for v,k in zip(x,q,strict=True)]
        rows=dict(margins=np.stack([o['margins'] for o in data]),rotation=np.zeros((n,8,2)),linear=x,z=x)
        def evaluate():
            return s.route(rows,axes.reshape(-1,2,16),first.ravel(),x.reshape(-1,2,16))
        self.assertTrue(evaluate()['passed'])
        rows['margins'][:,0]=rows['margins'][:,4]
        rows['margins'][:,3]=rows['margins'][:,4]
        self.assertFalse(evaluate()['passed'])

    def test_controller_fail_closed(self):
        sig=inspect.signature(capture.publish)
        with self.assertRaises(TypeError):
            sig.bind(None,None,{},arrays={})
        sig.bind(None,None,{},weight_hashes={})
        with self.assertRaises(ValueError):
            f.unpack(self.blob.tobytes()[:-8])
        with self.assertRaises(ValueError):
            b.bind('bad',[],[])

    def test_counts(self):
        r=s.test(np.array([1,1,0,1,-1]))
        self.assertEqual(r['p'],5/16)
        self.assertEqual(r['gain'],.4)
        self.assertEqual(s.test(np.zeros(25))['p'],1.)

    def test_wire(self):
        x=np.random.default_rng(912).normal(size=(8,32))
        v=a.wire.split(x)
        self.assertEqual(a.wire.join(v).tobytes(),x.tobytes())
        v[1,2,0,5]^=1
        with self.assertRaises(ValueError):
            a.wire.join(v)


if __name__=='__main__':
    unittest.main()
