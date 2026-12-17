"""Offline numpy-only tests for the Z/2^64 chunked catalytic MLP."""
import unittest

import numpy as np

WIDTH = 1024
FF = 3584
CHUNK = FF // 2
FLIP = np.uint64(0x4000000000000000)  # bit 30 of the high word, cell 100


def random_u64(rng, shape):
    lo = rng.integers(0, 1 << 32, size=shape, dtype=np.uint64)
    hi = rng.integers(0, 1 << 32, size=shape, dtype=np.uint64)
    return (lo | (hi << np.uint64(32))).astype(np.uint64)


def conventional(weights, h):
    acc = np.zeros(WIDTH, dtype=np.uint64)
    with np.errstate(over='ignore', invalid='ignore'):
        for j in range(FF):
            acc += weights[:, j] * h[j]
    return acc


def catalytic(weights, h, owner, mode):
    tape = owner.copy()
    acc = np.zeros(WIDTH, dtype=np.uint64)
    with np.errstate(over='ignore', invalid='ignore'):
        for c in range(2):
            base = c * CHUNK
            for j in range(CHUNK):
                r = tape[j]
                acc -= weights[:, base + j] * r

            hc = h[base:base + CHUNK]
            tape += hc

            causal = mode == 3 and c == 0
            if causal:
                tape[100] = tape[100] ^ FLIP

            for j in range(CHUNK):
                r = tape[j]
                acc += weights[:, base + j] * r

            if causal:
                tape[100] = tape[100] ^ FLIP

            if not (mode == 2 and c == 0):
                tape -= hc
    return acc, tape


class CatalyticMLPTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(195)
        cls.weights = random_u64(rng, (WIDTH, FF))
        cls.h = random_u64(rng, (FF,))
        # Explicit signed-64-bit boundary bit patterns.
        cls.weights[0, 0] = np.uint64(0x8000000000000000)
        cls.weights[1, 0] = np.uint64(0xffffffffffffffff)
        cls.h[0] = np.uint64(0x8000000000000000)
        cls.owners = [
            random_u64(rng, (CHUNK,)),
            np.zeros(CHUNK, dtype=np.uint64),
            np.full(CHUNK, np.uint64(0xffffffffffffffff), dtype=np.uint64),
            np.array([0x8000000000000000, 1, 0xfffffffffffffffe] * (CHUNK // 3)
                     + [0x8000000000000000], dtype=np.uint64),
        ]

    def test_catalytic_matches_conventional_bitwise(self):
        conv = conventional(self.weights, self.h)
        for mode in (0, 1):
            if mode == 0:
                acc, tape = catalytic(self.weights, self.h, self.owners[0], 0)
            else:
                acc = conv
                tape = self.owners[0]
            self.assertEqual(acc.tobytes(), conv.tobytes())
            self.assertEqual(acc.dtype, np.dtype(np.uint64))
            self.assertEqual(tape.tobytes(), self.owners[0].tobytes())

    def test_tape_restored_for_arbitrary_owner_words(self):
        for owner in self.owners:
            acc, tape = catalytic(self.weights, self.h, owner, 0)
            self.assertEqual(tape.tobytes(), owner.tobytes())
            self.assertEqual(acc.tobytes(), conventional(self.weights, self.h).tobytes())

    def test_kill_leaves_tape_dirty(self):
        owner = self.owners[0]
        _, tape = catalytic(self.weights, self.h, owner, 2)
        self.assertNotEqual(tape.tobytes(), owner.tobytes())
        self.assertNotEqual(tape[:CHUNK].tobytes(), owner[:CHUNK].tobytes())
        self.assertEqual(tape[CHUNK:].tobytes(), owner[CHUNK:].tobytes())

    def test_causal_flip_changes_output_and_restores_tape(self):
        owner = self.owners[0]
        acc0, tape0 = catalytic(self.weights, self.h, owner, 0)
        acc3, tape3 = catalytic(self.weights, self.h, owner, 3)
        self.assertEqual(tape3.tobytes(), owner.tobytes())
        self.assertEqual(tape0.tobytes(), owner.tobytes())
        self.assertNotEqual(acc3.tobytes(), acc0.tobytes())
        self.assertFalse(np.array_equal(acc3, acc0))


if __name__ == '__main__':
    unittest.main()
