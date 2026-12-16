"""Additional public diagnostics after initial replay. Run with the built libraries."""
import ctypes as c
import os
from pathlib import Path
import subprocess
import unittest

import numpy as np

from compact import compile_table
from fixture import exact, pool, questions, worlds
from qualify import open_table
from replay import Readers


class TestChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = Path(os.environ['TMPDIR']).resolve()
        cls.r = Readers(cls.build)
        cls.lookup = staticmethod(open_table(cls.build/'compact.so'))
        cls.x, _ = pool()

    def test_paired_cycles(self):
        # The two graphs have the SAME square on the discrete vertices.
        # Only a change at the visited interior vertex can break the tie.
        for keys, _, order, _, rng in worlds(self.x):
            a, cue = questions(keys, rng)
            rings = []
            for step in (1, -1):
                e = np.arange(len(keys))
                e[:4] = (e[:4] + step) % 4
                rings.append(np.stack([keys, keys[e]], axis=1)[order])
            fused = [compile_table(t, fused=True, quantized=True) for t in rings]
            self.assertEqual(fused[0], fused[1])
            for i in range(len(keys)):
                y = self.lookup(fused[0], a[i], cue[i])
                for t in rings:
                    self.assertTrue(exact(self.r.query(t, a[i], cue[i]), y))
            for t, middle in zip(rings, (1, 3)):
                before, _, answer = self.r.trace(t, a[0], cue[0])
                self.assertTrue(exact(before, keys[middle]) and exact(answer, keys[2]))
                for changed in (1, 3):
                    edit = t.copy()
                    edit[np.all(t[:, 0] == keys[changed], axis=1), 1] = keys[4]
                    cache = compile_table(edit, fused=True, quantized=True)
                    expected = keys[4 if changed == middle else 2]
                    self.assertTrue(exact(self.lookup(cache, a[0], cue[0]), expected))
                    self.assertTrue(exact(self.r.query(edit, a[0], cue[0]), expected))

    def test_live_crossed_rescue(self):
        # Live ABI only. Cross source output and destination key swap.
        # The rescue never changes either destination's payload.
        for keys, _, order, stream, rng in worlds(self.x):
            a, cue = questions(keys, rng)
            row = np.argsort(order)
            for replace in (False, True):
                for relabel in (False, True):
                    t = stream.copy()
                    if replace:
                        t[row[0], 1] = keys[4]
                    if relabel:
                        t[row[[1, 4]], 0] = t[row[[4, 1]], 0]
                    expected = keys[5 if replace != relabel else 2]
                    self.assertTrue(exact(self.r.query(t, a[0], cue[0]), expected))

    def test_live_analog_intervention(self):
        # Modify only the first value, off the set of valid graph edges.
        # Measure the predicted radial effect with no trace / donor option.
        for k, _, order, stream, rng in worlds(self.x):
            a, cue = questions(k, rng)
            probe = stream.copy()
            i = int(np.flatnonzero(order == 0)[0])
            probe[i, 1, 0] += .08
            d = np.sum((probe[i, 1] - k[1])**2)
            distances = np.linalg.norm(probe[i, 1] - k, axis=1)
            self.assertGreater(np.min(np.delete(distances, 1)), .12)
            w = (.12**2 - d)/(.12**2 - .04**2)
            self.assertAlmostEqual(w, .625)
            y = self.r.query(probe, a[0], cue[0])
            np.testing.assert_allclose(y, w*k[2], atol=1e-15, rtol=0)

    def test_kernel_interior_and_cutoffs(self):
        # Small synthetic isolated probe, including the two breakpoints.
        eye = np.eye(32)
        rows = np.stack([[eye[0], eye[1]], [eye[1], eye[2]]])
        for delta, gain in ((0., 1.), (.04, 1.), (.08, .625), (.12, 0.), (.15, 0.)):
            rows[0, 1, 3] = delta
            y = self.r.query(rows, eye[0], np.zeros(32))
            np.testing.assert_allclose(y, gain*eye[2], atol=1e-15, rtol=0)

    def test_invalid(self):
        x, _, _, stream, _ = next(worlds(self.x))
        for rows in (stream[:, :1].copy(), stream[:0], np.tile(stream, (10, 1, 1))):
            with self.assertRaises(ValueError):
                self.r.query(rows, x[0], x[1])
        with self.assertRaises(ValueError):
            self.r.query(stream, x[0], np.full(32, np.nan))
        with self.assertRaises((TypeError, c.ArgumentError)):
            self.r.query(stream, x[0].astype('f4'), x[1])
        with self.assertRaises(ValueError):
            self.r.trace(stream, x[0], x[1], mode=7)
        packed = compile_table(stream, fused=True, quantized=True)
        for bad in (b'', packed[:-1], packed+b'X', b'\xff'+packed[1:]):
            with self.assertRaises(ValueError):
                self.lookup(bad, x[0], x[1])
        with self.assertRaises(ValueError):
            compile_table(np.repeat(stream[:1], 8, axis=0), fused=False, quantized=True)

    def test_single_target(self):
        # Degenerate zero-width links must not read past the final byte.
        x, _, _, stream, _ = next(worlds(self.x))
        stream[:, 1] = x[2]
        for fused in (False, True):
            b = compile_table(stream, fused=fused, quantized=True)
            self.assertEqual(b[2], 0)
            self.assertTrue(exact(self.lookup(b, x[0], np.zeros(32)), x[2]))

    def test_live_interface(self):
        with self.assertRaises(AttributeError):
            getattr(c.CDLL(str(self.build/'reader.so')), 'inspect_chain')
        code = subprocess.check_output(['objdump', '-d', '-C', '--disassemble=chain',
                                        str(self.build/'reader.so')], text=True)
        calls = [s for s in code.splitlines() if 'call' in s and 'read_once(' in s]
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0].split('<')[-1], calls[1].split('<')[-1])


if __name__ == '__main__':
    unittest.main()
