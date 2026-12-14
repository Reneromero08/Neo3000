"""Offline checks for the answer-free exchange experiment and its audit."""

import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_qwen35_fidelity as audit
import qwen35_small as q


def fixture():
    full = audit.baseline()
    cases = {}
    trial = {k: full[k] for k in ("variant", "model_sha256", "model_bytes", "backend", "threads", "label_ids")}
    trial.update(schema="neo.qwen35.fidelity.v1", status="observations_complete",
                 source_length=89, last_token=198, vocab_size=248320, loan_bytes=12288,
                 all_sequences_closed=True, copies=103, closes=110, query_count=96, query_tokens=2880,
                 source_tokens=623, source_prefills=7, cases=cases, primer_sha256="5" * 64)
    for i, key in enumerate(audit.ORDER):
        hist = full["full"][key]
        rows = [{"full_sha256": row["full_sha256"], "candidate_logits": row["candidate_logits"]}
                for row in hist["records"]]
        h = str((i - 1) % 6) * 64
        own = dict(hist["original"], kv_bytes=12288, kv_rows=1, kv_sha256=str(i) * 64)
        states = dict(own=own, donor=dict(own, kv_sha256=h), restored=copy.deepcopy(own),
                      recurrent_only=dict(own, kv_bytes=0, kv_rows=0, kv_sha256=audit.EMPTY))
        records = {arm: copy.deepcopy(rows) for arm in audit.ARMS}
        for arm in ("donor", "recurrent_only"):
            records[arm][0].update(full_sha256="f" * 64, candidate_logits=[1, 2, 3, 4])
        cases[key] = dict(original=hist["original"], donor=audit.ORDER[i - 1], states=states,
                          loan_returned_sha256=h, records=records)
    return dict(mode="--fidelity", reference_sha256=q.BASELINE_SHA256, result=trial,
                guard=dict(limits=q.PILOT.limits, peak_bytes=1024, events=dict(oom=0, oom_kill=0, max=0)))


class Fidelity(unittest.TestCase):
    def setUp(self):
        self.packet = fixture()
        self.first = self.packet["result"]["cases"]["joint"]

    def test_strict_success_case(self):
        result = audit.evaluate(self.packet)
        self.assertTrue(result["exact_reuse_gate"])
        self.assertEqual(result["best_constant_matches"], 20)

    def test_choices_can_match_while_logits_differ(self):
        for arm in ("own", "restored"):
            self.first["records"][arm][0]["full_sha256"] = "1" * 64
        report = audit.evaluate(self.packet)
        self.assertEqual(report["against_full_history"]["own"]["choice_matches"], 24)
        self.assertEqual(report["against_full_history"]["own"]["full_hash_matches"], 23)
        self.assertTrue(report["post_inverse_exact"])
        self.assertFalse(report["exact_reuse_gate"])

    def test_metadata_alone_cannot_prove_repeat(self):
        self.first["records"]["restored"][3]["full_sha256"] = "2" * 64
        self.assertFalse(audit.evaluate(self.packet)["post_inverse_exact"])

    def test_donor_must_change_output(self):
        for case in self.packet["result"]["cases"].values():
            case["records"]["donor"] = case["records"]["own"]
        self.assertFalse(audit.evaluate(self.packet)["exact_reuse_gate"])

    def test_broken_exchange(self):
        for arm in ("donor", "restored", "recurrent_only"):
            packet = fixture()
            packet["result"]["cases"]["joint"]["states"][arm]["recurrent_row"] += 1
            with self.assertRaises(RuntimeError):
                audit.evaluate(packet)

    def test_no_scored_output_in_blind_path(self):
        self.first["records"]["own"][0]["label"] = "A"
        with self.assertRaisesRegex(RuntimeError, "readout"):
            audit.evaluate(self.packet)

    def test_nonfinite_scores_fail(self):
        self.first["records"]["own"][0]["candidate_logits"][3] = float("nan")
        with self.assertRaisesRegex(RuntimeError, "scores"):
            audit.evaluate(self.packet)

    def test_prior_memory_must_match(self):
        self.first["original"]["kv_sha256"] = "e" * 64
        with self.assertRaisesRegex(RuntimeError, "source memory"):
            audit.evaluate(self.packet)

    def test_refuse_2b_and_changed_reference_before_contact(self):
        args = ["--fidelity", str(q.ROOT / "lab/example.json"), "--model", "/nonexistent.gguf"]
        with patch.object(q.subprocess, "run") as start:
            with self.assertRaisesRegex(RuntimeError, "0.8b"):
                q.main(args)
            with patch.object(q, "BASELINE_SHA256", "0" * 64), self.assertRaisesRegex(RuntimeError, "changed"):
                q.main([*args, "--variant", "0.8b"])
            start.assert_not_called()

    def test_ties_and_numerical_distance(self):
        self.assertIsNone(audit.choice([1, 1, 0, 0]))
        self.assertAlmostEqual(audit.tv([1, 2, 3, 4], [101, 102, 103, 104]), 0)
        self.assertAlmostEqual(audit.tv([1000, -1000, 0, 0], [-1000, 1000, 0, 0]), 1)

    def test_visibility_needs_restored_anchors_and_exact_vectors(self):
        packet = self.packet
        packet["mode"] = "--visibility"
        trial = packet["result"]
        trial.update(schema="neo.qwen35.visibility.v1", source_prefills=6, source_tokens=534,
                     query_count=30, query_tokens=900, copies=36, kv_only_copies=12, closes=48, anchor_index=0)
        for case in trial["cases"].values():
            case.update(restored=copy.deepcopy(case["original"]), restricted=case["states"]["own"],
                        physical_slots_sha256="0" * 64, records=case["records"]["own"],
                        anchor=copy.deepcopy(case["records"]["own"][0]))
        self.assertTrue(audit.evaluate(packet)["exact_visible_row_fidelity"])
        constant = copy.deepcopy(packet)
        for case in constant["result"]["cases"].values():
            for record in case["records"]:
                record.update(candidate_logits=[1, 0, 0, 0], full_sha256="3" * 64)
        report = audit.evaluate(constant)
        self.assertEqual(report["restricted_choices"]["A"], 24)
        self.assertEqual(report["restricted"]["choice_matches"], report["best_constant_matches"])
        self.assertFalse(report["exact_visible_row_fidelity"])
        self.first["anchor"]["full_sha256"] = "0" * 64
        self.assertFalse(audit.evaluate(packet)["anchors_valid"])
        self.first["anchor"] = copy.deepcopy(self.first["records"][0])
        self.first["records"][0]["full_sha256"] = "0" * 64
        self.assertFalse(audit.evaluate(packet)["exact_visible_row_fidelity"])
        self.first["restored"]["kv_rows"] = 1
        with self.assertRaisesRegex(RuntimeError, "returned state"):
            audit.evaluate(packet)


if __name__ == "__main__":
    unittest.main()
