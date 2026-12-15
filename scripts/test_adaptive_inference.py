"""Offline tests. Build the standalone CPU target neo-adaptive first."""

import itertools
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_adaptive_inference as audit


class PolicyTests(unittest.TestCase):
    def test_all_equality_patterns_use_only_the_first_three_reads(self):
        for prefix, tail in (("000", "01"), ("012", "01"), ("001", "24"),
                             ("010", "13"), ("011", "03")):
            # Give the last column of every edit a distinctive marker.
            columns = [v * 3 + str(i) for i, v in enumerate(prefix + "xxx")]
            self.assertEqual(audit.transcript(columns), prefix + tail)

    def test_pressure_failure_precedes_native_work(self):
        with patch.object(audit, "host_check", side_effect=RuntimeError("pressure")), \
                patch.object(subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "pressure"):
                audit.invoke("capture", ["01230123"])
            run.assert_not_called()

    def test_only_finite_batches(self):
        for mode, rows in (("project", []), ("capture", ["01230123"] * 577),
                           ("project", ["01230123"]), ("capture", ["0000000\n"]),
                           ("model", ["01230"])):
            with self.assertRaises(RuntimeError):
                audit.invoke(mode, rows)


@unittest.skipUnless(audit.ENGINE.is_file(), "build neo-adaptive for native tests")
class NativeTests(unittest.TestCase):
    def test_all_source_pairs_and_all_transitions(self):
        result = audit.verify()
        self.assertEqual(result["histories"], 576)
        self.assertEqual(result["capture"]["probes"], 737280)
        self.assertEqual(result["projection"]["probes"], 175104)
        self.assertEqual(result["late_answers"], 16128)
        self.assertEqual(result["walk_answers"], 55296)
        self.assertEqual(result["edit_returns"], 3456)
        self.assertEqual(result["circular_order_best_classes"], 492)

    def test_indistinguishable_now_different_after_the_same_edit(self):
        # Both compose to the identity. No answer key enters either process.
        sources = ["01230123", "12303012"]
        observations = audit.invoke("capture", sources)["rows"]
        self.assertNotEqual(observations[0]["code"], observations[1]["code"])
        left, right = audit.invoke("project", [r["code"] for r in observations])["rows"]
        self.assertEqual(left["base"], right["base"])
        self.assertNotEqual(left["edits"][0]["answers"], right["edits"][0]["answers"])

    def test_advance_composes_across_cold_processes(self):
        code = audit.invoke("capture", ["01230123"])["rows"][0]["code"]
        current = code
        g = tuple(range(4))
        for i in (0, 1, 5, 5, 1, 0):
            edit = audit.invoke("project", [current])["rows"][0]["edits"][i]
            g = audit.swap(g, audit.EDITS[i])
            self.assertEqual(edit["answers"], audit.digits(g))
            current = edit["code"]
        self.assertEqual(code, current)

    def test_changed_relation_and_presentation(self):
        task = audit.verified_json(audit.LAB / f"{audit.PANEL}.json", audit.PANEL_SHA)["tasks"][0]
        source = task["source"]

        def reverse(section):
            return section[:3] + ". ".join(reversed(section[3:-2].split(". "))) + ".\n"

        rows = []
        for f, g in itertools.product((0, 1), repeat=2):
            a, b = source["module_f"], source["module_g"]
            _, state = audit.compile_source(reverse(a) if f else a, reverse(b) if g else b)
            rows.append(audit.digits(state.f + state.g))
        cases = audit.invoke("capture", rows + ["10230123", "01231023"])["rows"]
        self.assertEqual(len({r["code"] for r in cases[:4]}), 1)
        self.assertEqual(len({r["code"] for r in cases}), 3)

    def test_fault_and_disabled_controls(self):
        result = audit.invoke("capture", ["01230123"])
        self.assertTrue(result["fault_restored"])
        self.assertTrue(result["walk_rolled_back"])
        self.assertGreater(result["nonzero_toggles"], 0)
        self.assertEqual(result["rows"], [{"code": "11201", "disabled": "00000"}])

    def test_every_unused_code_is_rejected(self):
        valid = {audit.transcript([audit.direct(f, audit.swap(g, e)) for e in audit.EDITS])
                 for f, g in itertools.product(audit.PERMS, repeat=2)}
        unused = {"".join(r) for r in itertools.product("0123", repeat=5)} - valid
        self.assertEqual(len(unused), 448)
        for i, word in enumerate(sorted(unused)):
            if i % 16 == 0:
                audit.host_check(audit.RESERVE + audit.LIMIT)
            p = subprocess.run([audit.ENGINE, "project"], input=word + "\n", text=True,
                               capture_output=True, timeout=5)
            self.assertEqual((p.returncode, p.stdout), (1, ""), word)
            self.assertIn("transcript", p.stderr)

    def test_bad_input_never_releases_partial_results(self):
        for mode, data in (("capture", b"01230123\n01230111\n"), ("project", b"11201\n00000\n"),
                           ("capture", b"0123\x00123\n"), ("capture", b"01230123\n" * 577),
                           ("capture", b"012301230\n"), ("project", b"112014\n"),
                           ("project", b"1120\n"), ("project", b""), ("--run", b"")):
            with self.subTest(mode=mode, length=len(data)):
                p = subprocess.run([audit.ENGINE, mode], input=data, capture_output=True, timeout=10)
                self.assertNotEqual(p.returncode, 0)
                self.assertEqual(p.stdout, b"")


if __name__ == "__main__":
    unittest.main()
