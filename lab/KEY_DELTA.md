# One fewer key projection in two-position MPNet

16 December 2026 · [original plan](../tools/qwen35-small-probe/qtape/holo/key_delta/PLAN.md) · [executable receiver](../tools/qwen35-small-probe/qtape/holo/key_delta/cached.py) · [measurements](neo-mpnet-key-delta-result.json)

**Decision.** Keep the optimization opt-in. It removes real matrix work
after cache hits are exhausted. The primary local archive check failed
on one row. Separate CatCAS results follow below. This is an arithmetic
optimization in a downstream model. It does not improve the [rejected
Cross-167 task](CROSS167.md), eliminate a forward pass or establish a
catalytic advantage. No retraining, tokens, new blind data or deployment.

## What disappeared

The [original receiver](../tools/qwen35-small-probe/qtape/holo/receiver/continuation.py)
lifts a recorded Qwen J32 message and prepares signed probes with MPNet
blocks 0–3. Blocks 4–11 mix exactly two positions. For each of 12 heads,
the first-position weight is the logistic function of

    q · (k0 − k1) / 8 + relative_bias_difference.

The learned key map is shared, so in real arithmetic

    (x0 Wᵀ + b) − (x1 Wᵀ + b) = (x0 − x1) Wᵀ.

[The kernel](../tools/qwen35-small-probe/qtape/holo/key_delta/delta.py)
projects the difference once in each of blocks 5–11. It preserves both
queries where needed, relative biases, values, softmax, residuals, GELU
and the final frozen Dw score. Layer 4 retains separate projections for
independently reusable inputs. Both timed arms omit the terminal unused
slot's query, output and feed-forward work. That deletion earns no credit.
The two-slot identity does not generally extend to arbitrary sequence
lengths, different position maps or attention using rotated keys.

## How much survives caching?

The 1,024 original primary requests contain 1,016 distinct requests and
512 distinct signed-probe pairs. The opt-in batch API groups full requests
and probe prefixes by exact bytes. Both paths incur the same grouping,
prefix and reconstruction. Each retains 6,869,888 B in named arrays
including 6,291,456 B of prefix state. These are batch-local arrays, not
a bound on peak process memory. A new call starts cold.

| MPNet learned projection products, blocks 0–11 | Count |
|---|---:|
| Matched request and prefix cache, standard keys | 242,290,262,016 |
| Dense oracle with free scalar reuse | 237,362,254,848 |
| Matched cache, difference keys | 233,900,605,440 |

Exactly 1,016 × 2 signs × 7 layers = **14,224** fewer 768 × 768
matrix-vector equivalents than the matched implementation. The direct
saving is 8,389,656,576 products (3.46%). It remains **3,461,649,408
products (1.46%)** against the more generous oracle.

The [oracle](../tools/qwen35-small-probe/qtape/holo/key_delta/oracle.py)
intercepts the actual matrix inputs and counts dense projections per
layer. It credits every repeated row even across unrelated queries.
It separately credits repeated scalar products at each input coordinate
with free sign and power-of-two changes, ignores zero inputs and charges
nothing for storage, eviction, indexing or reconstruction. It uses the
original dense stream, dropping unused terminal work. The [prefix
audit](../tools/qwen35-small-probe/qtape/holo/key_delta/audit_cache.py)
adds the four singleton blocks. Candidate counts come from the matrix
operands delivered to multiplication. Reusing entire questions and probe
prefixes reproduced both uncached local score streams byte for byte.

The comparison covers ordinary memoization of these projection functions.
A compact solver can adopt the same algebra. This is no impossibility
result for all caches or optimized algorithms. Counts exclude attention
dot products, additions, nonlinearities, sensor, lift, final score,
bookkeeping, memory traffic, verification and upstream Qwen. No reduction
in active model weights is claimed. The separate uncached tail timing
was 25.58 s sliced versus 25.14 s optimized in one local interleaved run.
Hardware load was uncontrolled. No measured end-to-end speedup claim.

## Precision and causal checks

- Inputs are the original primary packet plus a separate 128-row public
  recombination. Signed camera output stays FP32 as before. Evaluation
  after the sensor stays binary64 against the original FP32 weights.
- On the local primary panel the maximum receiver-coordinate error was
  1.95e-14 and the maximum score change 6.37e-10. Zero score signs or
  FP32-rounded scores changed. **981 of 1,024 binary64 scores changed
  bits.** Dense arithmetic remains necessary for bitwise consumers.
- The recombination used no exact full-row repeats from the primary panel.
  Maximum score change was 6.19e-11. In the first 16 queries of each
  panel, disrupting the key or cutting the message changed all scores
  by more than 1e-8. Reinstating the optimized path reproduced its
  outputs byte for byte. A synthetic large common key bias demonstrates
  why exact arithmetic equivalence cannot certify floating-point parity.
- **Preserved failure.** At zero-based row 323, local dense versus
  archived dense differed by 1.31813e-8, exceeding the fixed 1e-8
  absolute threshold. Local optimized versus archive differed by
  1.33205e-8 there. Switching only the local BLAS selection on that
  batch reduced the dense maximum to 4.90e-9. Neither local library
  reproduced the archived state hashes. This implicates arithmetic
  sensitivity, without isolating all cross-machine differences.

## CatCAS and QEMU frontier

This was a follow-up diagnostic after the local failure. The 16-row
batch containing row 323 ran first. The remaining 63 batches then ran
with five workers, a 3 GiB service cap, 2 GiB memory high, no swap and
no service network. Both took the identical sealed input packet, original
CatCAS libraries, pinned bridge, alignment, checkpoint and score weights.
All **1,024/1,024** original paired state hashes and dense scores matched
the archive exactly. Across all batches, candidate versus dense maximum
absolute errors were 1.805e-14 in receiving coordinates and 6.349e-10 in
scores. Zero sign or binary32 score changes. The largest reported peak
RSS was 511,396 KiB. No guest was launched and no installed image changed.

The AGS V16.0 standard release at 46728c4ff still has SHA-256
`cb3d64488b774ff0472284797b6d71871aae4afd407dcf08aefbe6c4d4ab81ce`.
I ran its offline verifier and rebuilt the standard guest plus NEO
OP164–166 with [assemble.py](../tools/qwen35-small-probe/qtape/holo/certified/assemble.py).
The entire [pin set](../tools/qwen35-small-probe/qtape/holo/certified/pins.json)
matched. The rebuilt OP166 image and the CatCAS file both hash to
`d6a307fc37804c4cc62f1f1f15c9da1a932d8efe576a1124e397f46e6346a8d7`.
The separate host TCG 10.0.13-neo executable has digest
`d3c1a558ad220e77a4412048c8d96b44f8c2b41c7ad2a4ecfe522a4b122fe067`.
This establishes file identity, not a new QEMU run.

In AGS under CAT_CAS/active/c_wall_2_multitape/catalytic_2026, offline
verification passed for geometry_fixed (31 receipts) and geometry_climb
(161). The latter uses 56,064 B read-only data and reported 1.28–1.41×
on its own workloads (KBQA-20261216224628). Running root_sensitivity.py
reproduced 22/24 unchanged roots after suppressing the B5 output
(KBQA-20261216224931). OP166 does not execute that tree evaluator.
The MPNet continuation runs on the host, outside this guest. No B5
speedup is attributed to NEO. The transferable lesson is to perturb the
actual computation and follow its effect to the final score.

## Reproduction

Run from Neo3000. The first commands use the saved packet only.

```sh
D=tools/qwen35-small-probe/qtape/holo/key_delta
python3 -B "$D/verify.py"
(cd "$D" && OPENBLAS_NUM_THREADS=1 python3 -B -W error -m unittest test_delta test_continuation)
```

For model replay set MAPS to the directory containing the original CatCAS
relay files neo-jdonor-20261215-map.npz and neo-guarded-j-20261215-parameters.npz,
and MP to the pinned all-mpnet-base-v2 safetensors checkpoint. The primary
local check returned 1 on the recorded backend and emitted its report.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B "$D/study.py" "$MAPS" "$MP"
python3 -B "$D/oracle.py" "$MAPS" "$MP"
python3 -B "$D/audit_cache.py" "$MAPS" "$MP"
python3 -B "$D/drift.py" "$MAPS" "$MP"
```

For the machine-specific check, dispatch_batch.py accepts 323 and rest.
It emits the read-only diagnostic program to standard output. Run each
under the CatCAS neo3000 account from its inference directory with
isolated Python, no bytecode, bounded resources and the original files.
The pinned AGS reviewer (worker_ref 94341c74f63e2d710507, helper_count 0)
reviewed the proposal and challenged the numerical and cache claims.
The primary verdict remains unchanged. The next performance question is
whether the paired receiver saves wall time against actual cached inference
under controlled conditions while retaining the required precision.
