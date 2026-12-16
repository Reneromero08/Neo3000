"""Public, analytic power and leakage controls for the future paired trial."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paired as p


class Contrast(unittest.TestCase):
    def setUp(self):
        self.truth = np.tile(np.array([[2., -1.], [-1., 3.]]), (32, 8, 1, 1))
        self.visible = np.ones(self.truth.shape[:3], bool)
        self.null = np.zeros_like(self.truth)

    def test_exact(self):
        t, v, z = self.truth, self.visible, self.null
        r = p.evaluate(t, v, t, z, -t, v, -t)
        self.assertTrue(r["primary"] and r["absolute_criterion"])
        self.assertEqual(r["base"]["discordant_joint"]["n"], 512)
        self.assertEqual(r["base"]["sign"]["p"], 2**-32)
        self.assertEqual(r["base"]["mixed"]["ci95"], [1.,1.])

    def test_additive_cannot_pass(self):
        bias = np.array([[20., 101.], [19., 100.]])
        t, v, z = self.truth, self.visible, self.null
        scores = np.broadcast_to(bias, t.shape)
        r = p.evaluate(t, v, scores, z, -t, v, -t)
        self.assertFalse(r["primary"] or r["absolute_criterion"])
        self.assertEqual(r["base"]["mixed"]["rate"], .5)
        self.assertEqual(r["base"]["mixed_ties"], 256)
        self.assertEqual(r["base"]["sign"]["p"], 1.)

    def test_biased_ordering(self):
        t, v, z = self.truth, self.visible, self.null
        r = p.evaluate(t, v, t+100., z, -t, v, -t)
        self.assertTrue(r["primary"])
        self.assertFalse(r["absolute_criterion"])
        self.assertEqual(r["base"]["ranking"]["rate"], 1.)
        self.assertEqual(r["base"]["discordant_joint"]["rate"], 0.)

    def test_refusal_costs(self):
        t, v, z = self.truth, self.visible, self.null
        v[:,0,0] = False
        y = np.where(v[...,None], t, 0.)
        r = p.evaluate(t, v, y, z, -y, v, -y)
        self.assertFalse(r["primary"])
        self.assertEqual(r["base"]["mixed"]["rate"], .875)
        self.assertEqual(r["base"]["absolute"]["rate"], 15/16)
        self.assertEqual(r["base"]["discordant_joint"]["n"], 512)
        self.assertEqual(r["base"]["discordant_joint"]["points"], 448)

    def test_copy_cannot_pass(self):
        t, v, z = self.truth, self.visible, self.null
        r = p.evaluate(t, v, t, z, t, v, -t)
        self.assertFalse(r["primary"])
        self.assertEqual(r["comparisons"]["wrong_message"]["gain"]["rate"], 0.)

    def test_no_discordant_examples(self):
        t, v, z = self.truth + 10., self.visible, self.null
        r = p.evaluate(t, v, t, z, -t, v, -t)
        self.assertFalse(r["absolute_criterion"])
        self.assertEqual(r["base"]["discordant_joint"]["n"], 0)

    def test_corruption(self):
        t, v, z = self.truth, self.visible, self.null
        with self.assertRaises(ValueError):
            p.evaluate(t, v, t, t, z, v, z)
        for y in (np.zeros_like(t), t*np.nan, t[:1], t.astype('f4')):
            with self.assertRaises(ValueError):
                p.endpoint(t, y, v)
        v[0,0,0] = False
        with self.assertRaises(ValueError):
            p.endpoint(t, t, v)


if __name__ == "__main__":
    unittest.main()
