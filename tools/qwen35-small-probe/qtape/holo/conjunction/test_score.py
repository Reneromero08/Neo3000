"""Test score attribution without a service or model weights."""
from pathlib import Path
import sys
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import score as s


class Tests(unittest.TestCase):
    def setUp(self):
        self.t=np.tile([[1,-1],[-1,1]],(64,1,1))
        self.scenes=np.arange(64)%32
        self.ok=np.arange(64)<32
        self.perm=np.random.default_rng(172).permutation(128)

    def call(self,which=None):
        a=self.t[self.ok,0,:,None]
        b=self.t[self.ok,1,None,:]
        y=a*b
        vals={k:np.zeros_like(y,float) for k in s.op.TAGS}
        vals.update(active=y,left=np.broadcast_to(a,y.shape),right=np.broadcast_to(b,y.shape))
        if which=='flip':
            for k in ('left','right'):
                vals[k]=-vals[k]
        if which=='leak':
            vals['cut_left']=y
        if which=='shallow':
            vals['pre5']=y
        if which=='one':
            vals['active']=vals['left']
        data=np.stack([vals[k].ravel() for k in s.op.TAGS],1)[self.perm]
        return s.evaluate(data,self.perm,self.t,self.scenes,self.ok,{})

    def test_missing(self):
        d=self.call()
        self.assertTrue(d['directional'])
        self.assertEqual(d['scores']['active']['available']['rate'],1)
        self.assertEqual(d['scores']['active']['all']['rate'],.5)
        self.assertEqual(d['scores']['cut_left']['all']['rate'],.25)
        self.assertEqual(d['orientation']['joint_and_factors'],32)

    def test_cancellation(self):
        d=self.call('flip')
        self.assertFalse(d['directional'])
        self.assertEqual(d['orientation']['perfect_despite_reversal'],32)
        self.assertEqual(d['orientation']['joint_and_factors'],0)

    def test_leak(self):
        d=self.call('leak')
        self.assertFalse(d['directional'] or d['cut_zero'])

    def test_bypass(self):
        d=self.call('shallow')
        self.assertFalse(d['incremental'])
        self.assertTrue(d['directional'])

    def test_unilateral(self):
        d=self.call('one')
        self.assertFalse(d['directional'])
        self.assertEqual(d['scores']['active']['available']['rate'],.5)

    def test_ties(self):
        self.assertEqual(s.sign(np.array([-1.e-8,0.,1.e-8,2.e-8,-2.e-8])).tolist(),[0,0,0,1,-1])


if __name__=='__main__':
    unittest.main()
