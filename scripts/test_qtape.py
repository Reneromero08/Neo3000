"""Offline V10 tests. Pass a native test_head.c executable for arithmetic tests."""
import copy
import random
import struct
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_qtape as audit

R = audit.CHECK
BINARY = None


class Arithmetic(unittest.TestCase):
    def test_nonfinite(self):
        for x, bits in [(0x7f800000, 23), (0xff800001, 23), (0x7f80, 7), (0xffc0, 7)]:
            with self.assertRaises(ValueError):
                R["factor"](x, bits)

    def test_layout(self):
        data = random.Random(10).randbytes(13312)
        a = [R["memory"](data[:4608], data[4608:12800], data[12800:], l) for l in range(2)]
        self.assertNotEqual(a[0], a[1])
        self.assertEqual(a[1][:4608], data[2304:4608] + data[:2304])
        self.assertEqual(a[1][4608:5632], data[5632:6656])
        self.assertEqual(a[0][12800:13312], a[1][12800:13312])

    def test_native(self):
        if not BINARY:
            self.skipTest("provide test-head binary")
        rng = random.Random(0x103)
        stream, expected = bytearray(), bytearray()
        for i in range(18):
            if i < 4:
                x = (0, 1, 0x7f7fffff, 0xff7fffff)[i]
                h = struct.pack("<I", x)*1024
                w = b"".join(struct.pack("<H", s)*1024 for s in (1, 0x8001, 0x7f7f, 0xff7f))
            else:
                h = b"".join(struct.pack("<I", rng.randrange(0x7f800000) | rng.getrandbits(1) << 31)
                             for _ in range(1024))
                w = b"".join(struct.pack("<H", rng.randrange(0x7f80) | rng.getrandbits(1) << 15)
                             for _ in range(4096))
            ref = R["direct"](h, w)
            vote = ref.index(max(ref)) if ref.count(max(ref)) == 1 else 4
            for layout in range(2):
                actual = R["memory"](bytes(4608), w, bytes(512), layout)[4608:12800]
                for dirty in (bytes(4608), b"\xff"*4608, rng.randbytes(4608)):
                    stream.extend(bytes([layout]) + h + actual + dirty)
                    expected.extend(b"".join(s.to_bytes(72, "little", signed=True) for s in ref))
                    expected.append(vote)
        result = subprocess.run([BINARY], input=stream, stdout=subprocess.PIPE, timeout=20, check=True)
        self.assertEqual(result.stdout, bytes(expected))
        for start in (1, 4097):
            corrupt = stream[:16897]
            corrupt[start:start+4] = b"\x80\x7f\x80\x7f"
            self.assertEqual(subprocess.run([BINARY], input=corrupt, timeout=10).returncode, 2)


class Receipt(unittest.TestCase):
    def test_record(self):
        report = audit.grade(audit.load())
        self.assertTrue(report["passed"])
        self.assertEqual(report["boots"], 4)
        self.assertEqual(report["exact_dots"], 64)
        self.assertEqual(report["matching_top_tokens"], 16)
        self.assertEqual(report["bpe_merges"], 1792)
        self.assertEqual(report["correct"], 16)
        self.assertEqual(report["composed"], 8)
        self.assertEqual(report["layout_pairs"], 8)
        self.assertLess(report["max_abs_logit_delta"], 0.015)

    def test_wrong_native_winner(self):
        changed = audit.load()
        row = changed["result"]["stages"][0]["rows"][0]
        row["native"][(row["vote"]+1) % 4] = max(row["native"]) + 1
        result = audit.grade(changed)
        self.assertEqual(result["native_votes"], 15)
        self.assertFalse(result["passed"])

    def test_corruption(self):
        original = audit.load()
        for key, value in [("hidden", "fd"*32), ("native", [1, 2, 3, float("inf")]),
                           ("merges", 0), ("key", "?"), ("vote", 99)]:
            data = copy.deepcopy(original)
            data["result"]["stages"][1]["rows"][0][key] = value
            with self.assertRaises(ValueError):
                audit.grade(data)
        for target in ("parent", "omission", "swap", "duplicate", "tamper"):
            data = copy.deepcopy(original)
            stages = data["result"]["stages"]
            if target == "parent":
                cap = bytearray.fromhex(stages[1]["capsule"])
                cap[16] ^= 1
                cap[192:] = audit.digest(cap[:192])
                stages[1]["capsule"] = cap.hex()
            elif target == "omission":
                data["preflight"].pop()
            elif target == "swap":
                data["guard"]["swap_peak_bytes"] = 1
            elif target == "duplicate":
                stages[2] = stages[0]
            else:
                stages[3]["returned_bytes"] -= 1
            with self.assertRaises(ValueError):
                audit.grade(data)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--native":
        BINARY = str(Path(sys.argv[2]).resolve(strict=True))
        del sys.argv[1:3]
    unittest.main()
