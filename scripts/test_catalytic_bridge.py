"""CPU-only finite calibration and adversarial controls for the symbolic relay."""

import itertools
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import catalytic_bridge as bridge
import check_catalytic_bridge as check
from catalytic_bridge import Meter, Relations, relay


IDENT = (0, 1, 2, 3)
PERMS = tuple(itertools.permutations(IDENT))
NONLINEAR = (0, 0, 0, 1)


class RelayTests(unittest.TestCase):
    def test_all_histories_keep_current_and_future_distinctions(self):
        # A single shared injective replacement suffices to distinguish
        # the sources when both the original and later answers are kept.
        tape = bytearray([0xA5])
        current, future, pairs = set(), set(), set()
        for f, g in itertools.product(PERMS, repeat=2):
            source = Relations(f, g)
            before = tuple(source.borrow(x, tape) for x in IDENT)
            updated = replace(source, g=IDENT)
            after = tuple(updated.borrow(x, tape) for x in IDENT)
            current.add(before)
            future.add(after)
            pairs.add((before, after))
            self.assertEqual(tape[0], 0xA5)
        self.assertEqual({
            "current": len(current), "replacement_only": len(future),
            "current_and_replacement": len(pairs),
        }, check.decision_classes())

    def test_same_present_diverges_under_the_same_later_update(self):
        left = Relations(IDENT, IDENT)
        right = Relations((1, 2, 3, 0), (3, 0, 1, 2))
        tape = bytearray([0xCD])

        def ask(state):
            answers = tuple(state.borrow(x, tape) for x in IDENT)
            self.assertEqual(tape[0], 0xCD)
            return answers

        self.assertEqual(ask(left), ask(right))
        for k in PERMS:
            self.assertNotEqual(ask(replace(left, g=k)), ask(replace(right, g=k)))

    def test_all_permutations_and_accumulators(self):
        tape = bytearray(1)
        for f, g in itertools.product(PERMS, repeat=2):
            state = Relations(f, g)
            for x, d, initial in itertools.product(IDENT, repeat=3):
                tape[0] = 0xFC | d
                self.assertEqual(state.borrow(x, tape, initial=initial), initial ^ g[f[x]])
                self.assertEqual(tape[0], 0xFC | d)

    def test_all_second_maps_with_and_without_correction(self):
        # F = identity supplies all four possible shifts. Permutations alone
        # would miss every case requiring the third coordinate.
        tape = bytearray(1)
        affine = 0
        for g in itertools.product(IDENT, repeat=4):
            state = Relations(IDENT, g)
            is_affine = (g[0] ^ g[1] ^ g[2] ^ g[3]) == 0
            affine += is_affine
            if not is_affine:
                with self.assertRaisesRegex(ValueError, "non-affine"):
                    state.borrow(1, tape)
            for x, d, initial in itertools.product(IDENT, range(8), IDENT):
                tape[0] = 0xB8 | d
                actual = state.borrow(x, tape, width=3, initial=initial)
                self.assertEqual(actual, initial ^ g[x])
                self.assertEqual(tape[0], 0xB8 | d)
                if is_affine:
                    self.assertEqual(state.borrow(x, tape, initial=initial), actual)
                    self.assertEqual(tape[0], 0xB8 | d)

            # Disable only the nonlinear correction. Every non-affine map
            # must now have a wrong decision with perfectly restored memory.
            with patch.object(bridge, "_correction", lambda dirty, delta: 0):
                mistakes = 0
                for x, d in itertools.product(IDENT, range(8)):
                    tape[0] = d
                    mistakes += state.borrow(x, tape, width=3) != g[x]
                    self.assertEqual(tape[0], d)
                self.assertEqual(mistakes == 0, is_affine)
        self.assertEqual(affine, 64)

    def test_zero_seed_can_hide_a_broken_projection(self):
        with patch.object(bridge, "_correction", lambda dirty, delta: 0):
            for d, expected in ((0, 0), (2, 1)):
                tape = bytearray([d])
                self.assertEqual(relay(IDENT, NONLINEAR, 1, tape, width=3), expected)
                self.assertEqual(tape[0], d)
        self.assertEqual(relay(IDENT, NONLINEAR, 1, tape, width=3), 0)

    def test_mid_read_failure_uncomputes_on_the_same_byte(self):
        tape = bytearray([0xB6])
        observed = []

        def inject(dirty, delta):
            observed.append(tape[0])
            if len(observed) == 2:
                raise RuntimeError("read fault")
            return 0

        with patch.object(bridge, "_correction", inject):
            with self.assertRaisesRegex(RuntimeError, "read fault"):
                relay(IDENT, NONLINEAR, 3, tape, width=3)
        self.assertEqual(observed, [0xB6, 0xB1])
        self.assertEqual(tape[0], 0xB6)
        self.assertEqual(relay(IDENT, NONLINEAR, 3, tape, width=3), 1)
        self.assertEqual(tape[0], 0xB6)

    def test_failed_instrumentation_cannot_strand_the_loan(self):
        tape = bytearray([0x82])
        for fail_on in (1, 2):
            writes = []

            class FailingMeter(Meter):
                def record_toggle(self):
                    writes.append(tape[0])
                    if len(writes) == fail_on:
                        raise RuntimeError("meter fault")
                    super().record_toggle()

            with self.assertRaisesRegex(RuntimeError, "meter fault"):
                relay(IDENT, IDENT, 1, tape, meter=FailingMeter())
            self.assertEqual(writes, [0x83, 0x82])
            self.assertEqual(tape[0], 0x82)

    def test_no_effect_when_the_loan_cannot_change(self):
        state = Relations((1, 0, 3, 2), (2, 0, 3, 1))
        tape = bytearray([0xED])
        enabled, disabled = Meter(), Meter()
        good = [state.borrow(x, tape, meter=enabled) for x in IDENT]
        with patch.object(bridge, "_lift", lambda value, width: 0):
            bad = [state.borrow(x, tape, meter=disabled) for x in IDENT]
        self.assertEqual(enabled, disabled)
        self.assertEqual(tape[0], 0xED)
        self.assertEqual(bad, [state.g[0]] * 4)
        self.assertEqual(sum(a == b for a, b in zip(good, bad)), 1)

    def test_mutations_and_consistent_renaming(self):
        f, g = (1, 0, 3, 2), (0, 2, 3, 1)
        tape = bytearray([0xFE])
        original = [relay(f, g, x, tape) for x in IDENT]
        for a, b in ((IDENT, g), (f, IDENT), ((2, 3, 0, 1), g), (f, (1, 3, 0, 2))):
            self.assertNotEqual([relay(a, b, x, tape) for x in IDENT], original)
        for p in PERMS:
            renamed_f = tuple(p[v] for v in f)
            renamed_g = tuple(g[p.index(v)] for v in IDENT)
            self.assertEqual([relay(renamed_f, renamed_g, x, tape) for x in IDENT], original)
        self.assertEqual(tape[0], 0xFE)

    def test_rejection_precedes_loan_mutation(self):
        for bad in ((0, 1, 2), (0, 1, 2, 3, 0), (0, 1, 2, -1), (0, 1, 2, 4),
                    (0, 1, 2, True), (0, 1, 2, 3.0), list(IDENT)):
            for f, g in ((bad, IDENT), (IDENT, bad)):
                with self.assertRaises(ValueError):
                    Relations(f, g)
        for tape in (bytearray(), bytearray(2), b"\x00", [0]):
            with self.assertRaises(ValueError):
                relay(IDENT, IDENT, 0, tape)
        for x, kw in ((-1, {}), (4, {}), (True, {}), (0, {"width": 2.0}),
                      (0, {"width": 1}), (0, {"initial": 4}), (0, {"initial": False})):
            tape, meter = bytearray([0x37]), Meter()
            with self.assertRaises(ValueError):
                relay(IDENT, IDENT, x, tape, meter=meter, **kw)
            self.assertEqual((tape[0], meter), (0x37, Meter()))


class PanelTests(unittest.TestCase):
    def test_pinned_panel_and_logical_cost(self):
        report = check.panel_check()
        self.assertEqual(report["questions"], 16)
        self.assertEqual(report["correct_and_restored"], 64)
        self.assertEqual(report["disabled_correct"], {"F": 16, "G": 16})
        self.assertEqual(report["best_without_f"], 14)
        self.assertEqual(report["permutation_classes"], {
            "current": 24, "replacement_only": 24, "current_and_replacement": 576,
        })
        costs = report["logical_accesses"]
        self.assertEqual(costs["direct"], vars(Meter(64, 64, 0, 0)))
        self.assertEqual(costs["relay"], vars(Meter(128, 384, 256, 128)))
        self.assertEqual(costs["cached"], {
            "setup": vars(Meter(16, 16, 0, 0)), "cache_writes": 16, "cache_reads": 64,
        })
        with self.assertRaisesRegex(ValueError, "unexpected bytes"):
            check.verified_json(check.LAB / f"{check.PANEL}.json", "0" * 64)

    def test_slice_identity_and_presentation(self):
        tasks = check.verified_json(check.LAB / f"{check.PANEL}.json", check.PANEL_SHA)["tasks"]
        for task in tasks:
            modules = [task["source"][name] for name in ("module_f", "module_g")]
            reordered = []
            for kind, text in zip("FG", modules):
                links = list(check.index_section(kind, text).values())
                for link in links:
                    with self.assertRaisesRegex(ValueError, "stale"):
                        link.resolve(text + "!")
                    with self.assertRaises(ValueError):
                        replace(link, start=-1).resolve(text)
                    with self.assertRaises(ValueError):
                        replace(link, symbol="@F/!").resolve(text)
                rows = [text[link.start:link.stop] for link in links]
                reordered.append(f"{kind}: " + " ".join(reversed(rows)) + "\n")
                with self.assertRaises(ValueError):
                    check.index_section(kind, text.replace(rows[1], rows[0]))
                with self.assertRaises(ValueError):
                    check.index_section(kind, text + "extra")
            self.assertEqual(check.compile_source(*modules), check.compile_source(*reordered))


if __name__ == "__main__":
    unittest.main()
