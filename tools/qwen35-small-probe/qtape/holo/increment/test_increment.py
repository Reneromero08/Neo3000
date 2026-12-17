import copy
import json
import os
import unittest

import numpy as np

import attention
import audit
import contact
import evaluate
import patch


class TestIncrement(unittest.TestCase):
    def test_reversibility(self):
        rng=np.random.default_rng(174)
        for n in (1,2,31):
            centers=rng.integers(0,17,(n,4,16),dtype='u1')
            x=rng.integers(0,17,(1,4,16),dtype='u1')
            old=x.copy()
            old[:,3]=0
            before=patch.full(old,centers)
            after=patch.full(x,centers)
            blank=patch.distances(old[:,3],centers[:,3])[0]
            for how in ('direct','borrow','global'):
                for val in (0,65535,1971):
                    tape=np.full(n,val,'<u2')
                    slot=int(how=='global')
                    src=before[slot][0].copy()
                    args=x[0,3],centers[:,3],blank,how,tape
                    self.assertEqual(patch.change(src,*args),n*(2 if how=='borrow' else 1))
                    np.testing.assert_array_equal(src,after[slot][0])
                    self.assertTrue(np.all(tape==val))
                    patch.change(src,*args,reverse=True)
                    np.testing.assert_array_equal(src,before[slot][0])
                    self.assertTrue(np.all(tape==val))

    def test_limits(self):
        a=np.full((1,4,16),16,dtype='u1')
        self.assertEqual(patch.full(a,a)[0].item(),65532)
        self.assertEqual(patch.full(a,0*a)[1].item(),16384)
        with self.assertRaises(ValueError):
            patch.parts(np.full((1,64),17,dtype='u1'))

    def test_dirty_faults(self):
        q=np.zeros(9,dtype='<u2')
        owner=np.arange(9,dtype='<u2')
        args=np.ones(16,dtype='u1'),np.zeros((9,16),dtype='u1'),q.copy()
        with self.assertRaises(ValueError):
            patch.change(q,*args,'borrow',q)
        patch.change(q,*args,'disable',owner)
        self.assertTrue(np.all(q==0))
        damaged=q.copy()
        patch.change(damaged,*args,'corrupt',owner)
        patch.change(q,*args,'direct')
        self.assertNotEqual(damaged[0],q[0])
        self.assertEqual(owner[0],1)

    def test_mix(self):
        rng=np.random.default_rng(765)
        q,k1,v1,k2,v2=rng.standard_normal((5,4,12,32))
        weights=np.exp(np.stack([(q*k).sum(-1) for k in (k1,k2)],axis=-1)/np.sqrt(32))
        weights/=weights.sum(-1,keepdims=True)
        ref=weights[:,:,:1]*v1+weights[:,:,1:]*v2
        np.testing.assert_allclose(attention.mix(q,(k1,v1),(k2,v2)),ref.reshape(4,384),
                                   atol=3e-7,rtol=3e-7)

    def test_exact(self):
        a=np.zeros((1,384),dtype='f')
        b=a.copy()
        b[0,0]=-0.
        self.assertFalse(attention.match(a,b)[0])
        with self.assertRaises(ValueError):
            evaluate.classify(np.full((300,10),np.inf))

    @unittest.skipUnless(os.environ.get('DIGITS'),'local image data')
    def test_rebuild(self):
        self.assertEqual(contact.manifest(),json.loads((contact.HERE/'manifest.json').read_bytes()))

    @unittest.skipUnless(contact.PUBLIC.exists(),'requires capture')
    def test_corrupt_record(self):
        d=json.loads(contact.PUBLIC.read_bytes())
        audit.audit(d)
        for domain,k in [('native','restored'),('native','corruption_detected'),('score','pixel_correct'),
                         ('mini','upper_bytes'),('service','peak')]:
            b=copy.deepcopy(d)
            b[domain][k]=0
            with self.assertRaises(ValueError):
                audit.audit(b)


if __name__=='__main__':
    unittest.main()
