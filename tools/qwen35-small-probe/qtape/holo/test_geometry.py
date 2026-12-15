import unittest

import numpy as np

import geometry as g
import tape


class Geometry(unittest.TestCase):
    def test_action(self):
        a = g.circle(4)
        np.testing.assert_allclose(g.action(a, a[:1]), a)
        np.testing.assert_allclose(g.action(a[:1], a), a*[1,-1], atol=1.e-12)
        np.testing.assert_allclose(g.action(a, a).reshape(4, 4, 2).mean(0), 0, atol=1.e-12)
        self.assertEqual(g.evaluate(a, a)["within_22_5"], 4)
        self.assertAlmostEqual(g.evaluate(-a, a)["degrees"], 180)

    def test_fit(self):
        rng = np.random.default_rng(1208)
        x = rng.normal(size=(32, 8))
        q, _ = np.linalg.qr(rng.normal(size=(8, 8)))
        r = g.orthogonal(x, x @ q)
        new = rng.normal(size=(4, 8))
        np.testing.assert_allclose(new@r, new@q, atol=1.e-11)
        self.assertRaises(ValueError, g.orthogonal, x, np.zeros_like(x))
        self.assertRaises(ValueError, g.orthogonal, x[:-1], x)

    def test_frame(self):
        rng = np.random.default_rng(441)
        h = rng.normal(size=(32, 1024))
        w = tape.bf16(rng.normal(size=(4, 1024)))
        a = g.Frame(h, w, vars(tape))
        self.assertEqual(len(a.bank), 9*8192)
        np.testing.assert_allclose(a.project(a.prepare(h) @ a.weights.T), a.training)
        y = rng.normal(size=(32, 2))
        self.assertEqual(g.Regression(a.training, y)(a.training[:5]).shape, (5, 2))
        for bad in (np.zeros(2), np.ones((2, 2, 2)), np.array([[np.nan, 0.]])):
            self.assertRaises(ValueError, g.evaluate, bad, y)
        for bad in (h[:30], np.ones_like(h)):
            self.assertRaises(ValueError, g.Frame, bad, w, vars(tape))

    def test_no_shared_angles(self):
        for x in (g.circle(8, .37), g.circle(8, .73)):
            for y in (g.circle(32), g.circle(24)):
                self.assertLess((x @ y.T).max(), 1-1.e-6)


if __name__ == "__main__":
    unittest.main()
