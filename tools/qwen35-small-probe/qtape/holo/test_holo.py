import io
import unittest
import numpy as np
import holo as h


def round_trip(raw):
    dst = io.BytesIO()
    key = h.digest(raw).hex()
    h.encode(io.BytesIO(raw), dst, len(raw), key)
    return dst.getvalue(), key


class Archive(unittest.TestCase):
    def test_inverses(self):
        a = np.arange(65536, dtype="<u2").tobytes()
        for k in range(3):
            self.assertEqual(h.transform(h.transform(a, k), k, True), a)
        self.assertEqual(h.transform(b"\x00\x80\x01\x01", 2), b"\x01\x02\x00\x02")

    def test_bounds(self):
        for n in (1, h.BLOCK-1, h.BLOCK, h.BLOCK+1, 2*h.BLOCK+3):
            raw = np.random.default_rng(n).bytes(n)
            wire, key = round_trip(raw)
            r = h.Reader(io.BytesIO(wire), key)
            for i in (0, n-1, n, max(0, n//2-4)):
                length = min(n-i, 37)
                self.assertEqual(r.read_at(i, length), raw[i:i+length])
            for x, y in ((-1, 1), (0, -1), (n, 1), (0, h.BLOCK+1)):
                self.assertRaises(ValueError, r.read_at, x, y)

    def test_integrity(self):
        data, key = round_trip(b"X"*h.BLOCK + b"Y"*h.BLOCK)
        for idx in (0, 8, 12, 16, 24, 56, 60, 61, -5):
            flip = bytearray(data)
            flip[idx] ^= 128
            self.assertRaises(ValueError, h.Reader, io.BytesIO(flip), key)
        for bad in (b"", data[:-1], data+b"!", data[:63]):
            self.assertRaises(ValueError, h.Reader, io.BytesIO(bad), key)
        other, _ = round_trip(b"Y"*h.BLOCK + b"X"*h.BLOCK)
        # A valid but reordered set of blocks, each with its own correct digest.
        self.assertRaises(ValueError, h.Reader, io.BytesIO(data[:56]+other[56:]), key)
        f = io.BytesIO(data)
        r = h.Reader(f, key)
        f.seek(-1, 2)
        f.write(bytes([data[-1] ^ 1]))
        self.assertRaises(ValueError, r.read_at, h.BLOCK-2, 4)
        self.assertRaises(ValueError, h.decode, h.compress(b"A") * 2, 1, 0)
        self.assertRaises(ValueError, h.decode, h.compress(bytes(h.BLOCK+1)), h.BLOCK, 0)
        self.assertRaises(ValueError, round_trip, b"")


if __name__ == "__main__":
    unittest.main()
