"""Exercise the V11 checker with the sealed observation and in-memory negative controls."""
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify
from native import conformance, test_ir as ir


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


class NativeRegistry(unittest.TestCase):
    def test_ags_evidence(self):
        raw = (verify.LAB/"ags-v11-registry.json").read_bytes()
        self.assertEqual(conformance.sha(raw),
                         "604caf11f90408263ccf0c36d8fc93843b94482e93a3f4af12f17bfcf2239277")
        packet = json.loads(raw)
        self.assertEqual(packet["paired_elf"], verify.BOTH)
        self.assertEqual(packet["driver"], conformance.sha(Path(conformance.__file__).read_bytes()))
        tests = packet["checks"]
        for key, sha in packet["link"]["images"].items():
            self.assertEqual(tests["files"][key][1], sha)
        self.assertEqual(len(tests["logs"]), 22)
        self.assertEqual(len(tests["rejected"]), 11)
        for name in tests["rejected"] + ["dirty"]:
            self.assertEqual(tests["logs"][name]["code"], 3)
        self.assertTrue(tests["stopped_on_dirty"])
        self.assertEqual(tests["legacy_chain"], verify.load()["preflight"]["frontier"]["legacy_chain"])
        self.assertEqual(tests["expected"], conformance.reference(verify.host))
        hidden, weights = conformance.vectors()
        other = struct.pack("<f", 1.) + hidden[4:]
        mutation = tests["mutation"]
        self.assertEqual(mutation["expected"], conformance.reference(verify.host, (other, weights)))
        self.assertNotEqual(mutation["expected"], tests["expected"])
        self.assertEqual([x["layout"] for x in tests["observations"]], [0, 1])
        for row in tests["observations"]:
            self.assertEqual(row["returned"], 4)
            self.assertEqual(len({row["tape"], *row["writes"]}), 3)
            self.assertEqual(mutation["chain"], row["chain"])
        logs = tests["logs"]
        for key in ("input", "output"):
            self.assertNotEqual(logs["different_input"][key], logs["layout_0"][key])


class Router(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[5]/"lab/ags-v12-routing.json"
        raw = path.read_bytes()
        self.assertEqual(ir.sha(raw), "b1edb36f612e8d356e89d5bf79d71511592b3a1d8d7d7769cb5b7b36b0eaf61d")
        d = json.loads(raw)
        self.assertEqual(d["id"], ir.ID)
        self.assertEqual(d["manifest"]["commit"], "1ccdc82a46f500e0bf38a0726af0e24a4f73c8ec")
        pins = dict(ir.PINS, driver=ir.sha(Path(ir.__file__).read_bytes()))
        self.assertEqual({k:v[1] for k,v in d["manifest"]["files"].items()}, pins)
        self.result = d["result"]

    def test_projection_routes(self):
        data = self.result
        self.assertEqual((data["stock"],data["combined"]),(43,44))
        cases = data["cases"]
        self.assertEqual([tuple(r["scores"]) for r in cases],ir.CASES+[ir.CASES[2]]*2)
        for row in cases:
            scores = row["scores"]
            winner = scores.index(max(scores))
            self.assertEqual((row["winner"],row["consumer"]),(winner,ir.branch(winner)))
            sums = b"".join((x<<282).to_bytes(72,"little",signed=True) for x in scores)
            self.assertEqual(row["exact"],ir.sha(sums))
            self.assertNotEqual(row["mid"],ir.sha(ir.tape(row["seed"])))
            self.assertEqual(row["bus"][0],[0,0,0,0,winner,0,0,0])
            self.assertEqual(row["bus"][1][4],winner)
            self.assertEqual(row["bus"][1][0],0x53544552 if winner<2 else 0)
        self.assertEqual(cases[2]["trace"],cases[7]["trace"])
        self.assertEqual(len({cases[j]["mid"] for j in (2,7,8)}),3)

    def test_route_stops(self):
        data = self.result
        self.assertEqual(len(data["boots"]),32)
        stops = [b for b in data["boots"] if b["exit"]==3]
        self.assertEqual([b["name"] for b in stops],data["rejected"])
        self.assertEqual(len(stops),15)
        self.assertEqual(len({b["output"] for b in stops}),1)
        self.assertTrue({"one-path-only","conditional-writer","untaken-nan"} <= set(data["rejected"]))
        self.assertTrue(data["dirty_halt"] and data["join"])
        self.assertEqual((data["loop_cap"],data["oom"],data["swap"]),(4,0,0))
        self.assertEqual(data["synthetic"]["rejected"], ["omit","stale","nonfinite","bad_model"])


if __name__ == "__main__":
    unittest.main()
