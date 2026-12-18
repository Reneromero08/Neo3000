# catalytic-operations / accounting

worker_ref `7932b17193b29aa1b1a3` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `eb543bd73af490b38b3638afa7d2d8db4478504b765abfa8264235de2bea5ef7` · input_sha256 `4d9ad3c63b2f39ee32c7fe99aad9ca7c02e431a29a354ce139cd998b981a7dda`

---

**Design only; no execution is claimed.** Source citations are to the supplied excerpts.

## 1. Observations from the supplied evidence

- V16’s kernel borrows **two 32-bit words (8 B)** at a time, saves those two words in **8 B** of clean memory for subtraction/checking, and applies det-1 shear matrices over Z/2^32. The saved pair is used both to recover `Mv` and to verify restoration (`v16/REVERSIBLE.md`, “What the kernel does”).
- The million-transition run visits up to **4,000 distinct words** but has only two borrowed words active at once. The full tape is **16,384 B**. Compiled maps use **256 B**, the SHA-256 state **104 B**, the callback result **48 B**, and registers, locals, stack frames, compiler spills and compressor scratch are additional (`v16/REVERSIBLE.md`, “Wire and space”).
- The shadow-control counterexample rejects checking the difference between forward and restored values instead of comparing against an independent saved original: with route state 11,389 and tape seed 17, word 3,450 changes by one and back while the trace and final tape appear to match (`v16/REVERSIBLE.md`, “Why keep the two original words”).
- TRANSFER keeps a **16,384-byte rollback image** in the 32-bit compiler preflight. The separate moment codec reduces backup to **96 B**, but only for a bounded, weaker recovery guarantee and with larger stage frames (`v16/TRANSFER.md`, “What changed”, “Separate bounded rollback prototype”).
- In `lab/FULL_QWEN.md` (“Working storage”), the loan is **14,336 B** and the clean owner copy is also **14,336 B**. The table also lists ordinary guest RAM for the remaining recurrent tiles, parked tiles, convolution histories and first-position values; those listed rows sum to **20,217,856 B** and exclude weights, temporaries, input pad, kernel, VM and native verifier. The document explicitly says this does not establish catalytic space complexity or a cost advantage.

**Inference:** the documented V16 primitive gives a correct transient two-word scratch mechanism, not yet a net clean-space saving. Every actively borrowed byte has a matching clean saved byte in that mechanism. FULL_QWEN is even more explicit: the clean owner copy equals the loan.

## 2. Accounting that must be reported per forward pass

The unit is one specified Qwen evaluation from its defined input to its next-token output, with exact BF16 weights, FP32 activations/accumulation, and the **same FP32 reduction order, rounding and tie-breaking as the llama.cpp oracle**. Re-associating a dot product is not bit-exact even with the same precision.

### Clean side

`C_clean,peak` is the maximum simultaneous live clean bytes, not the sum of allocations. Report components separately and their union:

| Component | What counts |
|---|---|
| Registers and spills | Architectural registers plus every stack/compiler spill live during the pass. |
| Stack and locals | All frames, including callback and verification frames. |
| Saved pairs/masks/keys | Clean bytes used to extract or decode values stored in occupied words. |
| Rollback images/checkpoints | Clean bytes reserved or written for recovery. |
| Route/matrix tables | Compiled shear maps, route state, address tables, iteration constants. |
| Resident model/state | Weights, recurrent tiles, KV/first-position data, convolution histories and activations that live in clean memory. |
| Output/input buffers | Output vector, stream buffers and any clean input staging. |

Also report `C_fixed` separately: VM/guest BSS, reserved stack, diagnostic tape, router snapshots, firmware and runtime. Then report `C_total = union(C_clean, C_fixed)`. Listing only the algorithmic bytes while ignoring the V16 guest’s fixed storage would make the cap claim misleading.

### Occupied side

Report three numbers, not one:

- `B_capacity`: the loan region made available, e.g. 16,384 B for the full tape.
- `B_peak`: maximum occupied bytes simultaneously holding information used by the algorithm.
- `B_distinct`: distinct occupied bytes touched over the pass.

For V16, `B_peak = 8 B`, `B_distinct` can be up to 16,000 B (4,000 words), and `B_capacity = 16,384 B`. Those are different claims.

Define:

- `K_decode`: clean bytes needed to extract or interpret values stored in occupied memory.
- `K_rollback`: clean bytes needed to restore occupied memory after a fault.
- `K = union(K_decode, K_rollback)`; report the two roles separately if they differ.
- Net displacement: `G = B_peak - |K|` (signed).

If `G <= 0`, there is no net clean-space gain regardless of how impressive the tape traffic is. For V16’s active pair, `B_peak = 8 B` and `K = 8 B`, so `G = 0`.

### Operations and recomputation

Define the counting unit explicitly—for example, executed 32-bit elementary guest operations—and also report algebraic counts.

| Quantity | Definition |
|---|---|
| `N_arith` | Exact integer-emulation operations for the canonical Qwen arithmetic: products, additions, normalization, exponentials, RoPE multiplies, etc. Count in the required reduction order. |
| `N_arith,min` | Minimum arithmetic operations any exact implementation must perform; the same arithmetic is required of the comparator. |
| `N_cat` | Catalytic overhead: routes, address selection, shear applications, matrix composition, encode/decode, saved-pair compare. |
| `N_rest` | Uncompute/inverse operations, restoration writes, and independent restoration checks. Include it in production cost; do not hide it. |
| `N_audit` | Optional full-tape SHA, trace hashing or external replay. Report separately from production cost, but do not present a design as verified if these are absent without another proof. |
| `N_total` | `N_arith + N_cat + N_rest` for production; add `N_audit` in the verified column. |
| `R` | Recomputation ratio: `N_arith_actual / N_arith,min`. Target `R = 1`. Restoration is not re-counted as Qwen recomputation; report it separately. |

Also report clean bytes read/written, occupied bytes read/written, and the number of restoration checks on success and on injected-fault paths. A time measurement alone cannot substitute for these counts.

### Strongest conventional comparator

At a specified clean cap `C`, the comparator is the best known conventional program that:

- uses the **same arithmetic, precision, rounding and reduction order**;
- writes no occupied memory and has no clean backup of a loan;
- may use all `C` clean bytes, arbitrary tiling, fusion, streaming and recomputation;
- counts weights/input streams under the same resource-boundary rules as the catalytic program.

Report an unconstrained conventional implementation too, but the fairness comparison is at the same `C`. For falsifiability, pair the comparator with the arithmetic lower bound `N_arith,min`: if a conventional program already reaches that bound at `C`, catalytic overhead cannot be justified there.

## 3. The cap rule: capability versus cost advantage

Let:

- `C_cat* = inf{C: a correct bit-exact catalytic Qwen forward exists within C and restores the loan}`;
- `C_conv* = inf{C: a correct bit-exact conventional Qwen forward exists within C without touching the loan}`.

Then:

1. **Strict capability advantage:** there exists a cap `C` with  
   `C_cat* <= C < C_conv*`.  
   Catalytic Qwen can complete where no conventional program can. This is a feasibility claim, not a speed claim; the catalytic run may be arbitrarily slower.
2. **Cost advantage:** both are feasible at the same `C`, and the catalytic program has lower total operations/time/energy **including restoration**, not merely fewer clean bytes.
3. **No advantage:** `C_cat* >= C_conv*` and catalytic cost is not lower at any feasible shared cap.

The cap is only meaningful if its resource boundary is explicit.

- **Resident-model boundary:** weights, recurrent/KV state and working buffers must all be in counted clean storage. If `C` is below that total, conventional cannot run. But catalytic also cannot run unless it stores information-bearing model state in occupied memory and decodes it with `K < C`. V16’s saved-pair mechanism and FULL_QWEN’s owner copy do not currently provide that.
- **Streaming boundary:** if weights can arrive from an uncounted external stream, the conventional comparator gets the same stream. Then “model size > C” proves nothing; `C_conv*` is determined by the irreducible tile, recurrent state and stream buffers. The catalytic design must beat that smaller cap.
- Read-only weights, disk, network, host feed and ROM must be either counted on both sides or declared free on both sides. Free conventional storage and paid catalytic storage invalidates the comparison.

**Counterexample to watch:** if the catalytic program keeps all weights in ordinary guest RAM and borrows only activations while keeping a clean key of equal size, then `C_cat*` is at least the conventional working set plus overhead. It cannot establish strict capability separation. That is the situation the FULL_QWEN table currently describes.

## 4. First measurable milestone: one projection row

### Target

Execute **one complete output row of a Qwen projection**—for definiteness, a `q_proj` output row—with `D` inputs fixed from the model configuration:

`y = FP32_sum_{j=0..D-1}( FP32(W_j) * x_j )`

where `W_j` is BF16 and `x_j` is FP32. `D` and the exact llama.cpp reduction order must be recorded before acceptance; they are not supplied in the excerpt. The row is parameterized by `D`, and the milestone is not complete until `D` is filled in and the output matches the oracle bit-for-bit.

For this first milestone:

- x and W are supplied as counted inputs; they need not be placed on tape. M1 tests the primitive, not a space claim.
- One borrowed pair is used as the encoded accumulator. The documented V16 saved pair, **8 B**, is retained and counted. “No backing copy” means **no clean image of the loan region beyond the active saved pair**; if it is intended to mean no saved pair at all, the documented V16 kernel does not satisfy that requirement and a new readout proof is needed.
- The pair is restored after every row.
- The FP32 arithmetic stays in the existing bit-exact integer emulator. The occupied pair stores encoded intermediate/accumulator words and is updated through the documented reversible primitive; the exact shear sequence and count must come from the trace, not be assumed.

### M1 byte/operation table

| Quantity | M1 entry / formula |
|---|---|
| Occupied capacity | Report tape capacity separately, e.g. 16,384 B. |
| Borrowed peak `B_peak` | 8 B: two 32-bit words. |
| Distinct occupied footprint | 2 words for the fixed-pair variant; report higher counts if route-selected pairs are exercised. |
| Saved/decode `K_decode` | 8 B. |
| Rollback `K_rollback` | 8 B for the active pair; union with decode = 8 B. |
| Net displacement `G` | `8 B - 8 B = 0 B`. M1 is expected to show **no** space gain. |
| Compiled map/route | 16 B for one 2×2 matrix; 256 B if all 16 compiled maps are used; add route state. |
| Output | 4 B clean FP32 bit pattern. |
| Inputs if resident | `2D` B for BF16 weights plus `4D` B for FP32 activations, counted identically for comparator; otherwise count stream buffers. |
| Registers/stack/spills/emulator | Measure the actual maximum live set; do not omit the FP emulator’s working state. |
| Fixed guest/runtime bytes | Report separately, then include in `C_total`. |
| Canonical arithmetic `N_arith` | `D` BF16→FP32 products plus `D-1` FP32 additions, converted to the exact integer-emulator operation count `A(D)`. Same for comparator. |
| Catalytic overhead `N_cat` | Trace count: `D` encoded accumulator updates times the measured shears/routes per update, plus decode and compare. |
| Restoration `N_rest` | Trace count of inverse operations, final independent compare, and restoration writes for both words. |
| Recomputation `R` | Target `1.0`: each Qwen product/add performed once. |
| Restoration check | Both borrowed words compared bit-for-bit against the saved pair before emitting `y`. |

### Kill controls

| Control | Injection/change | Required result |
|---|---|---|
| Drop inverse | Remove final uncompute/restoration for an input with nonzero accumulator change. | Raw restored words differ from the saved pair; the checker **refuses** and emits no `y`. If it passes, the check is not comparing restored state correctly. |
| Corrupt tape | Flip one bit in the active encoded word, or corrupt a selected route/tape word, after saving the pair. Include faults that might cancel in the final value. | Independent check or trace witness detects the fault; program refuses and restores the saved pair exactly. Report rollback cost separately. |
| Shadow-check control | Replace the independent saved-original compare with a forward-versus-restored difference check. Use the documented seed-17 / route-state-11,389 case if reproducing that control. | Must expose the false pass: the tape is dirty by the documented one-word difference even though the trace looks clean. This control is evidence that the independent saved pair is mandatory for this kernel. |
| Aliasing/singular map | Select identical addresses or a non-invertible map. | Refusal before execution; no output, no silent tape corruption. |
| Bit-exact oracle | Compare `y` bit-for-bit with the llama.cpp/integer-emulation reference across ordinary and edge inputs. | Zero mismatches; any mismatch refuses. |
| Backing-copy audit | Record every clean allocation/write during M1. | No clean copy of the loan region; only the counted 8 B saved pair and bounded metadata. |

Passing M1 establishes **reversible encoded accumulation and honest accounting**, not an advantage. The decision gate after M1 is whether a later design can achieve `K_decode < B_peak` with exact readout and restoration. Without that, the only honest conclusion is “bit-exact catalytic operation demonstrated at no net space gain and with added operations.”

## 5. Milestone ladder

| Milestone | Scope | Required evidence / gate |
|---|---|---|
| M0 | Accounting harness and oracle | Instrument one projection row in the exact reference order. Publish `A(D)`, live clean bytes, reduction order, and comparator counts. No catalytic claim. |
| M1 | One projection row as above | Bit-exact output, both borrowed words restored, all kill controls pass, full byte/op table. Expected `G = 0`. |
| M2 | Full projection tile or one query-head slice | Multiple output rows, streaming/tiled weights, occupancy reuse; compare at equal `C`; report whether `G` remains zero. |
| M3 | One full-attention Qwen block in isolation | RMSNorm, Q/K/V/O projections, RoPE, GQA attention and softmax, residual adds; all bit-exact and restored. Use full-attention blocks first because they avoid the recurrent state update initially. |
| M4 | One gated-DeltaNet block in isolation | Causal convolution, SiLU, gated delta rule and recurrence; verify recurrent state handling and TRANSFER-style measured updates; include rollback accounting. |
| M5 | Full 24-block forward for one token, then short prefill | All 18 recurrent and 6 attention blocks, RMSNorm/SwiGLU/residuals; bit-exact vs llama.cpp; complete per-pass accounting and a sweep over clean cap `C`. |
| M6 | Cap-separated full forward | Either demonstrate `C_cat* < C_conv*` under an explicitly defined resident/streaming boundary, or report that no strict capability separation was found. Include independent trace/tape verification and fault rollback. |
| M7 | Latent-reasoning loop | Repeat full forward passes while preserving the latent state. Specify whether restoration occurs after every iteration or only at loop end; count cumulative operations, restorations, state persistence and rollback. Require no drift: every iteration matches the reference and the loan is restored at the declared boundary. |

## 6. Decisions to return to the coordinating agent

1. **Meaning of “no backing copy” for M1:** allow the documented 8 B active saved pair, or require no saved original at all? The latter is not met by the documented V16 kernel and needs a different readout proof.
2. **Cap boundary:** are weights and immutable model storage counted as resident clean memory, or may both sides stream from an uncounted source? This determines whether “model larger than clean cap” is a valid separation argument.
3. **Whether fixed platform overhead counts:** V16 guest BSS, stack, diagnostic tape, router snapshots and runtime must be included in `C_total` for any whole-system capability claim.
4. **Exact projection and reduction order:** supply `D`, the selected projection row, and the llama.cpp accumulation order; otherwise bit-exact acceptance is undefined.
5. **Per-iteration versus end-of-loop restoration:** especially for the latent-reasoning milestone, where the same occupied words cannot simultaneously hold restored unknown content and persistent latent state without an explicit encoding and accounting rule.
