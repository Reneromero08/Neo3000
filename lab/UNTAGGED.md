# Can a fixed memory return the latest J value without a write index?

**Neo3000 · CatCAS CPU · 15 December 2026 MST · OP163 · Qwen3.5-0.8B BF16**

**Yes, for four structured addresses.** We removed the external index
channels and the log of past keys. After 512 writes a single query
retrieved the latest 32-dimensional J message exactly at its stored
precision. Passing it through the frozen receiver gave **254/256**
correct polarity choices and **230/256** image choices. Across all four
main checkpoints, **zero of 2,048 choices changed** relative to decoding
the original message alone. This includes every mistake.

The memory retains four current values. Overwriting a value discards it.
The key design and feedback rule supply the addressing logic. A classical
16×16 memory with the same key geometry and raw input got every choice
right. The strongest result is the precision and causal verification of
a programmed memory interface on borrowed cells.

![Comparison of single reads after 512 writes](neo-q38-untagged-20261215.png)

[Plan before contact](../tools/qwen35-small-probe/qtape/holo/untagged/PLAN.md) ·
[Proof and bounds](../tools/qwen35-small-probe/qtape/holo/untagged/PROOF.md) ·
[Full results](neo-q38-untagged-20261215-results.json) ·
[Reproduction](../tools/qwen35-small-probe/qtape/holo/untagged/REPLAY.md)

## What changed

The [earlier inverse](ADDRESS.md) used an extra coordinate for each write
and a record of addresses. Here a 144-byte write contains only a 16-byte
key and 32 signed 32-bit coordinates. The [guest](../tools/qwen35-small-probe/qtape/holo/untagged/stream.c)
has fixed buffers. The transport counts blocks and checks their hashes.
No numerical index enters the payload, stored vector or readout.

Four unit keys share three components of magnitude ½. On another four
coordinates their sign patterns are orthogonal, with magnitude ¼.
Distinct keys have cosine 0.75. To form the dual query $u(k)$, keep only
the four smaller components and multiply them by four. Thus
$k_i^T u(k_j)=1$ for a match and zero otherwise. A single key suffices.
This is the critical assumption. Overlap by itself would give no such
guarantee for an arbitrary learned key.

For a new message $x$ the measured neutral head update is
$S'=S+(v-Sk)k^T/2$. The ordinary arm uses $v=x$. Feedback sets
$v=Sk+2(x-Su(k))$, using only the current matrix and write. Substitution gives

$$ S'=S+(x-Su(k))k^T. $$

By induction from zero, $S$ is the sum of four outer products of the
latest messages with their keys. A dual query selects one summand.
OP163 executes the reduced equation in integers. The independent native
check uses the unsimplified feedback and the actual gated delta head.
The host explicitly schedules operations. The model did not learn this
rule, choose its own addresses or generate a sequence autonomously.

## Blind design

The [committed draw](neo-q38-untagged-20261215-design.json) excluded 768
previous retrieval records. We used 960 distinct additional images from
E. Alpaydin and C. Kaynak's [UCI optical handwritten digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The scikit-learn 8×8 images were block averaged to 4×4, centered and
normalized. This is a two-alternative vector match. The polarity panel
compares an image to its negative. The image panel compares two different
images of different digit classes. Neither is ten-class recognition.

* Each panel has 64 randomized frames. Each frame includes eight input
  vectors, two opposite assignments and two queried addresses per
  checkpoint. The same small bank supplies distractors throughout a
  history. A is overwritten on write 2 and never refreshed. B is
  rewritten after a stale value at every interval. At 512, A has endured
  510 intervening writes and B between 1 and 127. C and D absorb
  interference. The blind queries target A and B.
* The [encoder](neo-q38-untagged-20261215-encode.json) operated on 1,024
  isolated continuous observations through four real HOLO-loaded Qwen
  blocks, plus eight reference checks. The projection, encoder, receiver
  and calibration remained fixed. No tokenizer, token IDs, model server,
  sampling or fitting were used.
* The [tape process](neo-q38-untagged-20261215-tape.json) received numeric
  operands. Each pair of cues followed the commitment to the entire live
  tape. The [mixer](neo-q38-untagged-20261215-mix.json) shuffled 22,113
  rows including controls. The [receiver](neo-q38-untagged-20261215-decode.json)
  saw J vectors with the order, images, schedule and raw evidence masked.
  Its 43,952 stored entries matched the prior fit. Reversing row order
  produced identical predictions. Separate forward calculations differed
  by at most 3.89 × 10⁻¹⁶.
* The key and grader remained local. The [opening](neo-q38-untagged-20261215-opening.json)
  follows the Git prediction seal. This is procedural blinding under a
  single custodian. It does not provide independent hardware attestation
  or guarantee secrecy against a privileged operator.

## Matched outcomes

Each entry is the number correct out of 256, ordered **polarity / image**.
The primary analysis uses the first dirty origin and the nonlinear receiver.
The other origin is a reproducibility check on identical histories.

| Writes | Feedback + dual | Ordinary + same dual | Ordinary + ordinary | Feedback + ordinary | Original signed 16×16 |
|---:|---:|---:|---:|---:|---:|
| 8 | 254 / 230 | 234 / 193 | 155 / 149 | 136 / 144 | 134 / 139 |
| 32 | 254 / 230 | 240 / 206 | 145 / 150 | 140 / 144 | 130 / 131 |
| 128 | 254 / 230 | 238 / 194 | 134 / 145 | 134 / 144 | 129 / 128 |
| 512 | 254 / 230 | 235 / 199 | 135 / 156 | 140 / 142 | 128 / 128 |

At 512, the primary result was **99.22%** (95% frame interval
97.66–100%) and **89.84%** (84.38–94.53%). The cold and recently
rewritten addresses had equal primary accuracy within each panel.
Across both assignments and cues, 63/64 polarity and 51/64 image frames
were entirely correct. Against the stale third vector, the corresponding
choice rates were 95.31% and 87.50%. The secondary frozen linear head
matched its own isolated choices at 256/256 and 210/256.

### Four prespecified comparisons at 512 writes

Gains and intervals are in percentage points. Each sign test uses paired
frame means and discards tied frames. The intervals use 50,000 paired
frame bootstrap samples with seed 163038. We count each of 64 frames per
panel once. Repeated queries, checkpoints and dirty seeds add no
independent samples.

| Panel | Comparator | Gain | 95% interval | 1.25th percentile | Better / tied / worse | One-sided exact p |
|---|---|---:|---:|---:|---:|---:|
| Polarity | Chance | +49.22 | 47.66–50.00 | 46.88 | 63 / 1 / 0 | 1.08 × 10⁻¹⁹ |
| Polarity | Ordinary + dual | +7.42 | 4.30–10.94 | 3.91 | 17 / 47 / 0 | 7.63 × 10⁻⁶ |
| Image | Chance | +39.84 | 34.38–44.53 | 33.59 | 51 / 13 / 0 | 4.44 × 10⁻¹⁶ |
| Image | Ordinary + dual | +12.11 | 7.81–16.41 | 7.42 | 27 / 35 / 2 | 8.12 × 10⁻⁷ |

All four comparisons passed the 75% accuracy, five-point observed gain,
positive lower bound and p < 0.0125 criteria. The interval for polarity
against ordinary writes includes gains below five points. These sign
tests describe the direction of paired differences. Confidence intervals
estimate their mean size.

### What the controls establish

* **Causal dependence.** At each of 2,096 checkpoints, a reversible sign
  change to the corrected tape columns exchanged the two answers to the
  same queries. Undo recovered the original hash. Swapped accuracy at
  512 fell to 2/256 and 26/256. Restoring the borrowed cells gave zero
  read vectors. The constant readout scored 128/256 on each panel.
* **Compact controls.** A raw dual-key 16×16 update and a four-entry
  table each solved all 2,048 main choices. With already decoded
  singleton values, each reached the same 254 and 230 at 512. The
  difference from the raw control occurred before storage or at decoding.
  The old signed rule is a weak comparator here. Its poor score does
  not show an advantage over compact associative memory.
* **Precision.** Every corrected dual read equaled its rounded Q24 value.
  Maximum absolute error against the original J was 2.98023224 × 10⁻⁸,
  within the 3.1 × 10⁻⁸ gate. The highest relative vector error was
  2.97 × 10⁻⁷. Q26 state arithmetic introduces no additional rounding
  on this path. The ordinary update is separately rounded. The
  [independent replay](../tools/qwen35-small-probe/qtape/holo/untagged/oracle.py)
  reconstructed the full tape hashes, serial digests and all 670,720
  checkpoint output words. A scalar scorer agreed on 38,912 votes.
* **Native parity.** A [separate instrumented CPU run](neo-q38-untagged-20261215-native.json)
  used the first eight shuffled frames (seven polarity, one image),
  both assignments, through 512 writes. Head 8 had unit decay to FP32
  precision and gain ½. The controller read its active state to formulate
  the next write. Over 8,320 graph steps, maximum absolute recurrence
  and contraction errors were 9.69 × 10⁻⁸ and 5.75 × 10⁻⁸. Maximum
  discrepancy from tape J was 2.91 × 10⁻⁷. Both heads matched all 128
  tape decisions. This measures a subset of one recurrent block.

## Long histories and what stayed bounded

Two dirty origins (17 and 0xdeadbeef) each ran the same 256 histories
through 8, 32, 128 and 512 writes. Every output word agreed between
origins. The first four shuffled frames continued in a separate run
from seed 71 through 2,048 and 8,192. All earlier checkpoints agreed.
**All four extension frames were polarity frames.** Both assignments
gave 16/16 choices at each of the six checkpoints. At the end A had
survived 8,190 intervening writes. This is a numerical stress result
with eight histories. Image matching beyond 512 remains untested.

A [post-opening host check](../tools/qwen35-small-probe/qtape/holo/untagged/pairs.py)
used the identical C leaf under address and undefined-behavior sanitizers.
It generated 8,192 distinct synthetic vectors including near-limit
coordinates. The first address was written once. All 12 ordered address
pairs were tested on repeats of that stream. All 144 dual reads and
their swaps agreed exactly with a separate table. The six committed
states were independent of preceding query order. This adds no blind
data or CatCAS runs.

### Resource and restoration accounting

The guarded V15.1 kernel with OP163 ran under QEMU TCG on CatCAS.
There were 33 measurement boots and three registration checks, plus
eight [commissioning boots](neo-q38-untagged-20261215-commission.json).
A malformed key, corrupted digest and injected live bit fault were
rejected. In the study 327,680 writes were performed over 520 loans.
Each loan returned the full 16 KiB tape to its seeded SHA-256 and
verified a zero read after return. The two arms shared a boot and
occupied separate regions. The tape held the recurrence. Encoding,
native parity and the frozen receiver ran in separate CPU processes.

| Component | Size or measured cost |
|---|---:|
| One active matrix, 32×16 signed int32 | 2,048 bytes |
| Both matrices on dirty tape | 4,096 bytes |
| Original bytes kept for XOR masking and return | 4,096 bytes |
| Clean static storage for the leaf, including that backup | 6,592 bytes |
| Compact four-entry Q24 J table, excluding routing | 512 bytes |
| Native full first-block state, separate from guest | 1,048,576 bytes |
| Emulated machine | 128 MiB |
| Tape process group | 676.34 s, peak 107,048,960 bytes |
| Native parity group | 434.56 s, peak 1,678,237,696 bytes |
| Encoding group | 92.41 s, peak 1,683,783,680 bytes |
| Frozen decoding group | 5.07 s, peak 174,104,576 bytes |

The leaf allocated no heap. Guest stack, kernel services, the native
576-position context, model, host source bank and growing audit traffic
are additional costs. Some processes overlapped. These are per-group
measurements under 8 GiB limits with zero swap and OOM events.
The restoration copy costs as much space as the borrowed cells.
No net memory or speed advantage has been established.

The guest cleared its input, request, response and saved-cell buffers.
Guest and CPU processes exited. Their allocators, transient CPU state
and model contexts were discarded. The HOLO archive was read-only.
No CUDA context was used. Host inputs and audit evidence were retained.
Restoration applies to the borrowed tape cells, with no whole-machine
restoration claim.

## Evidence and next discriminating test

| Stage | Neo3000 revision |
|---|---|
| Frozen design and material commitments | acb676a |
| Physical execution and isolation | 553738f |
| Encoded messages and decoder pins | 8a39c5b |
| Scorer, proof and native observations | 1dd2961 |
| Predictions and inputs sealed before key release | 30c7dfe |
| Opening and outcomes | 9f70578 |

The leading open question is the cost of addressing. Test unstructured
continuous keys, freeze the allowable metadata and charge the cost of
forming each dual. Query all addresses on new data with both panels
represented at long delays. Keep the exact compact comparator. A test of
larger live capacity must increase the number of simultaneous bindings
independently of the number of overwrites.
