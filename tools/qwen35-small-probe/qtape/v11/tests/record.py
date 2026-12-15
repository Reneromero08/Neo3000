"""Exercise the V11 checker with the sealed observation and in-memory negative controls."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify


class Receipt(unittest.TestCase):
    def setUp(self):
        self.data = verify.load()
        self.arms = self.data["result"]["arms"]

    def test_sealed(self):
        stats = verify.grade(self.data)
        self.assertTrue(stats["passed"])
        self.assertEqual(stats["matching_top_tokens"], 16)
        self.assertEqual(stats["bpe_merges"], 1792)
        self.assertEqual(stats["returned_bytes"], 65536)

    def test_copying_head_evidence_fails(self):
        self.arms["201"][0]["rows"][0]["head_mid"] = self.arms["200"][0]["rows"][0]["head_mid"]
        stats = verify.grade(self.data)
        self.assertEqual(stats["distinct_head_writes"], 7)
        self.assertFalse(stats["passed"])

    def test_wrong_plan(self):
        self.arms["201"][0]["capsule"] = self.arms["200"][0]["capsule"]
        with self.assertRaisesRegex(ValueError, "plan binding"):
            verify.grade(self.data)

    def test_controls(self):
        for field in ("controls", "admission"):
            data = verify.load()
            data["preflight"][field] = []
            with self.assertRaises(ValueError):
                verify.grade(data)

    def test_reject_bad_evidence(self):
        for key, value in (("hidden", "fd"*32), ("native", [1, 2, 3, float("inf")]),
                           ("key", "?"), ("vote", 99), ("merges", 0)):
            data = verify.load()
            data["result"]["arms"]["201"][1]["rows"][0][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                verify.grade(data)

    def test_return(self):
        self.arms["200"][1]["returned_bytes"] -= 1
        with self.assertRaisesRegex(ValueError, "tape return"):
            verify.grade(self.data)

    def test_swap(self):
        self.data["guard"]["swap_peak_bytes"] = 4096
        with self.assertRaisesRegex(ValueError, "memory guard"):
            verify.grade(self.data)


if __name__ == "__main__":
    unittest.main()
