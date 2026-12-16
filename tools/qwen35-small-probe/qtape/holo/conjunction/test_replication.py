"""Public fixtures only. No access to a replication seed, worker or guest."""
import unittest
import json
import numpy as np
import replicate as r


class Test(unittest.TestCase):
    def setUp(self):
        self.g=np.random.default_rng(11)
        self.x=self.g.normal(size=(32,8,16))
        self.ok=np.ones((32,8),bool)
        self.q=self.g.normal(size=(32,8,64,16))
        self.ix=self.g.integers(32,size=(1024,32))

    def test_symmetry(self):
        a=self.g.normal(size=(256,2,16))
        y=r.tr.combine(a)
        z=r.tr.combine(a[:,::-1])
        np.testing.assert_array_equal(y[:,2],z[:,3])
        np.testing.assert_array_equal(y[:,0],a[:,0])
        np.testing.assert_array_equal(y[:,1],a[:,1,::-1])

    def panel(self,a,b):
        inputs=np.stack((a,r.frames.flip(b)),2)
        y=r.tr.combine(inputs).reshape(32,8,4,16)
        out=r.compare(self.x,self.ok,y,self.x,self.q,self.ix)
        json.dumps(out,allow_nan=False)
        return out

    def test_null(self):
        out=self.panel(self.x,self.x)
        self.assertFalse(out['gates']['first'])
        self.assertEqual(out['law']['gains']['first']['p'],1.)
        self.assertEqual(out['late']['scores']['mean']['points'],16384.)

    def test_complementary(self):
        err=self.g.normal(size=self.x.shape)
        out=self.panel(self.x+err,self.x-err)
        self.assertTrue(all(out['gates'].values()))
        self.assertEqual(out['original_order'],out['odd_only_order'])

    def test_missing(self):
        self.ok[:4]=False
        out=self.panel(self.x,self.x)
        self.assertFalse(out['gates']['coverage'])
        self.assertEqual(out['law']['scores']['mean']['mean'],.875)
        self.assertEqual(out['late']['scores']['zero']['mean'],.4375)
        self.assertEqual(out['law']['scores']['raw']['mean'],1.)

    def test_zero_truth(self):
        self.q[:]=0
        credit,counts=r.empirical(self.x,self.x,self.q,self.ok)
        self.assertEqual(credit.sum(),8192.)
        self.assertEqual(counts['truth'],16384)

    def test_spent_physical(self):
        c=r.c
        data,labels=c.scenes(bytes.fromhex(c.read('opening.json')['scene']))
        _,t,end,trace,_=c.live(data)
        report,x,raw,_=r.analyse.physical(c.p.split(data),labels,t,end,trace)
        self.assertTrue(all(report['gates'].values()))
        self.assertTrue(np.array_equal(x[:,2],r.frames.flip(x[:,3])))
        packet,ix,ok=r.grid(t,end,bytes(32))
        self.assertEqual(len(packet),131072)
        j=np.frombuffer(packet,'<f8').reshape(256,2,32)[np.argsort(ix)]
        np.testing.assert_array_equal(j[:,0],end.reshape(32,6,8,32)[:,2].reshape(256,32))
        self.assertFalse(j[~ok.ravel()].any())
        t['status'][8,0]=0 if t['status'][8,0] else 2
        with self.assertRaisesRegex(ValueError,'Q24'):
            r.grid(t,end,bytes(32))

    def test_masks(self):
        paths=r.tr.masks('read',dict(source='abc',pads='def'))
        self.assertIn('models',paths)
        self.assertIn('relay/'+r.NAME+'-trace.npz',paths)
        self.assertIn('bin/g-f174src-abc',paths)
        self.assertNotIn(r.tr.FIT,paths)
        self.assertIn(r.tr.FIT,r.tr.masks('live',{}))


if __name__=='__main__':
    unittest.main()
