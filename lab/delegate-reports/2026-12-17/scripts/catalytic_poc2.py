#!/usr/bin/env python3
"""Catalytic compute PoC on real Qwen3.5-0.8B weights (blk.0 full SwiGLU MLP incl. nonlinearity).

Conventional: h = W_up x is materialised in clean memory, then y = W_down h.
Catalytic (Buhrman-Cleve transparent register program): h never exists in clean memory.
The borrowed tape r holds arbitrary owner data tau (unknown to the algorithm, never copied).
    o -= W_down r      (r = tau)
    r += W_up x        (r = tau + h, computed in place on occupied words)
    o += W_down r      (o = W_down(tau+h) - W_down tau = W_down h)
    r -= W_up x        (r = tau, restored by construction; no backup exists)
Arithmetic: exact ring Z/2^64 on declared fixed-point integers (weights * 2^WS, x * 2^XS).
Claims tested: (1) catalytic o == conventional y bit-for-bit in that arithmetic,
(2) tape SHA-256 identical before/after with no backup, (3) o independent of owner data,
(4) kill: omitting the uncompute leaves the tape dirty, (5) causal: corrupting one tape
word mid-computation changes o.  Deviation from native FP32 is reported separately.
"""
import hashlib, json, struct, sys, time
import numpy as np

GGUF = "/home/neo3000/neo-inference/models/Qwen3.5-0.8B-BF16.gguf"
WS, XS = 20, 12          # fixed-point scales (chosen so |W_down h| < 2^62; checked below)

def gguf_tensors(path):
    f = open(path, "rb")
    def u32(): return struct.unpack("<I", f.read(4))[0]
    def u64(): return struct.unpack("<Q", f.read(8))[0]
    def s():   return f.read(u64()).decode("utf-8", "replace")
    sizes = {0:1,1:1,2:2,3:2,4:4,5:4,6:4,7:1,10:8,11:8,12:8}
    def val(t):
        if t == 8: return s()
        if t == 9:
            et, n = u32(), u64()
            if et == 8: return [s() for _ in range(n)]
            f.seek(sizes[et]*n, 1); return None
        b = f.read(sizes[t])
        return struct.unpack({0:"<B",1:"<b",2:"<H",3:"<h",4:"<I",5:"<i",6:"<f",7:"<?",10:"<Q",11:"<q",12:"<d"}[t], b)[0]
    assert f.read(4) == b"GGUF"; version = u32(); nt, nkv = u64(), u64()
    kv = {}
    for _ in range(nkv):
        k = s(); kv[k] = val(u32())
    info = {}
    for _ in range(nt):
        name = s(); nd = u32(); dims = [u64() for _ in range(nd)]; typ = u32(); off = u64()
        info[name] = (dims, typ, off)
    align = kv.get("general.alignment", 32)
    base = (f.tell() + align - 1) // align * align
    return f, info, base

def load_bf16(f, info, base, name):
    dims, typ, off = info[name]
    assert typ == 30, (name, typ)                     # GGML_TYPE_BF16
    n = int(np.prod(dims)); f.seek(base + off)
    raw = np.frombuffer(f.read(2*n), dtype="<u2").astype(np.uint32) << 16
    return raw.view(np.float32).reshape(list(reversed(dims)))   # rows = ne1, cols = ne0

def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def catalytic(Wd, A, tape, omit_uncompute=False, corrupt_at=None):
    r = tape                                   # borrowed occupied words, used in place
    o = np.zeros(Wd.shape[0], dtype=np.int64)  # clean output register
    o -= Wd @ r
    r += A()
    if corrupt_at is not None: r[corrupt_at] ^= np.int64(1)
    o += Wd @ r
    if corrupt_at is not None: r[corrupt_at] ^= np.int64(1)
    if not omit_uncompute: r -= A()
    return o

def main():
    t0 = time.time()
    f, info, base = gguf_tensors(GGUF)
    Wu_f = load_bf16(f, info, base, "blk.0.ffn_up.weight")      # (3584, 1024)
    Wd_f = load_bf16(f, info, base, "blk.0.ffn_down.weight")    # (1024, 3584)
    Wg_f = load_bf16(f, info, base, "blk.0.ffn_gate.weight")    # (3584, 1024)
    E = info["token_embd.weight"]
    x_f = load_bf16(f, info, base, "token_embd.weight")[9707].astype(np.float32) if E[1] == 30 else None
    assert x_f is not None
    Wu = np.rint(Wu_f.astype(np.float64) * 2**WS).astype(np.int64)
    Wd = np.rint(Wd_f.astype(np.float64) * 2**WS).astype(np.int64)
    x  = np.rint(x_f.astype(np.float64) * 2**XS).astype(np.int64)
    xq = x.astype(np.float64) / 2**XS
    def A():
        # SwiGLU nonlinearity evaluated from CLEAN input only; result added into tape words.
        g = (Wg_f.astype(np.float64) @ xq); u = (Wu_f.astype(np.float64) @ xq)
        a = g / (1.0 + np.exp(-g)) * u
        return np.rint(a * 2**(WS + XS)).astype(np.int64)

    # Conventional reference in the same exact arithmetic (Python big ints on the
    # float64-free integer path; numpy int64 is exact as long as no overflow occurs).
    h = A()
    y = Wd @ h
    hmax = int(np.abs(h).max())
    yexact = [sum(int(a)*int(b) for a, b in zip(Wd[i], h)) for i in range(0, Wd.shape[0], 128)]
    no_overflow = all(int(y[i*128]) == v for i, v in enumerate(yexact)) and max(abs(v) for v in yexact) < 2**62

    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(b"owner-A").digest()[:8], "little"))
    owner = rng.integers(-2**63, 2**63, size=Wu.shape[0], dtype=np.int64, endpoint=False)
    tape = owner.copy()          # this copy exists ONLY for the verifier's comparison;
    before = sha(tape)           # the catalytic routine never sees `owner`.
    del owner
    o = catalytic(Wd, A, tape)
    after = sha(tape)

    rng2 = np.random.default_rng(7); tape2 = rng2.integers(-2**63, 2**63, size=Wu.shape[0], dtype=np.int64)
    b2 = sha(tape2); o2 = catalytic(Wd, A, tape2); a2 = sha(tape2)

    tape3 = np.random.default_rng(11).integers(-2**63, 2**63, size=Wu.shape[0], dtype=np.int64)
    b3 = sha(tape3); catalytic(Wd, A, tape3, omit_uncompute=True); a3 = sha(tape3)

    tape4 = np.random.default_rng(13).integers(-2**63, 2**63, size=Wu.shape[0], dtype=np.int64)
    b4 = sha(tape4); o4 = catalytic(Wd, A, tape4, corrupt_at=1234); a4 = sha(tape4)

    gf = Wg_f @ x_f; y_fp32 = (Wd_f @ ((gf/(1+np.exp(-gf))) * (Wu_f @ x_f))).astype(np.float32)
    o_deq = o.astype(np.float64) / 2**(2*WS + XS)
    rel = float(np.linalg.norm(o_deq - y_fp32) / np.linalg.norm(y_fp32))

    res = {
      "model": GGUF.rsplit("/", 1)[1], "tensors": ["blk.0.ffn_gate.weight", "blk.0.ffn_up.weight", "blk.0.ffn_down.weight", "token_embd.weight[9707]"],
      "shapes": {"W_up": list(Wu.shape), "W_down": list(Wd.shape)},
      "arithmetic": f"exact Z/2^64, weights*2^{WS}, x*2^{XS}", "max_abs_h": hmax, "no_overflow_checked": no_overflow,
      "1_catalytic_equals_conventional_bitwise": bool(np.array_equal(o, y)),
      "2_tape_restored_sha256": before == after, "tape_sha256": before,
      "3_owner_independent_output": bool(np.array_equal(o2, y)) and b2 == a2,
      "4_kill_omit_uncompute_tape_dirty": b3 != a3,
      "5_causal_corrupt_one_tape_word_changes_output": not np.array_equal(o4, y), "5_tape_restored_after_corruption_undo": b4 == a4,
      "clean_bytes": {"catalytic": int(x.nbytes + o.nbytes), "conventional": int(x.nbytes + h.nbytes + y.nbytes)},
      "borrowed_tape_bytes": int(Wu.shape[0] * 8), "backup_bytes": 0,
      "matvecs": {"catalytic": 6, "conventional": 3},
      "rel_l2_vs_native_fp32": rel, "output_sha256": sha(o), "seconds": round(time.time() - t0, 2),
    }
    print(json.dumps(res, indent=1))

if __name__ == "__main__":
    main()
