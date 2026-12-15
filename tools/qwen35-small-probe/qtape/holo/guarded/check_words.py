"""CPU-only differential checks on public operands. No guest or weights."""
import ctypes
import hashlib
import os
from pathlib import Path
import subprocess
import numpy as np


def fp(x):
    return np.float32(float.fromhex(x))


def activation(a):
    x = -a
    z = x*fp("0x1.715476p0")+fp("0x1.8p23")
    n = z-fp("0x1.8p23")
    b = (x-n*fp("0x1.62e4p-1"))-n*fp("0x1.7f7d1cp-20")
    k = np.exp2(n.astype(np.float64)).astype(np.float32)
    u = b*b
    p = fp("0x1.0e402p-7")*b+fp("0x1.573e2ep-5")
    q = fp("0x1.555e66p-3")*b+fp("0x1.fffdb6p-2")
    j = (p*u+q)*u+fp("0x1.ffffecp-1")*b
    return a/(np.float32(1)+(j*k+k))


def main():
    tmp = Path(os.environ["TMPDIR"]).resolve(strict=True)
    fs = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "-T", tmp], text=True).strip()
    if tmp.name != "payload" or "Scratch" not in tmp.parts or fs in {"tmpfs", "ramfs", ""}:
        raise ValueError("managed disk scratch required")
    name = tmp/("arithmetic-"+os.urandom(6).hex()+".so")
    code = r"""
#include "word.h"
int batch(unsigned n,uint32_t *a,uint32_t *b,uint32_t *out) {
    numeric_error=0;
    for(unsigned i=0;i<n;i++){
        out[4*i]=plus32(a[i],b[i]);
        out[4*i+1]=times32(a[i],b[i]);
        out[4*i+2]=quotient32(a[i],b[i]);
        out[4*i+3]=silu32(a[i]); if(numeric_error)return i+1;
    }
    return numeric_error;
}
int dots(unsigned n,uint16_t *a,uint16_t *b,uint32_t *out) {
    numeric_error=0;
    for(unsigned i=0;i<n;i++)out[i]=project32(a+i*1024,b+i*1024);
    return numeric_error;
}
"""
    subprocess.run(["gcc", "-I", Path(__file__).resolve().parent, "-Wall", "-Wextra", "-Werror",
                    "-O2", "-shared", "-fPIC", "-x", "c", "-", "-o", name], input=code.encode(), check=True)
    lib = ctypes.CDLL(str(name))
    rng = np.random.default_rng(20261215)
    def run(fn, a, b, out):
        fn.argtypes = (ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
        return fn(len(a), a.ctypes.data, b.ctypes.data, out.ctypes.data)
    a, b = [np.ldexp(rng.uniform(-1, 1, 80000), rng.integers(-36, 7, 80000)).astype("<f4")
            for _ in range(2)]
    a[8:12008] = np.ldexp(rng.uniform(-1,1,12000),rng.integers(-149,-40,12000))
    b[8:12008] = rng.uniform(0.125,2,12000)
    a[:8] = [0, -0., 1, -1, 10, -10, 86, -86]
    b[:8] = [1, -1, 2**-24, 1, -10, -10, 2, -2]
    y = np.empty((len(a), 4), "<f4")
    if row := run(lib.batch, a, b, y):
        raise ArithmeticError((row,a[row-1],b[row-1],y[row-1]))
    ref = np.column_stack((a+b, a*b, a/b, activation(a)))
    np.testing.assert_array_equal(y.view("<u4"), ref.view("<u4"))
    a[0] = np.inf
    if not run(lib.batch, a, b, y):
        raise ArithmeticError("infinity")
    a, b = [np.ldexp(rng.normal(size=(512, 1024)), rng.integers(-16, 1, (512, 1024)))
            .astype("<f4").view("<u4") for _ in range(2)]
    a, b = [(v >> 16).astype("<u2") for v in (a, b)]
    # Cover the complete negative exponent tail, including binary32
    # products below the minimum normal. Keep chronological accumulation.
    b[2:402] = rng.integers(0, 127*128, b[2:402].shape, dtype=np.uint16)
    b[402:480] = rng.integers(0, 6*128, b[402:480].shape, dtype=np.uint16)
    a[0] = 0
    a[1, 1::2] = a[1, ::2] ^ 0x8000
    b[1, 1::2] = b[1, ::2]
    def expand(v):
        return (v.astype("<u4") << 16).view("<f4").astype(np.float32)
    ref = np.cumsum(expand(a)*expand(b), axis=1, dtype=np.float64)[:,-1].astype("<f4")
    y = np.empty(len(a), "<f4")
    if run(lib.dots, a, b, y):
        raise ArithmeticError("in-range projection rejected")
    np.testing.assert_array_equal(y.view("<u4"), ref.view("<u4"))
    print("320000 arithmetic results and 512 dots matched", hashlib.sha256(y.tobytes()).hexdigest())


if __name__ == "__main__":
    main()
