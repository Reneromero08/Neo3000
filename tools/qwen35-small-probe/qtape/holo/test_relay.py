"""Offline adversarial protocol tests. The analytic fixture never loads a model."""
import copy
from contextlib import contextmanager
import unittest

import numpy as np

import blind
import geometry
import relay_analysis as analysis
import relay_tables
import tape


class Protocol(unittest.TestCase):
    def setUp(self):
        self.secret = bytes(range(32))  # Test-only, never a scientific challenge.
        self.commit = blind.commit(self.secret)
        self.code = np.zeros((blind.N, 8))
        self.code[:, :2] = blind.directions(self.secret, b"goal")

    def factory(self):
        def predict(packet):
            m, h = blind.unpack(packet)
            self.assertEqual(len(packet), 80)
            z = complex(*m[:2]) * complex(*h).conjugate()
            views = z * np.exp(-1j*np.arange(8) * np.pi/4)
            return np.stack([views.real, views.imag], axis=1)
        return predict

    def collect(self, make=None):
        return blind.capture(self.secret, self.commit, self.code, make or self.factory)

    def test_query_boundary(self):
        seen = []
        def make():
            def predict(packet):
                seen.append(packet)
                return self.factory()(packet)
            return predict
        record = self.collect(make)
        result = blind.score(record, blind.seal(record), self.secret, self.commit, self.code)
        for key in ("averaged", "single"):
            self.assertEqual(result[key]["within_22_5"], 64)
        self.assertEqual(len(seen), 128)
        self.assertCountEqual(seen[:64], seen[64:])
        self.assertTrue(all(x != y for x, y in zip(seen[:64], seen[64:], strict=True)))
        self.assertRaises(ValueError, blind.unpack, seen[0]+b"index")
        self.assertRaises(ValueError, blind.unpack, bytes(80))
        self.assertRaises(ValueError, blind.unpack, blind.PACKET.pack(*([np.nan]*10)))

    def test_break_index_shortcut(self):
        def make():
            pos = iter(range(64))
            def indexed(_):
                i, j = divmod(next(pos), 8)
                z = np.exp(1j*(i-j-np.arange(8))*np.pi/4)
                return np.column_stack([z.real, z.imag])
            return indexed
        with self.assertRaisesRegex(ValueError, "presentation order"):
            self.collect(make)
        self.code.fill(0)
        record = self.collect()
        r = blind.score(record, blind.seal(record), self.secret, self.commit, self.code)
        self.assertEqual(r["averaged"]["within_22_5"], 0)

    def test_binding(self):
        record = self.collect()
        digest = blind.seal(record)
        stale = copy.deepcopy(record)
        stale["views"][0][0][1] += .2
        for data, key, code in [(stale, self.secret, self.code), (record, bytes(32), self.code),
                                (record, self.secret, self.code[::-1])]:
            with self.assertRaises(ValueError):
                blind.score(data, digest, key, self.commit, code)
        with self.assertRaisesRegex(ValueError, "order mismatch"):
            blind.score(stale, blind.seal(stale), self.secret, self.commit, self.code)
        self.assertRaises(ValueError, blind.capture, self.secret, "invalid", self.code, self.factory)
        self.assertRaises(ValueError, blind.capture, self.secret, self.commit, self.code[:-1], self.factory)
        self.assertRaises(ValueError, self.collect, lambda: lambda _: np.full((8, 2), np.nan))

    def test_paired_controls_and_bundle(self):
        base = np.eye(2, 1024)
        def analytic():
            return blind.geometric_receiver(np.eye(8), lambda x: x[:, :2] @ base, base)
        def inverse():
            return lambda packet: -self.factory()(packet)
        arms = dict(aligned=self.factory, analytic=analytic, unaligned=inverse, wrong_pairs=inverse)
        dead = np.zeros_like(self.code)
        rows = blind.collect_arms(self.secret, self.commit, self.code, dead, arms)
        seal = blind.seal(rows)
        args = self.secret, self.commit, self.code, dead
        result = blind.grade_arms(rows, seal, *args)
        self.assertTrue(result["transfer"])
        self.assertFalse(result["rotation_improves"])
        self.assertAlmostEqual(result["error_minus_geometry_deg"], 0, places=5)
        rows.pop("analytic")
        self.assertRaises(ValueError, blind.grade_arms, rows, seal, *args)
        self.assertRaises(ValueError, blind.grade_arms, rows, blind.seal(rows), *args)
        self.assertRaises(ValueError, blind.collect_arms, *args[:-1], self.code, arms)

    def test_private_views_use_one_message(self):
        basis = np.eye(2, 1024, k=2)
        def decode(x):
            a = (x[:, 0]+1j*x[:, 1]) * (x[:, 2]-1j*x[:, 3]) * 2
            return np.column_stack([a.real, a.imag])
        def make():
            return blind.neural_receiver(lambda x: x, np.eye(8),
                                         lambda c: c[:, :2] @ np.eye(2, 1024), decode, basis)
        record = self.collect(make)
        r = blind.score(record, blind.seal(record), self.secret, self.commit, self.code)
        self.assertAlmostEqual(r["averaged"]["cosine"], 1.0)
        self.assertAlmostEqual(r["single"]["cosine"], 1.0)

    def test_orthogonal_relabelling(self):
        rng = np.random.default_rng(71204)
        x, y = rng.normal(size=(2, 32, 8))
        z = rng.normal(size=(64, 8))
        base = z @ geometry.orthogonal(x, y)
        for sign in (1, -1):
            q, _ = np.linalg.qr(rng.normal(size=(8, 8)))
            q[:, 0] *= sign * np.linalg.det(q)
            r = geometry.orthogonal(x @ q, y)
            np.testing.assert_allclose(z @ q @ r, base, rtol=0, atol=1e-12)
            self.assertGreater(np.linalg.norm(z @ q @ geometry.orthogonal(x, y) - base), 1)

    def test_wire_and_resource_lifetime(self):
        rng = np.random.default_rng(131215)
        a, b, h = rng.normal(0, .02, (3, 2, 1024))
        class Fixture:
            qkv = tape.bf16(rng.normal(size=(4, 1024)))
            def measure(self, x, bank, disabled=False):
                return np.zeros(36) if disabled else tape.floats(bank).reshape(36, 1024) @ x

        def synthetic(x):
            return np.sin(50*x) + np.cos(90*x)

        calls = []
        @contextmanager
        def opened():
            self.assertTrue(not calls or calls[-1] == "closed")
            calls.append("open")
            try:
                yield synthetic
            finally:
                calls.append("closed")
        rig = Fixture()
        frame, on, off = blind.sender(synthetic, rig, vars(tape), a, self.code[:, :2])
        factories = blind.fit_receivers(synthetic, rig, vars(tape), frame, b, h, opened)
        data = blind.collect_arms(self.secret, self.commit, on, off, factories)
        scored = blind.grade_arms(data, blind.seal(data), self.secret, self.commit, on, off)
        self.assertEqual(len(scored["arms"]), 5)
        self.assertEqual(calls, ["open", "closed"] * 8)
        self.assertEqual(scored["arms"]["aligned"]["queries"], 64)


class Archive(unittest.TestCase):
    def test_stale_paper_fails(self):
        data = analysis.analyze()
        doc = relay_tables.REPORT.read_text(encoding="utf-8")
        relay_tables.check(doc, data)
        for value in ("0.92533", "1,063,182,585", analysis.PANELS["bearing"][2]):
            self.assertRaises(ValueError, relay_tables.check, doc.replace(value, "changed"), data)

    def test_old_grid_and_secondary_analysis(self):
        results = analysis.analyze()
        for name in analysis.PANELS:
            d = results[name]
            self.assertEqual(d["index_only"]["within_22_5"], 64)
            self.assertEqual(d["assignments"]["tail"], 2)
            self.assertEqual(d["assignments"]["cyclic_tail"], 1)
        fresh = results["compass"]
        self.assertLess(fresh["spread_deg"], 1e-10)
        self.assertEqual(fresh["sensitivity"], {"20": 40, "22.5": 48, "25": 56})
        self.assertEqual(results["retrieval"]["metrics"]["within_22_5"], 7)
        self.assertRaises(ValueError, analysis.nearest, np.zeros((2, 8)),
                          np.zeros((1, 8)), np.arange(2))


if __name__ == "__main__":
    unittest.main()
