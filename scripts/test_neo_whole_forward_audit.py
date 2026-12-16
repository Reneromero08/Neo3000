"""Offline regressions on opened Cross-167 evidence."""
import json
import unittest
from unittest.mock import patch

import numpy as np

import neo_whole_forward_audit as audit


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit.run()

    def test_receipt(self):
        saved = json.loads((audit.BASE / 'neo-whole-forward-audit.json').read_bytes())
        def compare(a, b):
            if isinstance(b, dict):
                self.assertEqual(set(a), set(b))
                for k in b:
                    compare(a[k], b[k])
            elif isinstance(b, float):
                np.testing.assert_allclose(a, b, rtol=1.e-6, atol=1.e-11)
            else:
                self.assertEqual(a, b)
        compare(self.result, saved)

    def test_exposure_and_pairing(self):
        r = self.result
        self.assertEqual((r['model_blocks'], r['full_forward_credits']), (4, 0))
        self.assertEqual((r['trace_calls'], r['pairs'], r['train']), (4578, 250, 125))
        self.assertEqual(r['totals'], [1502, 814, 504])
        self.assertEqual(r['by_condition']['reverse_order'], [250, 250, 0])
        self.assertEqual(r['unordered_endpoints']['orbits_absent_from_all_nonterminals'], 504)

    def test_interpolation_is_not_prediction(self):
        r = self.result
        for row in (r['fits']['h_to_h'], r['wrong_h_to_h']):
            self.assertEqual(row['design_rank'], 250)
            self.assertLess(row['all_affine'], 1.e-11)
            self.assertGreater(row['split_affine'], 1)
        self.assertLess(r['fits']['raw_to_raw']['split_affine'], 1.e-11)
        self.assertGreater(r['fits']['J_to_J']['all_affine'], .85)

    def test_group(self):
        image = np.arange(16).reshape(4, 4)
        for k in range(4):
            turn = np.rot90(image, k)
            for other in (turn, np.fliplr(turn)):
                self.assertEqual(audit.orbit(image), audit.orbit(other))
        changed = image.copy()
        changed.flat[:2] = [1, 0]
        self.assertNotEqual(audit.orbit(image), audit.orbit(changed))

    def test_tamper(self):
        x, _, j, t = audit.inputs()
        with self.assertRaisesRegex(ValueError, 'shape'):
            audit.chronology(x[:-1], j, t)
        row, col = np.argwhere(t['status'][2::3] == 0)[0]
        t['terminal'][row, col, 0] += 1
        with self.assertRaisesRegex(ValueError, 'message'):
            audit.chronology(x, j, t)
        t['reply'][3*row+2, col, 0] += 1
        with self.assertRaisesRegex(ValueError, 'terminal order'):
            audit.chronology(x, j, t)
        with patch.object(audit, 'LIVE', '0'*64), self.assertRaisesRegex(ValueError, 'manifest'):
            audit.inputs()


if __name__ == '__main__':
    unittest.main()
