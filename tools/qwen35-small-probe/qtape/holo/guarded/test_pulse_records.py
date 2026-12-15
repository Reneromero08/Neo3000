"""Counterfactual witness and tamper controls over the committed eight-step trial."""
import json
import unittest

import neural_chain
import pulse
import pulse_audit as witness
import runtime


class PulseEvidence(unittest.TestCase):
    def setUp(self):
        def read(stem):
            return (witness.LAB/(stem+".json")).read_bytes()
        self.result = json.loads(read(pulse.ID))
        self.predictions = json.loads(read(pulse.ID+"-predictions"))
        self.parent = json.loads(read(neural_chain.ID+"-predictions"))

    def check(self):
        # Re-seal locally. Exercise semantic checks even if an outer hash is replaced.
        raw = runtime.encode(self.predictions)+b"\n"
        self.result["predictions"] = runtime.sha(raw)
        return witness.audit(self.result,raw,self.parent)

    def test_evidence(self):
        result = witness.read()
        self.assertEqual(result["predicates"],56)
        self.assertTrue(result["passed"])
        for mask in result["masks"].values():
            self.assertEqual(mask["conv"],[4,5,6,7])
            self.assertEqual(mask["A/A_by_B"],[4,5,6,7,8])

    def test_repair_and_restoration(self):
        arm = self.predictions["panels"][0]["arms"]["repair"]
        arm["repairs"] = 0
        arm["returned"] = "0"*64
        result = self.check()
        self.assertFalse(result["passed"])
        self.assertEqual(set(result["failures"]),{"167407/repair/repairs","167407/repair/closure"})

    def test_swapped_signal(self):
        panel = self.predictions["panels"][1]
        panel["paths"]["A_by_B"]["signal"] = panel["arms"]["A"]["activation"]
        with self.assertRaisesRegex(ValueError,"crossed arm"):
            self.check()

    def test_last_step_causal_failure(self):
        paths = self.predictions["panels"][1]["paths"]
        paths["B_by_A"]["hidden"]["steps"][-1] = paths["B"]["hidden"]["steps"][-1]
        self.assertEqual(self.check()["failures"],["167408/B/B_by_A"])

    def test_damaged_oracle(self):
        self.result["truth"][0]["A"]["words"][0]["differences"] = 1
        self.assertEqual(self.check()["failures"],["167407/A/oracle"])
