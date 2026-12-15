"""Offline controls on message pairing, heading symmetry and the post-score bridge."""
import copy
import unittest

import numpy as np

import audit
import exchange
import geometry as g
import steer


class Transfer(unittest.TestCase):
    def test_new_grid(self):
        for values in (g.circle(8, .619), g.circle(8, .293)):
            for older in (g.circle(32), g.circle(24), g.circle(8, .37), g.circle(8, .73)):
                self.assertLess((values @ older.T).max(), 1-1.e-6)

    def test_private_orbit_only(self):
        bearings, heading = g.circle(8, .619), g.circle(8, .293)
        act = g.action(bearings, heading)
        np.testing.assert_allclose(exchange.combine_views(act), act, atol=1.e-12)
        changed = act.copy()
        changed[:8] = 0
        fixed = exchange.combine_views(changed)
        np.testing.assert_allclose(fixed[8:], act[8:], atol=1.e-12)
        self.assertFalse(fixed[:8].any())
        self.assertRaises(ValueError, exchange.combine_views, act[:-1])
        self.assertRaises(ValueError, exchange.combine_views, np.full_like(act, np.nan))

    def test_assignment_unit(self):
        g0, h0 = g.circle(8, .619), g.circle(8, .293)
        expected = g.action(g0, h0)
        grid = expected.reshape(8, 8, 2)
        self.assertEqual(exchange.audit_shuffle(g, grid, expected)["at_least_as_good"], 1)
        self.assertEqual(exchange.audit_shuffle(g, grid*0, expected)["at_least_as_good"], 40320)

    def test_witness(self):
        source = "01"*32
        for i, x in enumerate(g.circle(4)):
            packet, scores, k = steer.witness(x, source, 9)
            self.assertEqual(i, k)
            self.assertEqual(len(packet), 112)
            self.assertEqual(steer.digest(packet[16:76]), packet[76:108])
            self.assertNotEqual(packet, steer.witness(x, source, 8)[0])
            self.assertNotEqual(packet, steer.witness(x, "02"*32, 9)[0])
        for x in ([0, 0], [1, 1], [np.inf, 1], [1, np.nan], [11, 1]):
            self.assertRaises(ValueError, steer.witness, x, source, 0)

    def test_numeric_tamper(self):
        first = audit.load("bearing")
        for field in ("predictions", "boots", "metrics", "workers"):
            bad = copy.deepcopy(first)
            if field == "predictions":
                bad[field]["aligned"][0][0] += .1
            if field == "boots":
                bad[field][0]["disabled"] = True
            if field == "metrics":
                bad[field]["aligned"]["within_22_5"] = 64
            if field == "workers":
                bad[field][0]["mode"] = "dense"
            self.assertRaises(ValueError, audit.check_panel, bad, False)


if __name__ == "__main__":
    unittest.main()
