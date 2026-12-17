import json
import os
import unittest
import numpy as np

import audit
import build
import panel
import score as s
import language as text


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng=np.random.default_rng(507)
        cls.x=rng.normal(size=(s.N,s.D))
        cls.y=np.arange(s.N)%10
        cls.q=np.linalg.qr(rng.normal(size=(s.D,s.D)))[0]
        cls.draw=s.boot_indices(cls.y)

    @unittest.skipUnless(os.environ.get('DIGITS'),'requires local digit data')
    def test_sensor(self):
        x,y,ix=panel.data()
        self.assertEqual(len(set(ix)),s.N)
        self.assertLess(max(ix[:s.C]),min(ix[s.C:]))
        np.testing.assert_array_equal(np.bincount(y[:s.C]),[50]*10)
        np.testing.assert_array_equal(np.bincount(y[s.C:]),[30]*10)
        man=json.loads((panel.HERE/'manifest.json').read_bytes())
        for m,(_,width,_) in panel.MODELS.items():
            self.assertEqual(panel.sha(panel.inputs(m,'digits')),man['frames'][m])
            for a in panel.maps(x,width):
                np.testing.assert_allclose(a.astype(float)@a.T/(.01875**2*width),x@x.T,atol=1e-6)

    def test_rotation(self):
        g=s.geometry(self.x,self.x@self.q,self.y,self.draw)
        self.assertAlmostEqual(g['cka'],1)
        for path in g['aligned']:
            self.assertEqual(path['retrieval'][0],1)
        for path in g['permuted']:
            self.assertLess(path['retrieval'][0],0.1)

    def test_unseen(self):
        other=self.x.copy()
        other[s.C:]*=-1
        np.testing.assert_array_equal(s.project(self.x)[:s.C],s.project(other)[:s.C])
        np.testing.assert_array_equal(s.ridge(self.x,other),s.ridge(self.x,self.x))
        a,b=s.forecast(self.x,self.x),s.forecast(self.x,other)
        self.assertGreater(a['skill'],.99)
        self.assertLess(b['skill'],0)
        self.assertLess(a['shuffle_skill'],.1)

    def test_bypass(self):
        z=s.bypass(self.x,self.x[s.C:],self.y,self.draw)
        self.assertEqual((z['exact'],z['flips'],z['rel_l2']),(s.E,0,0))
        z=s.bypass(self.x,-self.x[s.C:],self.y,self.draw)
        self.assertEqual((z['exact'],z['rel_l2']),(0,2))
        self.assertGreater(z['flips'],250)

    def test_identity(self):
        z=s.standard(s.LABELS[self.y])
        c=s.classify(z,self.y,self.draw)
        self.assertEqual(c['accuracy'],[1,1,1])
        self.assertEqual(c['linear'],1)
        self.assertLess(c['permuted'],.4)

    def test_bounds(self):
        with self.assertRaises(ValueError):s.unit(np.zeros_like(self.x))
        with self.assertRaises(ValueError):s.project(np.ones_like(self.x))
        with self.assertRaises(ValueError):s.read_capture(panel.HERE/'manifest.json',1024)
        with self.assertRaises(ValueError):s.boot_indices(self.y*0)

    def test_text(self):
        docs=[b'A'+b' b'*n for n in [20,21,22,23]]
        raw=''.join(f'{i} {21+i} 0'+(f' 1 {np.log(2+i)}'*(20+i))+'\n' for i in range(4)).encode()
        v=[b'A','Ġb'.encode()]
        got=text.parse(raw,docs,v)
        expected=sum((20+i)*np.log(2+i) for i in range(4))
        self.assertAlmostEqual(got['perplexity'],np.exp(expected/86))
        self.assertAlmostEqual(got['bits_per_byte'],expected/(172*np.log(2)))
        self.assertEqual(text.compare(got,got)['relative_reduction'],0)
        for bad in [raw[:-8],raw.replace(b' 1 ',b' 2 '),raw.replace(b'0.6931471805599453',b'nan')]:
            with self.assertRaises(ValueError):text.parse(bad,docs,v)
        with self.assertRaises(ValueError):text.parse(raw,docs,[b'A',b'b'])

    def test_service(self):
        r=dict(job='neo-scale-v1-08-digits',mode='digits',model=audit.MAN['models']['08'][2],
               inputs=audit.MAN['frames']['08'],worker=audit.BUILD['neo-scale'],
               exit=0,swap=0,events={'oom':0,'oom_kill':0,'oom_group_kill':0},
               peak=1900000000,elapsed=200,size=4*1024*2*(4*800+2*300))
        audit.receipt(r,'08','digits')
        for k,v in [('exit',3),('swap',1),('size',1),('worker',''),('inputs',''),('model',''),
                    ('peak',10*2**30),('events',dict(r['events'],oom=1))]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                audit.receipt(dict(r,**{k:v}),'08','digits')

    def test_pairing(self):
        measured=s.measure(self.x,self.y,np.stack([
            self.x,self.x**3,self.x+self.x**3,self.x@self.q],axis=1),
            np.stack([self.x@self.q,self.x@self.q])[...,s.C:,:],self.draw)
        raw=s.classify(s.standard(self.x),self.y,self.draw)
        paired=s.paired({k:[measured,measured] for k in s.WIDTH},raw,self.y,self.draw)
        self.assertEqual(paired['larger_minus_smaller'],[0.,0.,0.])
        self.assertEqual(paired['mid_skill_delta'],[0.,0.,0.])
        self.assertEqual(measured['removed']['13']['exact'],s.E)

    def test_separation(self):
        g=build.graph()
        self.assertEqual(g.count('if (!scale_skip(il+1))'),1)
        self.assertLess(g.index('if (scale_hidden())'),g.index('cur = build_lora_mm(model.output,'))
        w=(panel.HERE/'worker.cpp').read_text()
        self.assertEqual(w.count('llama_tokenize('),1)
        self.assertNotIn('llama_tokenize(',w.split('static void continuous(')[1])
        self.assertIn('llama_pos axes[4]',w)


if __name__=='__main__':
    unittest.main()
