# NEO 180 · Which part of the message affected MPNet?

**CatCAS · 16 December 2026 · Checkpoint 2 · Blind rejection**

Changing Qwen's message changed MPNet's internal state. Neither requested
answer changed sign across the paired worlds on any of the 128 trials.
When the true answer changed, the model got both worlds right on **0/65**
direction questions and **0/77** agreement questions. The frozen external
decoder recovered 32/65 and 31/77 from the same J32 bytes. This rules out
loss of all useful information before the decoder as the sole explanation.

[Registered results](neo-infinity-causal-180-results.json) ·
[Additional diagnostics](neo-infinity-causal-180-supplement.json) ·
[Sender](neo-infinity-causal-180-encode.json) ·
[Reader and V16 receipts](neo-infinity-causal-180-read.json) ·
[Predecessor](CROSS167.md)

## Registered results

Each rank count has denominator 128, each single-world column 256.
The final column counts pairs where both rankings were right.
A tie earns zero. A cut cannot rank worlds because its two scores coincide.

| Route | Direction rank | Agreement rank | Direction singles | Agreement singles | Both ranks |
|---|---:|---:|---:|---:|---:|
| Live MPNet | 67 | 63 | 139 | 131 | 31 |
| Replace K | 67 | 63 | 139 | 131 | 31 |
| Replace V | 61 | 65 | 139 | 131 | 29 |
| Replace both | 61 | 65 | 139 | 131 | 29 |
| Static | 66 | 59 | 137 | 128 | 33 |
| Cut | 0 | 0 | 127 | 119 | 0 |
| Opposite-query scramble | 67 | 60 | 125 | 121 | 33 |
| Restore | 67 | 63 | 139 | 131 | 31 |
| Frozen decoder + arithmetic | 92 | 87 | 186 | 160 | 67 |
| Original image + arithmetic | 128 | 128 | 256 | 256 | 128 |

Live ranks were **52.34%** (descriptive 95% Wilson interval 43.75–60.80%)
and **49.22%** (40.71–57.78%). Both fall below the required 65%.
The nine one-sided exact sign tests all missed .05/9. The smallest p
was .318 for agreement versus static. These tests share observations.
The registered correction does not require independence between tests.
No single-stream swap changed an answer sign. Neither selective swap
criterion passed in the 22 direction-only and 34 agreement-only pairs.

| Paired comparison | Direction wins / losses | Agreement wins / losses |
|---|---:|---:|
| Against chance | 67 / 61 | 63 / 65 |
| Against static | 21 / 20 | 22 / 18 |
| Against scramble | 28 / 28 | 16 / 13 |
| Spared versus targeted replacement | 67 / 61 | 65 / 63 |

Joint ranking against static yielded 9 wins and 11 losses. Ties are
excluded in the paired sign tests and retained in the gain denominators.

## What crossed the boundary

The [protocol](../tools/qwen35-small-probe/qtape/holo/causal180/PROTOCOL.md)
was committed after a public, unscored transport pilot on a spent Study 179
packet. Each independent unit is two new continuous 4×4 two-stroke images.
Each world was observed once. A separate CPU service ran the first four
blocks of the Qwen3.5-0.8B HOLO path and projected each state to 32 doubles.
Only after their commit did the custodian draw two random orthonormal axes
u and v for each pair. Both worlds saw the same probes.

Each eight-message batch used two OP166 loans on the CatCAS V16 dirty tape.
Each loan carried four slices of the binary64 words and an XOR parity slice.
The CPU callback reassembled J from guest replies, evaluated the unchanged
43,952-parameter decoder and sealed its output and input digest. After the
outer tapes returned, the CPU used those reconstructed messages for MPNet.
The guest provided reversible transport. Qwen, MPNet and the decoder
ran outside it. Host buffers existed throughout. No speed, memory savings,
exclusive tape custody, autonomous goal selection or unbounded claim follows.

For a,b in {+1,−1}, feed (a u + b v)/√2 through MPNet's frozen continuous
camera and four query layers. Independently lift J through the existing
inverse alignment. Run both slots together through layers 4–11. Call the
unchanged linear probe of the final query state s(a,b). The two outputs
are the four-corner means of a s(a,b) and a b s(a,b). No product of neural
scores is taken. These are two requested functions under a common query
design. Their scores are projections of the same responses.

* **Direction** predicts the sign of x·u and ranks worlds by x·u.
* **Agreement** predicts whether x·u and x·v have the same sign and ranks
  worlds by their product.

The original probe was fitted for opposite-query differences. The even
component needed for agreement is a zero-shot use of that readout. No
weights, alignments, decoder parameters, thresholds or signs were fitted
on this draw. No tokenizer, language-model head or inference server was used.

## What the interventions identify

Cache the intact incoming message keys and values at each layer and signed
query. Recompute only the query slot. Replace one stream at a time with its
matched partner, or both. A two-stream replacement must recover the other
world. Reinstating both original streams must recover the original state.
This is restoration by clamping cached edges, a different intervention
from undoing a memory write. The donor trajectory stays fixed even if the
modified query would normally feed back into it.

The cut blocks attention to the message. Static averages donor values and
mixing probabilities over the four signed queries. Scramble permutes a
world's donor states to the opposite signed probe. The latter preserves
the multiset of incoming states, while breaking their query assignment.
Single-stream swaps can depart from the normal joint distribution. The
experiment cannot isolate individual heads or prove absence of other
usable representations.

## Why all rankings reversed under value replacement

**Post-opening diagnostic.** Write Fij for the margin under the key stream
from world i and value stream from world j, holding the signed probe fixed.
The intact difference is D = F00 − F11. Replacing keys gives H = F10 − F01.
Replacing values gives −H. The two hybrids are the very same observations
in reverse order, verified byte-for-byte. Thus the reversal under V and
preservation under K count as one finding per operation.

The two signed factorial main contrasts are K = (D − H)/2 and V = (D + H)/2.
For every pair in both tasks, D and H have the same sign. Equivalently,
|V| exceeds |K|. The ratio of the norms ||K||/||V|| is .00964 for direction
and .01026 for agreement. The smallest absolute hybrid gaps were .4174 and
.0185, far from the 1e−8 tie rule. This describes the paired differences
of this intervention. It cannot equate pathway importance with differences
under unit-normalized interventions or assign independent causal roles.

For each margin s, compute the across-world half difference d and half
sum m. The fraction Σd² / Σ(d² + m²) was **0.0229%** for direction and
**0.0430%** for agreement. A common response dominates. Even after the
common term cancels, the rankings failed. The independent-pair binomial
one-sided simultaneous 95% upper bounds for these two rank rates were
61.24% and 58.20% (exploratory Bonferroni, two endpoints). Pair independence
assumes the stateless, lane-independent numerical path. On the four tapes
respectively, direction got 11, 16, 18 and 22 of 32 correct, agreement
15, 14, 18 and 16. No hardware-population inference follows from four tapes.

## A control for a false workspace claim

For a decoded vector z let A = z·u, B = z·v and t = (a A + b B)/√2.
A single scalar function √2 t + t² yields Walsh coefficients A and AB
exactly by expansion. The observed maximum error on the frozen decoder
was 2.22e−16. A common external nonlinearity can therefore generate both
operations. As a supplementary readout, the pinned historical kernel
from Study 178 feeding this one function ranked 98/128 and 88/128.
It was evaluated after opening and is excluded from the registered tests.

**Next falsifier.** Recapture spent inputs under a separate calibration ID.
Retain terminal query vectors under the same cuts and test a readout
independent of Dw. Use separate discovery and validation pairs, a
query-only predictor and a static donor bypass. This archive has
scalar responses, movement norms and checks, insufficient to train or
evaluate a replacement hidden-state probe. Freeze any new instrument
before a separate blind replication. Preserve the current negative.

## Integrity, cost and replay

| Stage | Revision |
|---|---|
| Contract and source | `7b9c5eb` |
| Image commitment | `2e8b73d` |
| Sealed J | `da170bc` |
| Late commitment | `9871ce5` |
| Sealed responses | `b18d7a4` |
| Opening and independent checks | `f285c86` |

The local custodian controlled both seeds. The reader service could not
read the raw input packet. The seed disclosures followed the response
commit. This is procedural blinding under a trusted operator. The pinned
DeepSeek lead reviewed the prospective design only, with no seeds or
outcomes. Neither a second independent operator nor a hardware enclave
verified the execution.

* All 64 five-epoch loans, 320 epochs, four occupied-tape restorations
  and four outer returns verified by an independent dictionary replay.
  The loan traces account for 2,773,248 outbound and 514,752 inbound
  bytes under the OP166 audit convention. One J32 payload is 256 bytes.
* 256 sender observations plus eight reference checks. Largest projection
  difference 3.63e−8. Independent decoder error 2.22e−16. Restoration,
  complementary whole-world replacement and cut state errors were zero.
  An independent tail implementation checked two signed query cases
  in each of four sampled batches, maximum discrepancy 1.86e−15.
* Sender and reader resources peaked at 1,689,563,136 and 462,524,416
  bytes, with no swap, pressure events or OOM. QEMU used isolated TCG
  with networking and display disabled. After the loans, the five
  low-priority MPNet worker threads were pinned to cores 1–5 partway
  through the read because cores 2–5 were isolated from normal scheduling.
  The controller retained cores 0–5. Timings are unsuitable for comparison.

From Neo3000 with NumPy 2.3.5 and SciPy, use the offline checks below.
The independent audit checks stage ancestry and exclusions, rebuilds
the camera and axes and scores the represented numbers as exact rational
values. It checks every panel and recomputes the nine tail probabilities
by recurrence. It cannot regenerate the physical run.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd tools/qwen35-small-probe/qtape/holo/causal180
python3 -B score180.py verify
python3 -B independent.py
python3 -B controls180.py
python3 -B -m unittest test180 test_audit180
~~~
