#!/usr/bin/env python3
"""Build the Qwen-operations x V16 catalytic-compute inventory batch (text-only)."""
import json, os, pathlib, sys
NEO = pathlib.Path(os.environ.get("NEO_ROOT") or pathlib.Path(__file__).resolve().parents[4])
LAB = pathlib.Path(os.environ.get("AGS_LAB_ROOT") or NEO.parent / "agent-governance-system/THOUGHT/LAB")
V16 = LAB / "CAT_CAS/active/birth_of_a_compass/neon_compass_aids/knowability_bridge/v16"
L = NEO/"tools/qwen35-small-probe/qtape/holo/loop"
def rd(p, a=None, b=None):
    t = pathlib.Path(p).read_text(errors="replace").splitlines(); return "\n".join(t[(a or 1)-1:b])
def blk(n, t): return f"\n===== {n} =====\n{t}\n"
RULES = ("TEXT-ONLY DESIGN WORK. Do not claim execution. Forbidden for you and any helper: VM startup, GUI, host input, USB, "
 "libvirt, destructive operations, worktrees, clones, checkout copies, RAM-backed scratch, model launches, commits.")
GOAL = ("NEO3000 must become a neural inference engine NATIVE to a catalytic computing architecture: Qwen's operations "
 "themselves executed as catalytic transformations on occupied (borrowed, unknown-content) memory, preserving native "
 "numerical precision (BF16 weights, FP32 activations, bit-exact vs llama.cpp is the current standard) and restoring every "
 "borrowed word, with no full clean backup. Qwen3.5-0.8B: 24 blocks (18 gated-DeltaNet recurrent incl. causal conv + SiLU + "
 "gated delta rule, 6 full-attention with RoPE, GQA 8q/2kv heads of 256), RMSNorm, SwiGLU MLP, residual adds. The V16 guest "
 "already runs both passes bit-exact using integer emulation of FP ops (code below). The V16 catalytic frontier has a "
 "reversible kernel over Z/2^32 (x += k*y, y += k*x, det-1 matrices; computes M(M^-1 d + v) = d + Mv on occupied cells and "
 "uncomputes to d) and in-place measured updates (TRANSFER). " + RULES)
common_v16 = blk("v16/REVERSIBLE.md", rd(V16/"REVERSIBLE.md")) + blk("v16/TRANSFER.md (head)", rd(V16/"TRANSFER.md", 1, 40))
jobs = [
 {"id": "linear_ops",
  "assignment": ("For the LINEAR parts of Qwen (QKV/O/gate/up/down projections, residual adds, delta-rule state update "
   "S <- S + beta*(v - S k) k^T as far as it is linear, RoPE rotations, GQA): give an exact catalytic construction on "
   "occupied tape using the V16 Z/2^32 reversible kernel or Buhrman-Cleve register programs. Central difficulty: native FP32/"
   "BF16 arithmetic is not a ring and rounds. Analyze options precisely: (a) exact integer ring arithmetic on the raw "
   "products with a deferred, separately specified rounding step; (b) Bennett compute-copy-uncompute with garbage on dirty "
   "tape; (c) catalytic accumulation of exact FP partial sums as wide integers (Kulisch-style exact accumulator) then one "
   "rounding at the end, which may even reproduce llama.cpp bit-exactly if its summation order is matched. For each: clean "
   "bytes, tape bytes, extra operations vs direct, and whether bit-exact parity with the current native reference is "
   "achievable. Name which existing V16 primitive applies directly."),
  "context": common_v16 + blk("loop/model.h (guest recurrent block)", rd(L/"model.h"))},
 {"id": "nonlinear_ops",
  "assignment": ("For the NONLINEAR/rounding parts (FP rounding itself, SiLU, sigmoid gates, softmax/exp, RMSNorm rsqrt, "
   "L2-normalization in DeltaNet, causal conv activation): determine which can be done catalytically and how. Consider "
   "reversible lookup via register programs over finite fields (Cook-Mertz polynomial interpolation over GF(2^k) or Z/p for "
   "16-bit inputs: degree, number of tape reads, clean registers), Bennett uncomputation, and 'compute f into a fresh dirty "
   "register as tau + f(x), use it, then uncompute' transparency. For BF16-input functions (2^16 possible inputs), a full "
   "table is 128 KiB: could the table itself live in occupied memory catalytically? State per-op: catalytic now with V16 "
   "primitives / needs new math / provably needs clean space (give the argument). Keep bit-exactness as the requirement."),
  "context": common_v16 + blk("loop/attention.h", rd(L/"attention.h")) + blk("loop/model.h", rd(L/"model.h"))},
 {"id": "accounting",
  "assignment": ("Define the ACCOUNTING that decides whether catalytic Qwen compute is an advantage, so we do not fool "
   "ourselves. Per forward pass: clean bytes (registers, saved pairs, tables, rollback images), occupied bytes borrowed, "
   "total operations, recomputations, restoration cost, and the strongest conventional comparator (same arithmetic in clean "
   "memory, tiled, with the same precision). Note the known theory: catalytic computation trades clean space for operations "
   "under a clean-space cap; explain under what cap a catalytic Qwen forward is strictly more capable than any conventional "
   "program (e.g., model state larger than the clean budget). Propose the first measurable milestone: one Qwen operation "
   "(likely a projection) executed catalytically on V16 bit-exact with no backing copy, with kill controls (drop inverse -> "
   "restoration fails; corrupt tape -> refusal) and the byte/operation table. Also give the milestone ladder to a full "
   "catalytic block and then the latent-reasoning loop."),
  "context": common_v16 + blk("lab/FULL_QWEN.md storage table", rd(NEO/"lab/FULL_QWEN.md", 115, 135))},
]
payload = {"goal": "Map Qwen operations onto catalytic compute primitives (text-only). Concrete, citable, falsifiable.",
           "context": GOAL, "jobs": jobs}
pathlib.Path(sys.argv[1]).write_text(json.dumps(payload)); print({j["id"]: len(j["context"]) for j in jobs})
