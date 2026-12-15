"""Model-free protocol, numerical and adversarial fixtures."""
import json
import struct
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import blind
import all_contrasts
import confirm
import confirm_audit as final
import codebook as cb
import cross_audit
import crossfit
import geometry
import image_audit as audit
import image_channel as c
import image_contact
import isolate
import linear_control
import minilm
import packet_check
import replication as join
import tape
import uncertainty as stats
import within_digit


class Coordinates(unittest.TestCase):
    def test_schedule_and_reordered_views(self):
        rng = np.random.default_rng(478)
        k = bytes(range(32))
        sender = dict(anchors=rng.normal(size=(32, 8)), on=rng.normal(size=(64, 8)),
                      off=np.ones((64, 8)))
        digest = c.digest(join.encode(blind.directions(k, b"goal")))
        with patch.object(isolate, "COMMITMENT", blind.commit(k)), patch.object(isolate, "GOALS", digest):
            wire = join.request(k, sender)
            self.assertEqual(len(wire), 22528)
            self.assertRaises(ValueError, isolate.unpack_request, wire+b"x", blind)
            planes = np.zeros((2, 64, 8, 2))
            for j, order in enumerate(blind.orders(k)):
                planes[j] = order[:, None, None]
            received = dict(inputs=c.digest(wire), views={n:planes.tolist() for n in isolate.ARMS})
            records = join.rejoin(k, sender, received)
            self.assertEqual(records["aligned"]["views"][51][1][0], 51)
            received["views"]["wrong_pairs"][1][0][0][0] += .1
            self.assertRaises(ValueError, join.rejoin, k, sender, received)
            self.assertRaises(ValueError, join.request, bytes(32), sender)

    def test_interval(self):
        self.assertAlmostEqual(stats.exact_interval(64, 64)[0], .025**(1/64))
        self.assertEqual(stats.exact_interval(0, 64)[0], 0)
        self.assertEqual(stats.paired([.5]*64)["interval"], [.5, .5])
        self.assertEqual(stats.discordance([1]*8, [0]*8)["p"], 2/256)
        self.assertRaises(ValueError, stats.paired, [np.nan, 3])


class Tape(unittest.TestCase):
    def test_independent_dyadic_calculation(self):
        # Negative product and carry between limbs, two distinct layouts.
        for width in (8, 16, 36):
            for disabled in (True, False):
                leaves = width//4
                h = np.zeros(1024, dtype="<f4")
                h[:2] = (2, -3)
                w = np.zeros((4, 1024), dtype="<f4")
                w[:, :2] = [[1, 1], [0, 1], [3, 0], [0, 0]]
                arg = struct.pack("<III", 11, 200, 0)+h.tobytes()+tape.bf16(w)+struct.pack("<I", disabled)
                nodes = b"".join(struct.pack("<III20x",0x4e454f0c, k*12304, 12304)
                                 for k in range(leaves)) + bytes(64)
                header = struct.pack("<II4H", 0x52493434,1,leaves+2,leaves+2,0,0)
                ir = header + nodes + arg*leaves
                raw = struct.pack("<8s4I32s2I", b"HOLO140", 1, 44, 0, len(ir),
                                  bytes.fromhex(c.digest(ir)),17,0) + ir
                start = packet_check.tape(17)
                mid = bytearray(start)
                if not disabled:
                    for idx, n in enumerate([2, 0, 6, 0, -3, -3]):
                        section = slice(72*idx,72*(idx+1))
                        old = int.from_bytes(mid[section],"little")
                        mid[section] = ((old+(n << 282)) % (2**576)).to_bytes(72,"little")
                profile = [0]*width if disabled else [-1,-3,6,0]*leaves
                row = dict(seed=17, packet=c.digest(raw), scores=width, disabled=disabled,
                           tape=c.digest(start), mid=c.digest(mid), profile=c.bind(profile),
                           consumer=43 if disabled else 45)
                packet_check.validate(raw, row)
                for key in ("mid", "packet", "profile"):
                    with self.assertRaises(ValueError):
                        packet_check.validate(raw, dict(row, **{key:"ff"*32}))


class Channel(unittest.TestCase):
    def test_final_gate_cannot_trade_one_criterion_for_another(self):
        entry = dict(hits=107,skill=.14,exhaustive=.13)
        values = {str(j):dict(hits=54,skill=.01,exhaustive=.01) for j in range(4)}
        values["aligned"] = entry
        paired = dict(interval=[.001,.3],gain_interval=[.001,.2])
        within = dict(p=.005,reduction=.05)
        def ok():
            return all(final.gates(values,[.005,.005],within,paired).values())
        self.assertTrue(ok())
        for field,value in (("hits",106),("skill",.11999),("exhaustive",.11999)):
            with patch.dict(entry,{field:value}):
                self.assertFalse(ok())
        paired["gain_interval"][0] = 0.
        self.assertFalse(ok())

    def test_final_shape_and_pairing(self):
        rng = np.random.default_rng(6814)
        n,l,m = confirm.SPLIT
        self.assertEqual(confirm.SPLIT,final.SPLIT)
        x = rng.integers(17,size=(n+l+m,64),dtype=np.uint8)
        y = rng.integers(10,size=n+l+m)
        p = rng.permutation(m)
        data = (x,y,np.stack([p,np.roll(p,1)]))
        self.assertEqual(len(final.transport(data)),64*(n+m))
        with final.final_size():
            synthetic = linear_control.solve(data,None)
        self.assertEqual(c.SPLIT,(512,768,128))
        self.assertEqual(synthetic["aligned"].shape,(m,26))
        with self.assertRaisesRegex(ValueError,"synthetic"):
            with final.final_size():
                raise ValueError("synthetic")
        self.assertEqual(c.SPLIT,(512,768,128))

    def test_exhaustive_loss_and_half_step(self):
        rng = np.random.default_rng(529)
        truth = rng.normal(size=(8,16))
        avg = np.zeros(16)
        x = np.column_stack((rng.random((8,10)),2*truth))
        corrected = final.half_step(x,avg)
        np.testing.assert_array_equal(x[:,:10],corrected[:,:10])
        np.testing.assert_array_equal(truth,corrected[:,10:])
        q = all_contrasts.masks()
        errors = all_contrasts.errors(2*truth,truth,q)
        np.testing.assert_allclose(errors.diagonal(),all_contrasts.mse(truth))
        np.testing.assert_allclose(all_contrasts.mse(truth+1),all_contrasts.mse(truth))
        pair = final.compare(truth,avg,x[:,10:],corrected[:,10:])
        self.assertEqual(pair["interval"],[1.,1.])
        np.testing.assert_allclose(pair["gain_interval"],[1.,1.])

    def test_tape_to_message(self):
        x = [[1.,3.],[2.,4.],[5.,8.]]
        on = [[-2.,6.],[0.,7.],[6.,11.]]
        off = [[-4.,3.]]*3
        self.assertEqual(packet_check.affine(x,on,off),0)
        self.assertRaises(ValueError,packet_check.affine,x,on[::-1],off)
        on[0][1] += .001
        self.assertRaises(ValueError,packet_check.affine,x,on,off)

    def test_native_reconstruction_and_paired_intervention(self):
        rng = np.random.default_rng(245)
        x = rng.integers(17, size=(1408,64), dtype=np.uint8)
        y = rng.integers(10,size=1408)
        p = rng.permutation(128)
        data = x,y,np.stack([p,np.roll(p,1)])
        class Direct:
            def measure(self, obs, bank, disabled):
                w = tape.floats(bank).reshape(-1,1024).astype(float)
                return np.zeros(len(w)) if disabled else w @ obs
        raw = np.frombuffer(audit.wire(data),dtype=np.uint8).reshape(640,64)
        ordinary = c.send(raw,np.tanh,Direct(),vars(tape))
        both = crossfit.send(c,geometry,raw,np.tanh,Direct(),vars(tape))
        self.assertEqual(both["channels"]["native"]["frame"],ordinary["frame"])
        old = c.receive(json.loads(audit.wire(data,ordinary)),np.tanh,geometry)
        blob = cross_audit.wire(data,both)
        results = crossfit.receive(c,geometry,json.loads(blob),np.tanh)["conditions"]
        self.assertEqual(results["native_native"]["map_hash"],old["map_hash"])
        self.assertEqual(results["native_native"]["predictions"]["aligned"],old["predictions"]["aligned"])
        self.assertEqual(len(results),4)
        y[-128:] = 0
        x[-128:] = 16
        self.assertEqual(blob,cross_audit.wire(data,both))

    def test_bypass_cannot_see_test_labels(self):
        rng = np.random.default_rng(67)
        x = rng.integers(17, size=(1408, 64), dtype=np.uint8)
        y = rng.integers(10, size=1408)
        p = rng.permutation(128)
        data = (x, y, np.stack([p, np.roll(p, 7)]))
        ref = linear_control.solve(data, None)
        y[-128:] = (y[-128:]+1) % 10
        repeat = linear_control.solve(data, None)
        for k, z in ref.items():
            np.testing.assert_allclose(z, repeat[k], atol=1e-9, rtol=0)
        self.assertLess(np.ptp(ref["suppressed"], axis=0).max(), 1e-9)
        self.assertGreater(np.ptp(ref["aligned"], axis=0).max(), .01)

    def test_class_only_lookup_cannot_pass(self):
        labels = np.repeat([0, 1], 8)
        rng = np.random.default_rng(12)
        target = labels + rng.normal(0,.2,16)
        error = (target[:, None]-labels[None, :])**2
        prototype = within_digit.conditional(error, labels, 999)
        self.assertAlmostEqual(prototype["reduction"], 0)
        self.assertEqual(prototype["p"], 1.)
        exact = within_digit.conditional((target[:, None]-target[None, :])**2, labels, 999)
        self.assertAlmostEqual(exact["reduction"], 1.)
        self.assertLess(exact["p"], .005)
        self.assertRaises(ValueError, within_digit.conditional, error, np.arange(16))

    def test_blinding(self):
        rng = np.random.default_rng(207)
        data = (rng.integers(17, size=(1408, 64), dtype=np.uint8),
                rng.integers(10, size=1408), np.stack([np.arange(128), np.arange(127,-1,-1)]))
        s = dict(frame=rng.normal(size=(512, 8)).tolist(), on=rng.normal(size=(128, 8)),
                 off=np.zeros((128, 8)))
        a = audit.wire(data)
        b = audit.wire(data, s)
        self.assertEqual(len(a), 640*64)
        data[1][-128:] = (data[1][-128:]+1)%10
        self.assertEqual(audit.wire(data), a)
        self.assertEqual(audit.wire(data, s), b)
        data[0][-128:] = 0
        self.assertNotEqual(audit.wire(data), a)
        self.assertEqual(audit.wire(data, s), b)

    def test_synthetic_link(self):
        rng = np.random.default_rng(1334)
        x = rng.integers(17, size=(1408, 64), dtype=np.uint8)
        y = rng.integers(10, size=1408)
        schedules = np.array([np.arange(128), np.roll(np.arange(128), 1)])
        split = (x, y, schedules)

        class Rig:
            def measure(self, h, bank, disabled):
                return np.zeros(8) if disabled else tape.floats(bank).reshape(8, 1024) @ h

        stream = np.frombuffer(audit.wire(split), np.uint8).reshape(640, 64)
        sent = c.send(stream, np.tanh, Rig(), vars(tape))
        self.assertEqual(np.shape(sent["frame"]), (512,8))
        wire = json.loads(audit.wire(split, sent))
        results = c.receive(wire, np.tanh, geometry)
        self.assertEqual(set(results["predictions"]), set(c.ARMS))
        for key, (a, b) in results["predictions"].items():
            np.testing.assert_allclose(np.roll(a, 1, axis=0), b, rtol=0, atol=1e-9)
        wire["messages"][1][0][1][3] += .3
        self.assertRaises(ValueError, c.receive, wire, np.tanh, geometry)

    def test_single_position_exact_attention(self):
        # No learned weights. Reuse a synthetic layer six times.
        r = np.random.default_rng(546)
        def mat(m, n):
            return (.01*r.standard_normal((m, n))).astype("<f4")
        w = {"embeddings.position_embeddings.weight":mat(1,384),
             "embeddings.token_type_embeddings.weight":mat(1,384)}
        def ln(key):
            w[key+".weight"] = np.ones(384, dtype="<f4")
            w[key+".bias"] = np.zeros(384, dtype="<f4")
        ln("embeddings.LayerNorm")
        for depth in range(6):
            prefix = f"encoder.layer.{depth}."
            for k in ("attention.output.LayerNorm", "output.LayerNorm"):
                ln(prefix+k)
            for k in ("attention.self.query", "attention.self.key", "attention.self.value",
                      "attention.output.dense", "intermediate.dense", "output.dense"):
                m, n = {"intermediate.dense":(24,384), "output.dense":(384,24)}.get(k,(384,384))
                w[prefix+k+".weight"] = mat(m, n)
                w[prefix+k+".bias"] = np.zeros(m, dtype="<f4")
        self.assertLess(minilm.conformance(w)["maximum"], 3e-4)
        self.assertRaises(ValueError, minilm.encode, w, np.zeros((6, 256)))

    def test_v14_integer_reference(self):
        base = np.eye(16, 64)
        bank = cb.books(base)
        raw = cb.oracle(bank[0], bank[0], *cb.TRIALS[0])
        self.assertEqual(raw["gram_max_q12"], 0)
        self.assertEqual(raw["ret_0pct"], 16)
        self.assertEqual(raw["bind_8"], 1)
        self.assertRaises(ValueError, cb.check, [raw]*4, bank, *cb.TRIALS[0])
        self.assertRaises(ValueError, cb.books, np.zeros_like(base))

    def test_controller_bindings(self):
        for module, pin in image_contact.SOURCES.items():
            self.assertEqual(c.digest(Path(__file__).with_name(module+".py").read_bytes()), pin)
        for module, pin in isolate.PINS.items():
            self.assertEqual(c.digest(Path(__file__).with_name(module+".py").read_bytes()), pin)


if __name__ == "__main__":
    unittest.main()
