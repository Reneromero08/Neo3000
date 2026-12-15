"""Synthetic, key-separated grading tests. Never start inference."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_qwen35_adaptive as audit
import qwen35_small as launcher


def packet():
    def rows(keys, outputs, alphabet, offset):
        return [{"query": k, "candidate_logits": [float(y == letter) for letter in alphabet],
                 "top_token": offset + alphabet.index(y), "full_sha256": f"{ord(k) * 128 + ord(y):064x}"}
                for k, y in zip(keys, outputs)]
    cases = {}
    for name, (f, g) in audit.SOURCES.items():
        codes = "".join(g["JKLM".index(v)] for v in f)
        row = {"f": rows("EFGH", f, "JKLM", 1), "g": rows(f, codes, "ABCD", 5)}
        cases[name] = row
        cases["direct_" + name] = copy.deepcopy(row)
    cases["returned"] = copy.deepcopy(cases["joint"])
    cases["joint"]["wrong_feedback"] = rows("MKJL", "DCBA", "ABCD", 5)
    before = {"kv_rows": 2, "kv_bytes": 24576, "recurrent_bytes": 20201472}
    return {"mode": "--adaptive", "guard": {"limits": launcher.PILOT.limits,
            "peak_bytes": 100, "events": {"max": 0, "oom": 0, "oom_kill": 0}},
            "result": {"schema": "neo.qwen35.adaptive.v1", "status": "observations_complete",
                       "variant": "0.8b", "backend": "CPU", "threads": 2, "vocab_size": 248320,
                       "model_sha256": "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5",
                       "model_bytes": 1516744736, "all_sequences_closed": True, "word_returned": True,
                       "query_count": 76, "adaptive_probes": 25, "nonzero_toggles": 15,
                       "disabled_refused": True, "vault_ids": [1, 2, 3, 4], "code_ids": [5, 6, 7, 8],
                       "prefix_tokens": 2, "prefix_before": before, "prefix_after": before.copy(),
                       "cases": cases}}


class TestAdaptive(unittest.TestCase):
    def test_sealed_cpu_observations(self):
        raw = audit.REPORT.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "80a6e1cd2cbc128a6e3256c45a940d372fa1ad415f442eab54c5436e141993f7")
        saved = json.loads(raw)
        result = audit.evaluate(saved)
        self.assertTrue(result["bounded_pass"])
        self.assertEqual(result["adaptive"]["raw_vault_correct"], 16)
        self.assertEqual(result["adaptive"]["raw_code_correct"], 16)
        cases = saved["result"]["cases"]
        self.assertEqual(cases["joint"]["f"], cases["changed_g"]["f"])
        # Identical vault requests should yield identical G distributions,
        # even if the F prediction or the feedback intervention reordered them.
        def by_vault(rows):
            return {row["query"]: row for row in rows}

        original = by_vault(cases["joint"]["g"])
        self.assertEqual(len(original), 4)
        self.assertEqual(original, by_vault(cases["joint"]["wrong_feedback"]))
        self.assertEqual(original, by_vault(cases["changed_f"]["g"]))

    def test_output_and_exactness_are_separate(self):
        data = packet()
        self.assertTrue(audit.evaluate(data)["bounded_pass"])
        data["result"]["cases"]["direct_joint"]["g"][0]["full_sha256"] = "a" * 64
        result = audit.evaluate(data)
        self.assertEqual(result["exact_rows"], 31)
        self.assertFalse(result["bounded_pass"])
        self.assertEqual(result["adaptive"]["correct"], 16)

    def test_no_teacher_forcing(self):
        data = packet()
        data["result"]["cases"]["joint"]["g"][0]["query"] = "J"
        with self.assertRaisesRegex(RuntimeError, "feedback"):
            audit.evaluate(data)

    def test_damaged_loan_guard_and_nonfinite(self):
        for path, value in [(("result", "prefix_after", "kv_rows"), 1),
                            (("result", "cases", "changed_f", "g", 1, "candidate_logits", 2), float("nan")),
                            (("guard", "events", "oom_kill"), 1),
                            (("result", "disabled_refused"), False)]:
            data = packet()
            obj = data
            for k in path[:-1]:
                obj = obj[k]
            obj[path[-1]] = value
            with self.assertRaises(RuntimeError):
                audit.evaluate(data)

    def test_wrong_model_refused_before_launch(self):
        with patch.object(launcher.subprocess, "run") as run, self.assertRaisesRegex(RuntimeError, "0.8b"):
            launcher.main(["--adaptive", str(launcher.ROOT / "lab/dummy.json"), "--model", "/dummy"])
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
