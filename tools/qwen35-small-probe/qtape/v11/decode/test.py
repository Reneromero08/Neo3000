"""Check all signed limbs, return and RN-even rounding without a model."""
import random
import struct
import subprocess
import sys


def binary32(n, k=-266):
    """Encode n*2**k without a floating-point intermediate."""
    if not n:
        return 0
    sign, a = (n < 0) << 31, abs(n)
    exponent = max(-126, a.bit_length()-1+k)
    shift = exponent-23-k
    if shift > 0:
        q, r = divmod(a, 1 << shift)
        q += (2*r > 1 << shift or (2*r == 1 << shift and q & 1))
    else:
        q = a << -shift
    if exponent > 127:
        return sign | 0x7f800000
    return sign | ((exponent+126)*0x800000 + q)


def integer(x):
    e = (x >> 7) & 255
    if e == 255:
        raise ValueError("nonfinite")
    return ((x & 127) + (128 if e else 0)) * (-1 if x >> 15 else 1) << max(e-1, 0)


def tests(exe):
    rng = random.Random(311)
    cases = [(0,0,0), (1,-149,1), (1,-150,0), (3,-150,2),
             (2**24-1,-150,0x800000), (2**24+1,-24,0x3f800000),
             (2**24+3,-24,0x3f800002), (2**25-1,-24,0x40000000),
             (2**24-1,104,0x7f7fffff), (2**25-1,103,0x7f800000)]
    src, expected = bytearray(), bytearray()
    for n, k, want in cases:
        assert binary32(n, k) == want
    numbers = [n << (k+266) for n,k,_ in cases]
    numbers += [rng.getrandbits(i) for i in range(1, 540)]
    for n in numbers:
        for x in (n, -n):
            src += b"r" + x.to_bytes(72,"little",signed=True)
            expected += struct.pack("<I",binary32(x))
    for i in range(100):
        def values():
            if i < 4:
                return [[0,1,0x7f7f,0xff7f][i]]*1024
            return [rng.randrange(0x7f80) | (rng.getrandbits(1)<<15) for _ in range(1024)]
        x, y = values(), values()
        if i == 3:
            x = [0x7f7f]*1024
        total = sum(integer(a)*integer(b) for a,b in zip(x,y,strict=True))
        for initial in (bytes(4096), b"\xff"*4096, rng.randbytes(4096)):
            src += b"x" + struct.pack("<2048H", *x, *y) + initial
            expected += total.to_bytes(72,"little",signed=True) + struct.pack("<I", binary32(total))
    result = subprocess.run([exe], input=src, capture_output=True, check=True)
    if result.stdout != expected:
        raise ValueError("incorrect dyadic arithmetic")
    print(len(numbers)*2, "rounding cases and 300 dot/undo vectors passed")


if __name__ == "__main__":
    tests(sys.argv[1])
