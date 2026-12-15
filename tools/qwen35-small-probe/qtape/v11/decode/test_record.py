"""Negative controls on in-memory copies. Never run a model."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify


class Trial(unittest.TestCase):
    def setUp(self):
        self.case = verify.load()
        self.guest = self.case["result"]["guest"]
        self.native = self.case["result"]["native"]
        self.row = self.guest["records"][1]

    def test_outcome(self):
        stats = verify.grade(self.case)
        self.assertTrue(stats["passed"])
        self.assertEqual(stats["scores_checked"],7946240)

    def test_protocol(self):
        for key,value in (("prior",0xffffffff),("step",0),("pos",0),("cut",0),
                          ("eog",True),("token",248320),("first",math.inf),("second",math.nan)):
            orig = self.row[key]
            self.row[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify.grade(self.case)
            self.row[key] = orig

    def test_integrity(self):
        raw = bytearray.fromhex(self.row["receipt"])
        original = raw[:]
        for index in (24,56,88,120,152,184):
            raw[index] ^= 1
            self.row["receipt"] = raw.hex()
            with self.subTest(index=index), self.assertRaises(ValueError):
                verify.grade(self.case)
            raw[:] = original

    def test_no_write_even_if_resealed(self):
        raw = bytearray.fromhex(self.row["receipt"])
        raw[88:120] = raw[152:184]
        raw[184:] = verify.digest(raw[:184])
        self.row["receipt"] = raw.hex()
        with self.assertRaises(ValueError):
            verify.grade(self.case)

    def test_disabled(self):
        self.guest["disabled"] = "ff"*36
        with self.assertRaises(ValueError):
            verify.grade(self.case)

    def test_incomplete(self):
        self.guest["records"].pop()
        with self.assertRaises(ValueError):
            verify.grade(self.case)

    def test_wrong_hidden(self):
        self.row["hidden"] = "12"*32
        self.assertFalse(verify.grade(self.case)["passed"])

    def test_disagreement_is_visible(self):
        self.native["records"][0]["scores"] = "12"*32
        self.assertFalse(verify.grade(self.case)["strict"])

    def test_ram_and_controls(self):
        self.case["guard"]["swap_peak_bytes"] = 4096
        with self.assertRaises(ValueError):
            verify.grade(self.case)
        self.case["guard"]["swap_peak_bytes"] = 0
        self.case["controls"]["registry"]["stopped_on_dirty"] = False
        with self.assertRaises(ValueError):
            verify.grade(self.case)


if __name__=="__main__":
    unittest.main()
