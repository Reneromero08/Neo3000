"""Synthetic checks exercise the actual projection operations and receiver boundary."""
from pathlib import Path
import sys
import unittest

import numpy as np

from delta import receive, score
from cached import groups, infer
from oracle import Ledger, Weight, kind

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'receiver'))
import continuation as core
import mp_trace
from test_continuation import example


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w, raw = example()
        cls.pair = np.stack([raw, raw[::-1]], axis=1).astype(float)

    def test_independent_softmax(self):
        target = mp_trace.higher(self.w, self.pair, 4)
        for delta in (False, True):
            result = receive(core, self.w, self.pair, delta=delta)
            np.testing.assert_allclose(result, target[:, 1], atol=1e-10, rtol=0)
            coef = np.arange(768.)/768
            np.testing.assert_allclose(score(core, result, coef), core.read(target, coef),
                                       atol=1e-10, rtol=0)

    def test_single_and_identical(self):
        for packet in (self.pair[:1], np.repeat(self.pair[:, :1], 2, axis=1)):
            np.testing.assert_allclose(receive(core, self.w, packet),
                                       core.finish(self.w, packet)[:, 1], atol=1e-10, rtol=0)

    def test_edge(self):
        alt = self.pair.copy()
        alt[:, 0] *= -1
        cut = receive(core, self.w, self.pair, cut=True)
        np.testing.assert_array_equal(cut, receive(core, self.w, alt, cut=True))
        self.assertGreater(np.linalg.norm(receive(core, self.w, alt)-receive(core, self.w, self.pair)), .01)

    def test_key_calls(self):
        ledger = Ledger()
        wrapped = {p: Weight(v, kind(p[:-7]), ledger) if p.endswith('attn.k.weight') else v
                   for p,v in self.w.items()}
        for enabled, count in ((False, 16), (True, 9)):
            ledger.rows.clear()
            receive(core, wrapped, self.pair, delta=enabled)
            self.assertEqual(ledger.rows['k'], count * len(self.pair))

    def test_cache_grants(self):
        rows = np.array([[1., 0.], [1., 0.], [-2., 0.], [.75, 0.]])
        meter = Ledger()
        meter.grant('k', [rows[:2], rows[2:]], 4)
        self.assertEqual((meter.dense['k'],meter.keys['k'],meter.partial['k']), (32,24,8))

    def test_interleaved_cache(self):
        # Query hits and full hits are different equivalence classes.
        rng = np.random.default_rng(9)
        panel = rng.normal(size=(19,48))
        panel[2] = panel[0]
        panel[4,32:] = panel[0,32:]
        panel[17] = panel[10]
        mapping = dict(gain=np.array(1.), mean=np.zeros(32), center=np.zeros(768),
                       basis=np.eye(768,32), emit=np.eye(32))
        stats = {}
        coef = rng.normal(size=768)
        orig = panel.tobytes()
        a = infer(core, self.w, mapping, coef, panel, report=stats)
        b = infer(core, self.w, mapping, coef, panel, delta=True)
        self.assertEqual((stats['requests'],stats['queries']), (17,16))
        self.assertEqual(orig, panel.tobytes())
        self.assertEqual(b[0],b[2])
        self.assertNotEqual(b[0],b[4])
        self.assertEqual(a[17],a[10])
        np.testing.assert_allclose(a, b, atol=1e-10, rtol=0)
        c = infer(core, self.w, mapping, coef, panel[::-1], delta=True)
        np.testing.assert_allclose(a, c[::-1], atol=1e-10, rtol=0)

    def test_cache_identity(self):
        x = np.array([[0., 1.], [-0., 1.], [0., 1.]])
        data, index = groups(x)
        self.assertEqual(len(data), 2)
        self.assertEqual(x.tobytes(), data[index].tobytes())

    def test_bias_cancellation(self):
        # Large key offsets cancel algebraically, while rounding may erase
        # small differences before the subtraction on the dense path.
        w = dict(self.w)
        for layer in range(5,12):
            key = f'encoder.layer.{layer}.attention.attn.k.bias'
            w[key] = np.full_like(w[key], 2.**60)
        z = receive(core, w, self.pair)
        np.testing.assert_array_equal(z, receive(core, self.w, self.pair))
        self.assertGreater(np.max(abs(z-receive(core, w, self.pair,delta=False))), .01)

    def test_bad_packet(self):
        for p in (self.pair[:0], self.pair[:,:1], self.pair.astype('f4'), self.pair*np.nan):
            with self.assertRaises(ValueError):
                receive(core, self.w, p)


if __name__ == '__main__':
    unittest.main()
