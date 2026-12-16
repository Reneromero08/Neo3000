"""Synthetic weights exercise all 12 blocks, geometry and isolation on the host."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge_public as public
import continuation as c
import cross_align as donor
import mp_trace


def example(seed=177):
    rng = np.random.default_rng(seed)
    # Small feedforward width suffices. Share weights across synthetic layers.
    array = lambda *size: rng.normal(0., .024, size).astype('<f4')
    w = {"embeddings.position_embeddings.weight": array(4, 768),
         "encoder.relative_attention_bias.weight": array(32, 12),
         "embeddings.LayerNorm.weight": 1 + array(768),
         "embeddings.LayerNorm.bias": array(768)}
    layer = {}
    for name in ('attention.LayerNorm', 'output.LayerNorm'):
        layer[name + '.weight'] = 1. + array(768)
        layer[name + '.bias'] = array(768)
    for name, channels, inputs in [('attention.attn.' + k, 768, 768) for k in 'qkvo'] + [
            ('intermediate.dense', 32, 768), ('output.dense', 768, 32)]:
        layer[name + '.weight'] = array(channels, inputs)
        layer[name + '.bias'] = array(channels)
    for i in range(12):
        w.update({f'encoder.layer.{i}.' + k: v for k,v in layer.items()})
    return w, array(4, 768)


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w, cls.raw = example()
        rng = np.random.default_rng(147799)
        cls.p = dict(gain=np.array(.8), mean=rng.normal(size=32), center=rng.normal(size=768),
                     basis=np.linalg.qr(rng.normal(size=(768,32)))[0],
                     emit=.8*np.linalg.qr(rng.normal(size=(32,32)))[0])
        cls.j = rng.normal(size=(4,32))

    def test_round_trip_is_uninformative(self):
        h = c.lift(self.j, self.p)
        a, r = self.p["basis"], self.p["emit"]
        z = h - self.p["center"]
        np.testing.assert_allclose(z @ a @ r + self.p["mean"], self.j, rtol=0., atol=1.e-13)
        self.assertLess(np.max(abs(z - z @ a @ a.T)), 1.e-13)
        # A large hidden perturbation outside the communicated plane cannot be seen.
        delta = np.ones_like(h)
        delta -= delta @ a @ a.T
        self.assertGreater(np.linalg.norm(delta), 10.)
        self.assertLess(np.max(abs(delta @ a @ r)), 1.e-13)

    def test_geometry(self):
        for j, p in [(self.j.astype(np.float32), self.p), (self.j[:,:31], self.p),
                     (self.j*np.nan, self.p), (self.j, dict(self.p, gain=0.)),
                     (self.j, dict(self.p, emit=2*self.p["emit"])),
                     (self.j, dict(self.p, basis=np.ones((768,32))))]:
            with self.assertRaises(ValueError):
                c.lift(j,p)

    def test_both_positions(self):
        x = c.prefix(self.w, self.raw, 0)
        ref = donor.reference(self.w, self.raw)
        self.assertLess(np.max(abs(x - ref)), 1.e-10)
        y = c.prefix(self.w, self.raw, 1)
        self.assertGreater(np.linalg.norm(x-y), 1.)
        with self.assertRaises(ValueError):
            c.prefix(self.w, self.raw, 2)

    def test_interaction_and_cut(self):
        obj = c.lift(self.j[:2], self.p)
        q = c.prefix(self.w, self.raw, 1)
        x = c.pair(obj, q)
        y = c.finish(self.w, x)
        self.assertLess(np.max(abs(y - mp_trace.higher(self.w,x,4))), 1.e-10)
        z = c.pair(obj[::-1], q)
        self.assertGreater(np.max(abs(y[:,1]-c.finish(self.w,z)[:,1])), 1.e-3)
        np.testing.assert_array_equal(c.finish(self.w,x,True)[:,1], c.finish(self.w,z,True)[:,1])
        with self.assertRaises(ValueError):
            c.pair(obj, q[:3])

    def test_one_way_readout(self):
        z = np.stack((self.raw, self.raw[::-1]), 1).astype(float)
        coef = np.arange(768.)
        before = c.read(z, coef)
        z[:,0] = 0.
        np.testing.assert_array_equal(c.read(z, coef), before)
        np.testing.assert_array_equal(c.read(z[[1,0,3,2]], coef), -before)
        with self.assertRaises(ValueError):
            c.read(z[:3], coef)

    def test_additive_control_fails_interaction(self):
        x = np.arange(4.)
        obs = dict(live=x+x[:,None], cut=np.tile(x, (4,1)), identity_error=0., prefix_error=0.,
                   tail_error=0., score_error=0., outside_head_change=0., order_error=0., cut_difference=0.)
        self.assertEqual([k for k, v in public.gates(obs).items() if not v], ['interaction'])
        obs['live'][1,1] += 1.
        self.assertTrue(all(public.gates(obs).values()))
        obs['cut'][1,1] += .01
        self.assertFalse(public.gates(obs)['cut_stops_message'])


if __name__ == "__main__":
    unittest.main()
