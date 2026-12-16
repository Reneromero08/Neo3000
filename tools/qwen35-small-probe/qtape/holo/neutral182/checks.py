import unittest
import numpy as np
import json
import blind182 as b
import experiment as e
from qualify import operation


class Public(unittest.TestCase):
    def test_rehearsal(self):
        a=b.data('dry')
        v=b.data('cal')
        x=b.frames()
        for k in 'ADB':
            self.assertEqual(a[k].tobytes(),v[k][:64].tobytes())
        ps,_,r=b.frozen()
        self.assertEqual(b.sha(b.packet(x=x[:512],**ps)),b.meta('dry')['packet'])
        seen=[]
        jobs=[b.audit.loans.job(t,seen.append) for t in x[:64].reshape(8,8,16)]
        trace,_=b.audit.cw.boot(b.meta('dry')['events'][0],bytes([71])*8192,182302,8,0,jobs,None)
        self.assertEqual(len(trace),24)
        self.assertEqual(np.stack(seen).tobytes(),x[:64].tobytes())
        for i in range(8):
            row={k:t[i] for k,t in a.items()}
            self.assertEqual(e.hash_row(row),b.meta('dry')['seals'][i])
            out=e.project({k:row[k] for k in 'ADB'},ps)
            for name,pred in out.items():
                self.assertLess(np.max(abs(pred-row[name])),1e-10)
        self.assertEqual(r['selected'],256)

    def test_pilot(self):
        d=json.loads((b.ROOT/'lab/neo-infinity-qual-181-design.json').read_bytes())
        self.assertEqual(b.audit.stage('pilot',b.pilot.smoke(),[d['packet']])['loans'],10)

    def test_axes(self):
        x=b.frames()[:768]/524288.
        self.assertTrue(np.array_equal(x[384:],np.roll(x[:384],8,axis=1)))
        self.assertLess(np.max(abs(x.T@x/768-np.eye(16)/16)),1e-7)
        g=np.random.default_rng(18)
        q=g.normal(size=(256,2,8))
        v=b.evaluate.questions(x[:512],q)
        self.assertEqual(v.shape,(2,256,2,2))
        s=b.evaluate.test(np.array([-1,1,0,1,1]),.1)
        self.assertEqual(s['p'],5/16)
        self.assertFalse(s['passed'])

    def test_order(self):
        x=np.eye(16)
        u=np.roll(x,4,1)
        v=-x
        self.assertFalse(np.allclose(operation('B',operation('D',x,u),v),
                                     operation('D',operation('B',x,v),u)))
        t=np.zeros((8,32))
        a=b.audit.wire.split(t)
        a[0,0,0,0]^=1
        with self.assertRaises(ValueError):
            b.audit.wire.join(a)


if __name__=='__main__':
    unittest.main()
