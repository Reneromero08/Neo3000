import unittest
import study183 as b
import station183
import fit183 as f
import score183 as s
from unittest.mock import patch
import numpy as np


class Rehearse(unittest.TestCase):
    def test_charts(self):
        p,_=b.frozen()
        v={k:x[1536:1544] for k,x in b.g.data('cal').items()}
        truth=f.forecast(v,p)
        for k,a in station183.project(v,p).items():
            np.testing.assert_allclose(a,truth[k],atol=1.e-10,rtol=0.)
        bad=dict(p,decoder=-p['decoder'])
        with self.assertRaises(ValueError):
            f.forecast(v,bad)

    def test_controls(self):
        a=b.g.data('relay')
        _,u=b.base.questions()
        x=b.base.cues()[:256]/524288.
        for k,r in s.relay(x,u,a,False).items():
            self.assertFalse(r['advantage'])
            for name,v in r['table'].items():
                self.assertAlmostEqual(v['mse'],b.g.meta('result')['chain'][k]['table'][name]['mse'])
        self.assertTrue(all(t['table']['arithmetic']['mse']==0
                            for t in s.relay(a['z'].reshape(-1,16),u,a,True).values()))
        with self.assertRaises(ValueError):
            s.relay(x,u,a,True)

    def test_draw(self):
        key={name:str(18340+j) for j,name in enumerate('sphere stroke radius query private'.split())}
        with patch.object(b,'meta',return_value=key):
            x=b.cues()/524288.
            q,u=b.late()
        self.assertTrue(np.array_equal(u[:,:,::2],u[:,:,1::2]))
        a={k+'pred':np.repeat(x[:,None],len(f.ARMS),axis=1) for k in f.TAGS}
        for z in a.values():
            z[:,5]=z[:,6]=.9*x
            z[:,1]=np.roll(x,1,axis=1)
            z[:,9]=np.roll(x,4,axis=0)
        for r in s.transfer(x,q,a).values():
            self.assertFalse(r['calibrated'])
            self.assertTrue(r['tests']['gain_sign']['passed'])
            self.assertFalse(r['tests']['own256_sign']['passed'])

    def test_exact(self):
        self.assertEqual(s.test(np.ones(128),.1)['p'],2**-128)
        self.assertFalse(s.test(np.zeros(256),0)['passed'])
        self.assertFalse(s.test(np.full(256,.009),.01)['passed'])


if __name__=='__main__':
    unittest.main()
