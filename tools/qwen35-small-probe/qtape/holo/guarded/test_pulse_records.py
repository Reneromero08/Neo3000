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


class PacketReconstruction(unittest.TestCase):
    def test_round_to_even_and_signed_zero(self):
        import numpy as np
        import rebuild_pulse as b
        x=np.array([0,0x80000000,0x3f808000,0x3f818000,0x3f808001,0xbf817fff],"<u4")
        np.testing.assert_equal(b.rounded(x.view("<f4")),[0,0x8000,0x3f80,0x3f82,0x3f81,0xbf81])

    def test_rebuild_independent_frame(self):
        import numpy as np
        import pipeline
        import check_words
        import replay_chain
        import rebuild_pulse as b
        rng=np.random.default_rng(82091)
        x=b.rounded(rng.normal(0,.3,(8,1024)))
        w=b.rounded(rng.normal(0,.1,(64,1024)))
        k=rng.normal(0,.2,(64,4)).astype("<f4")
        oracle=replay_chain.reference(x,w,k,"live")
        for repair,seed in [(True,17),(False,0xdeadbeef)]:
            packet,row=b.predict(pipeline,check_words.activation,x,w,k,repair,seed)
            self.assertEqual(packet[64:],pipeline.packet(x,w,k,row["mode"],7))
            self.assertEqual(row["stages"],[replay_chain.stage(a) for a in oracle])
            self.assertEqual(row["activation"],runtime.sha(oracle[-1].tobytes()))
            self.assertEqual(row["tape"],replay_chain.marked(seed))
            self.assertEqual(row["repairs"],int(repair))
            self.assertEqual(row["receipt_bytes"],544+8*64*8)

    def test_reconstruction_custody(self):
        import final_audit
        data=final_audit.event(pulse.ID+"-witness")
        self.assertEqual(final_audit.reconstruct(data),8)
        records=data["verified"]
        records[1]["mismatches"]=["binary"]
        with self.assertRaises(ValueError):
            final_audit.reconstruct(data)
        records[1]["mismatches"]=[]
        records[1]=records[0]
        with self.assertRaises(ValueError):
            final_audit.reconstruct(data)
