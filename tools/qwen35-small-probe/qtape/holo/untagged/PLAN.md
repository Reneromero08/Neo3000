# Prospective OP163 test of untagged streaming memory

15 December 2026 MST. Neo3000, CatCAS CPU, neo-q38-untagged-20261215.
Commit the draw and this analysis plan before any challenge model or tape
execution. The synthetic pilots used no challenge rows. The launch unit
is bounded to six low-priority CPUs, idle I/O, 6 GiB high, 8 GiB max,
no swap, no network, no display. Freeze Qwen3.5-0.8B BF16 HOLO, camera,
rowwise J projection and both fitted heads of the 43,952-entry receiver.
No vocabulary path, language output, token IDs, fitting or search.

## Hypothesis and alternatives

The previous inverse needed one extra channel per write and its address
history. Test **zero** write-index channels and **zero** past-address log.
Test the neutral first-block head 8, for which exp(gate) rounds to 1 in
FP32 and beta is 1/2. Test a fixed four-address code rather than general
continuous addresses. Each 16D unit key k has three shared coordinates
of magnitude 1/2, four private coordinates of magnitude 1/4, and zeros.
The four private sign rows are orthogonal. Each frame independently
randomizes signs, axes and assignment. Distinct addresses have cosine
0.75. A read uses k or u(k), the vector of the four private signs.
Hence u(k) has norm 2 and k_i^T u(k_j) equals the identity. No lookup
of earlier keys is needed. The experiment supplies operation boundaries.

Cross ordinary and feedback writes with ordinary and dual reads. Store
two 32×16 matrices on actual masked tape. At each write to k with J=x
send either v=x or v=S k + 2(x−S u(k)) through the neutral head update
S' = S + (v−S k) k^T/2. The sole causal change under test is the write
feedback on the same input stream. The primary route is feedback with
a dual query. Give the ordinary write rule that same query. In exact
arithmetic feedback makes S' u(k)=x and preserves all other bindings.
Measure both the unmodified and compensated projections. The promise
is bounded *last value per address*, never all historical values.

## Executions and limits

1. Use 128 fresh frames (64 polarity, 64 different-image pairs) from
   the scikit-learn UCI digits file, excluding every one of the 768
   source rows from the three prior retrieval draws. Use eight continuous
   vectors per frame including signed partners, 960 distinct source
   records in total. Slot 2 is a third image of a different class.
   The local key locks the draw, order, classes and assignments. Send
   only unlabelled vectors and a separate operand schedule. The camera
   is the established normalized 4×4 block-mean map. Each unique input
   position is encoded by four real Qwen blocks as an isolated value.
2. Counterbalance live values X and Y by exchanging assignments in each
   frame. Overwrite A's stale value on write 2 and never refresh A.
   Overwrite B with a fresh assigned value following a stale write,
   then leave a randomized gap. Intermediate writes use B,C,D and
   five other image vectors. Query both addresses after 8,32,128,512
   writes, in pseudorandom order. No hidden resets between checkpoints.
   All writes are full numerical k,J records. No query leaves the host
   before its checkpoint commitment. Score these 256 histories once.
3. Run the guarded V15.1 QEMU/TCG kernel plus opt-in OP163 on CatCAS,
   at most 16 histories per boot. Commit to the full 16 KiB tape before
   each query. Two 512-word XOR-masked matrices share a 1,024-word
   original-content save area. Each active matrix has 2,048 bytes.
   Count the 4,096-byte clean original buffer, 8-record UART buffer,
   outputs, model, I/O and audit records separately. Always restore
   before reusing the same physical guest address. Exact Q24 input,
   Q26 state and checked 64-bit sums. Reject overflows. Verify full
   hashes, seed identity, intermediate state and response bytes offline
   on every case. No replay of input to perform a READ or restoration.
   The host source bank, ledger and verifier are classical.
4. Swap the two queried private patterns on the live corrected state
   by a reversible column sign change. Require changed state, reversed
   responses and exact undo. Clear both states after the last query
   and require physically zero responses. Same-state wrong cue and
   constant answer are controls. Require two distinct dirty initial
   states for every base history (17 and 0xdeadbeef) and identical outputs.
   Prospective extension on **first four shuffled frames**, both
   assignments, fresh seed 71 through 2,048 and 8,192. Require equal
   overlapping prefixes. Extension is a numerical stress check only.
   The synthetic commissioning includes a corrupted live bit, malformed
   key and bad input digest, all refused with exact closure.
5. Independently replay the first eight shuffled frames (both assignments)
   through 512 writes on the real instrumented Qwen CPU graph at FP32
   state precision. Use only head 8, active 32×16 support, no tags.
   Emit native dual reads. Require per-step recurrence and contraction
   errors under 2e−5, max absolute J difference below 2e−5 and identical
   primary choices to tape for the subset. Never replace guest output
   with a native or CPU oracle. Charge native context separately.
6. Anonymous receiver service on CatCAS sees a private permutation of
   the J rows, including controls, isolated writes and parity subset.
   Mask models, source, mapping, schedules, order and raw evidence.
   Check package/arrays before and after, row-order invariance and
   independent forward difference below 1e−11. Save all scores, code
   and evidence under Git before opening the key. No outcome retries.
   Custody is procedural with one author, not third-party blinding.

## Decisions

Each prediction is compared against the two unit values off-device.
Use sign of the dot with target minus foil, ±1e−10 counts half. The
nonlinear head is primary. Report linear and stale comparisons separately.
Treat each frame, not its two assignments, cues or four checkpoints,
as one sampling unit. Require bit-exact retrieval of each *quantized*
J on every dual feedback read, maximum coordinate error below 3.1e−8
against pre-quantization J, and zero changed decisions from decoding
the original J. Require all swaps, clears, complete restoration,
independent replay, pilot faults and native checks above.

For each panel at 512, compare feedback + dual against (i) chance
and (ii) ordinary + dual. Require at least 75% accuracy, gain of at
least five points, one-sided exact sign p below .05/4 on non-tied
frame means, and a positive lower .0125 percentile-quantile (1.25th
percentile) of 50,000 paired frame bootstrap means, seed 163038.
Also give two-sided 95% percentile intervals. A comparative claim
requires both panels. Report earlier checkpoints, both address roles,
direct reads, swap, stale and long tail descriptively. Compare with
the original signed 16×16 rule, strongest exact raw dual 16×16, an
exact four-value associative table and dual storage of decoded values.
No superiority to compact controls, autonomous routing, arbitrary-key,
unbounded capacity, whole-model restoration or resource advantage is
presumed. Keep all negative results.
