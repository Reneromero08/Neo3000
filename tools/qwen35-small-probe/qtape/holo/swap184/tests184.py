"""Rehearsal uses only already opened 183 data."""
import unittest
from unittest.mock import patch
import numpy as np
import study184 as b
import score184 as s
import wire183
from heads184 import read,op,prev


class Public(unittest.TestCase):
    def test_draw(self):
        key={tag:str(18410+i) for i,tag in enumerate('sphere stroke radius private'.split())}
        with patch.object(b,'meta',return_value=key):
            x=b.cues()
            u=b.private()
        self.assertEqual(x.shape,(512,16))
        np.testing.assert_array_equal(x[:256],np.roll(x[256:],8,axis=1))
        np.testing.assert_array_equal(u[:,:,::2],u[:,:,1::2])

    def test_score(self):
        a=wire183.data('relay')
        u=prev.late()[1]
        x=prev.cues()[:256]/524288.
        r=s.score(x,u,a,a)
        for k,key in [('SR','DB'),('RS','BD')]:
            self.assertEqual(r['relays']['original_'+k]['table'],prev.meta('result')['relay'][key]['table'])
        self.assertFalse(r['gates']['advantage'])
        self.assertFalse(r['gates']['order'])
        v=dict(a,z=-a['z'])
        with self.assertRaises(ValueError):
            s.score(x,u,a,v)

    def test_swap(self):
        a=wire183.data('relay')
        v=s.by_operation(a,True)
        self.assertIs(v['Danswer'],a['Banswer'])
        self.assertIs(v['Banswer'],a['Danswer'])
        self.assertIs(v['z'],a['z'])
        z=a['z'][0]
        u=prev.late()[1][0,0]
        self.assertGreater(np.linalg.norm(op('R',z,u)-op('S',z,u)),.1)
        self.assertEqual(b.audit.apply,b.g.apply)

    def test_exact(self):
        self.assertFalse(s.test(np.zeros(128),.1)['passed'])
        self.assertEqual(s.test(np.ones(128),.1)['p'],2**-128)
        self.assertFalse(s.test(np.full(128,.099),.1)['passed'])


if __name__=='__main__':
    unittest.main()
