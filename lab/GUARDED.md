# Guarded Qwen computation and the shared J-space test

**Neo3000 · CatCAS · 15 December 2026 · experimental record**

**The frozen Qwen-trained receiver transferred to an independently
aligned MPNet sender.** Accuracy reached 81.41% against 50.45% without
alignment. Qwen scored 86.57% on the same objects. A separate supervised
probe recovered 98.89% from the delivered messages, and the raw camera
inverse scored 100%. See [the design](#11-frozen-receiver-with-a-different-donor),
[the blind results](#12-transfer-results-and-limits) and
[the exact margin check](#13-where-the-lost-accuracy-went).

**The new supervised receiver beat both linear baselines on fresh
blind panels.** It answered 21,270 of 24,576 primary questions
correctly, 843 more than the data-matched linear map. The decoder
committed its 16D predictions before seeing any question. All 32,768
candidate decisions agreed between guest-projected and dense messages.
See [the MPNet diagnosis](#8-why-mpnet-changed-16-signs) and
[the new comparison](#10-blind-reconstruction-results).

**The block-zero beta substitution passed on all 64 inputs.** The substituted
Qwen3.5-0.8B forward finished before the native comparison started. Every
pre-sigmoid gate word and every final hidden word matched the native CPU
result. Zeroing the gate changed all 64 final vectors.

**Qwen matched the native CPU across six supplied positions.** The guest
computed the complete block-zero QKV projection, causal convolution and
SiLU in a single call per sequence. Across two panels all 221,184 live
stage words and 12 final hidden vectors matched exactly with the revised
comparator. The original comparator failed five checks. The guest, input
packets and guest receipts were identical in both comparisons.

**The eight-position intervention showed a lasting downstream effect.**
On both new pairs, exchanging an earlier guest signal changed Qwen's
last hidden state after the instantaneous inputs had become identical.
Both reciprocal interventions and both reset controls passed. Section 5
shows the positions where the difference entered and left the guest.

**The blinded shared J-space study failed its transfer and precision
criteria.** Both MiniLM receivers beat chance on single axes in both
panels, but only 13/42 primary comparisons passed. No two-axis comparison
passed. MPNet changed 16 of 512 signs relative to dense reconstruction.
All 576 tape programs verified and all 768 deliberately altered rows
were recovered. The linear readout of the same messages beat all three
neural receivers in both panels.

The evidence supports a bounded, causal Qwen branch and exact restoration
under the tested interventions. It leaves general latent communication,
autonomous generation, resource savings and unbounded reuse unproved.

## 1. Boundary and provenance

All paths below are relative to Neo3000. The experiment source directory
`G` is `tools/qwen35-small-probe/qtape/holo/guarded`. Prior work is in
`lab/V15.md` and `lab/JSPACE.md`. The historical runners remain unchanged.
The scientific records are in `lab/results.jsonl` and the files below.

| Question | Preregistration | Evidence | Decision |
|---|---|---|---|
| Does the guarded kernel preserve the V15 packets? | `7ebd791` | `3a78b0d` | All 300 matched |
| Does source-derived beta work before the native pass? | `5eb5d9c` | `7e23169` | Exact on both panels |
| Can the initial chain cover real weights? | `74980f2` | `15ac94c` | Rejected on the first call |
| Does the replacement match six native positions with the original comparator? | `eed6ac9` | `0be68f8` | Rejected, 41/46 checks |
| Can a second implementation reproduce the guest? | `4698852` | `45e1424` | 12 receipts and 33 stage digests |
| Do explicit coordinates and retained taps yield native parity? | `92e315b`, `c97709f` | `0b935d3` | Accepted, 46/46 checks |
| Does earlier guest state affect a later hidden vector after the signal returns to baseline? | `28b9f57` | `3970504` | Accepted on both new pairs, 56/56 checks |
| Can a separate calculation reproduce the eight new receipts from source? | `aa4015e` | `b2ff652` | All eight matched |
| Does J preserve signs and pass all transfer controls? | `775038d`, amendment `f2ea1aa` | `3e61b14` | Both criteria rejected |

The port uses the Lab's V15.1 revision 2 lineage with the subsequent
guarded-feedback patch. The source snapshot includes local changes in the
Lab checkout. The upstream branch name alone cannot reproduce this build.
`G/manifest.json` binds 29 inputs, the adapter and three images to the two
Lab receipts. The OP57 source SHA-256 is
`95355d06ca2be90ccd427a4abc68656607490dfa53e73dcf39905215c858957b`.
The guest's registry reports hardening version 151. The V16 timing candidates
are outside this comparison.

The lossless HOLO archive SHA-256 is
`be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f`.
Inputs enter as continuous embeddings. There is no tokenizer, generated
text, vocabulary scoring, GPU or inference server in these trials. QEMU
uses a single TCG CPU, 128 MiB of guest memory and no display or network.
The CatCAS service runs at nice 12 with idle I/O, an 8 GiB hard limit,
6 GiB high threshold and zero swap. Admission requires more than 12 GiB
available, with repeated checks for more than 6 GiB. A unit's peak includes
the worker, verification and guest process within that cgroup. It is neither
whole-machine usage nor a memory-savings estimate.

## 2. Kernel and feedback

A registry comparison required the 57 original descriptors to be an
unchanged prefix of the 60-entry mixed registry. Addresses 155, 157 and
158 implement the NEO guard, projection and vote. Their receipt opcodes
remain 55, 57 and 58. Native OP57 uses the separate N571 interface.

For each native four-step recurrence, let D and F be the dense and
factored Q12 operators. At step t both take the same previously selected
vector. Select the complete dense row if **any** signed 32-bit word differs.
Hash each proposed and selected row as 32 little-endian signed words.
The unguarded path feeds its own output back and is checked separately.

| Fixture | Fallback mask | Selected dense steps out of four |
|---|---:|---:|
| A, hidden or exposed | 0 | 0 each |
| B and C, hidden | 0 | 0 each |
| B and C, exposed | 15 | 4 each |
| Coupled | 9 | 2 |

The seven cases reproduced 84 per-step digests and seven sequence digests.
Exposed B coordinate 7 was `790, 152, 29, 6` with selection and four zeros
without it. The coupled mask selects steps one and four. Ten of 28 steps
selected dense output. Both branches computed all 28 steps. Two additional
out-of-range packets were refused without a selected output. These fixtures
exercise numerical behavior and do not estimate a production fallback rate.

For the port, only the transport address at byte 12 changed. After checking
the new input digest the verifier substituted the old digest in the receipt
and required exact equality with its predecessor. An integer witness checked
row contents, tape snapshots, casts and endpoint commitments.

| V15 packet set | Programs | Rows | Planned refusals |
|---|---:|---:|---:|
| Controls | 11 | 35 | 2 |
| Sender | 48 | 384 | 0 |
| Receiver | 135 | 2,816 | 0 |
| Beta | 106 | 1,696 | 0 |
| Total | 300 | 4,931 | 2 |

All 311 boots, including two registries and nine native tests, matched the
expected initial and final SHA-256 of the full 16 KiB tape. These were
separate guest lifetimes. Packet replay generated no new neural predictions.

## 3. External-first Qwen beta

A 1,024-dimensional continuous camera input was normalized from the archive's
RMS parameters and rounded to BF16. The complete 1,024 by 16 beta projection
used five and four signed base-128 limbs. Twenty pairs per batch yielded
1,280 projection rows in 80 calls. The host verified partial integer products
and recombined them, with a 12 KiB classical snapshot per projection call.
The injected graph omitted the native beta multiply. It received the
reassembled FP32 tensor. Predictions and the zero-supply control were
sealed before the native worker ran.

| Input seed | Subjects | Gate differences | Final hidden differences | Hidden words changed by zero supply |
|---|---:|---:|---:|---:|
| 151557, reproduction | 32 | 0 / 512 | 0 / 32,768 | 32,768 / 32,768 |
| 15120817, fresh | 32 | 0 / 512 | 0 / 32,768 | 32,768 / 32,768 |

The old panel reproduced the earlier input, tap, gate and hidden digests.
The guard test subsequently used a native checkpoint. One-bit faults at
lanes 0, 8 and 15 produced 192 exact recoveries across the two panels.
All 64 clean rows were accepted. This measures detection and recovery
with a reference available. It does not establish recovery from mistakes
shared by the checkpoint and candidate.

| CatCAS job | Boots | Elapsed seconds | Peak bytes | Swap bytes | OOM events |
|---|---:|---:|---:|---:|---:|
| Guarded port | 311 | 130.479 | 235,094,016 | 0 | 0 |
| External beta | 98 | 152.501 | 1,681,678,336 | 0 | 0 |
| Initial chain refusal | 4 | unavailable | 184,262,656 | unavailable | unavailable |

Beta projection took 30.803 seconds including its verification path.
Each of the two worker instances requested 1,537,627,008 archive bytes
across 23,464 reads. The injected worker made 130 row calls and the native
worker made 70 including controls and checks. The 98 boots comprise two
registries, 80 projections and 16 guard calls. Restoration is included in
these times. There is no isolated restoration timer or matched speedup trial.
The recorded initial chain CPU time was 35.079 seconds, distinct from
elapsed wall time.

## 4. One guest across six positions

The private extension at address 161 preserves the 60 descriptors and
adds a single call per arm. Input comprises six known normalized BF16
positions, the complete 6,144 by 1,024 BF16 QKV matrix and 6,144 sets of
four FP32 causal coefficients. This branch runs in parallel with beta.
The projection, convolution with prior rows and SiLU share one guest
and tape across all six positions. The guest works in 96 independent
64-channel tiles. The host receives only the terminal neural tensor and
audit metadata. The Qwen continuation still runs on the CPU, including
the other projections and subsequent recurrent network.

The declared borrowed area is 1,536 words. Its original 6,144 bytes are
kept as a classical snapshot. The guest also reserves 196,608 bytes for
the maximum eight-position terminal buffer and 9,216 bytes for tile
digests. A six-position result contains 147,456 bytes before hexadecimal
serialization. Each full input packet occupies 12,693,600 bytes. There
is no claim of exclusive state custody. The endpoint is a causal sequence
of supplied observations, distinct from autoregressive decoding.

The three-bin design returned arithmetic error 1 on the first live packet.
The 16 KiB return check had passed before the controller raised. The
private packet's BF16 exponent fields reached 4 for the weights and at
most 129 for the inputs. The corresponding product scale can be at most
4 + 129 − 268 = −135 for that coefficient. The design stopped at −96.
This establishes an unsupported range. The diagnostic does not identify
the first offending instruction. The failure record is a manual transcription
of the journal, ticket and packet diagnostics. There was no emitted tensor.

The replacement emulates the scalar backend with binary32 products,
ordered binary64 additions, one final binary32 cast and gradual underflow.
It retains the original inputs, controls and exact-word criteria. The
13-boot synthetic preflight passed, with one full-width synthetic live
call and narrower controls. The offline C test additionally checks the
same 4,096-word host array after each of 48 successes and refusals under
undefined-behavior instrumentation. Neither can establish Qwen parity.

### Recovering the interrupted observation

CatCAS acknowledged `neo-catcas-g-ieee` at 15:45:44 UTC on 15 December,
invocation `be8b0db7ea384e0184f3c49433d94e63`. The previous boot's journal
records loss of the Tailscale relay at 15:47:38 and DNS timeouts.
The job completed at 15:49:37. A power-key event at 18:47:59 preceded
an orderly shutdown and a new boot at 18:48:49. The journal and the
original job's cgroup record show no OOM. These observations do not
establish the underlying network failure. The comparison below uses
the recovered files. The disconnected job was never dispatched twice.

The original worker and guest agreed on all 73,728 final activation
words and both convolution hashes. Both live QKV digests disagreed.
Only two of 12 final hidden vectors matched. Five exactness predicates
failed across live, reseed and repair. The original negative result
remains in `neo-guarded-ieee-20261215.json`. The independent witness
parsed all twelve archived binary packets, checked their identities and
repeated each guest call. All twelve receipts matched. An outer-product
reference with a rolling history and separately expressed SiLU reproduced
all 33 productive stage digests and eleven terminal tensors. It uses the
same prescribed scalar arithmetic. Refusal returned no tensor.

### Changing the comparator

The continuous-input branch consumes four IMRoPE coordinates per position.
The automatic builder supplies one position per input in this path. Also,
a reshape view used by the QKV tap has backing storage whose lifetime
must extend through readback. The opt-in worker now supplies `(t,t,t,0)`,
retains the view and its backing chain, and checks the current QKV bytes
and the previous three input rows in the actual native convolution window.
See `G/coordinate_build.py` and `src/llama-batch.cpp` in the pinned source.
These changes were made together. This experiment cannot assign the earlier
error to either change separately. No deployed runtime was patched.

Both previously exposed panels were repeated under a new registration.
All packet hashes and guest receipt hashes matched the independent replay.
The injected graph omits the native block-zero QKV, convolution and SiLU
operations. Each worker read 1,537,627,008 bytes in 23,464 archive reads.
The 66 injected positions were sealed before the native worker processed
six reset probes and 12 comparator positions. Direct native comparisons
to the arithmetic reference covered every FP32 word at each live stage.

| Intervention | Observed effect with the revised worker |
|---|---|
| Change the initial dirty-tape seed | Both live sequences and their hidden outputs were unchanged. |
| Remove prior convolution rows | Position one matched. The next five hidden vectors changed on each panel. The terminal difference counts were 30,648 and 30,650. |
| Flip the first sign in channel 7 without checking | Four terminal words and all six hidden vectors changed on the first panel. |
| Check and repair that sign flip | One 64-channel tile was recomputed from source. All six outputs matched. There were no false repairs. |
| Disable the write, convolution or SiLU | Each intervention changed all six final hidden vectors. |
| Refuse the damaged row | Error 2, no activation, full tape restored. |

The storage guard compares digests across a fault window. It cannot catch
an error present before the first digest. It pays for an intact snapshot
and recomputation. Each arm used one guest for the full sequence, with
restoration between tiles. The channel count 6,144 in the coordinate
ledger describes tensor width only. It gives no evidence of useful fanout.

| Job | Boots | Service seconds | Peak cgroup bytes | Swap / OOM |
|---|---:|---:|---:|---:|
| Original IEEE comparison | 15 | 232.476 | 1,869,537,280 | 0 / 0 |
| Independent packet replay | 13 | 131.658 | 379,633,664 | 0 / 0 |
| Explicit coordinates and protected taps | 15 | 260.164 | 2,796,478,464 | 0 / 0 |

The revised twelve arms used 152,323,200 input bytes and 129.949 seconds
including guest launch, computation, restoration and return. Three registry
calls account for the remaining boots. Some services ran concurrently.
Component times are inclusive and cannot be added to estimate wall time.

## 5. An eight-position causal intervention

Seeds 167407 and 167408 each generated nine new observations. For each
seed trajectory A used the first eight. B replaced only observation four
with the ninth. Four guest calls per pair evaluated A, B, A with another
tape seed, and A with a sign fault and repair. In the crossed tests the
worker kept **every** host observation fixed to one trajectory and used
the entire guest output sequence of the other. The crossed outputs are
interventions. They have no native-equivalence target.

The following table marks positions where the two vectors differed,
using exact per-position hashes. Both pairs produced these same masks.

| Contrast | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Continuous input A versus B | = | = | = | Δ | = | = | = | = |
| QKV | = | = | = | Δ | = | = | = | = |
| Causal convolution | = | = | = | Δ | Δ | Δ | Δ | = |
| SiLU supplied to the continuation | = | = | = | Δ | Δ | Δ | Δ | = |
| Final hidden A versus B | = | = | = | Δ | Δ | Δ | Δ | Δ |
| Final hidden on A, swapping only the guest signal | = | = | = | Δ | Δ | Δ | Δ | Δ |
| Final hidden on B, swapping only the guest signal | = | = | = | Δ | Δ | Δ | Δ | Δ |

At position eight the four-tap convolution reads only positions five
through eight. Its output and the current input to the continuation
are identical across the pair. The crossed hidden outputs still differ.
When the worker instead clears state and evaluates the last observation
and last activation as singletons, the outputs coincide on both pairs.
Thus the **history of the guest signal affects the downstream CPU
state** even after the signal itself has converged. The experiment
does not identify the particular later layer or state variable.

All 56 predicates passed. The four ordinary trajectories each matched
the independent arithmetic and native CPU over 8 × 6,144 × 3 stage
words, 589,824 FP32 words in total. All 32 ordinary final hidden vectors
matched native. Alternate seeds and repaired arms gave 32 further exact
matches. The two deliberate sign faults each triggered one repair.
The six unfaulted arms triggered none. The 100 injected positions include
the crossed arms and singleton controls. Their predictions were sealed
before 32 native positions and six reset probes. The separate guest
reboots for independent replay in section 4 apply to the six-position
study. Here the independent arithmetic ran in the comparison service.

Eight guest packets totaled 101,581,568 bytes. The encoded receipts
totaled 3,150,080 bytes. One arm returned 196,608 activation bytes
before hexadecimal encoding. All 11 boots including three registries
restored 16,384 bytes each. The eight calls occupied 179.847 seconds
within a 416.921-second job. Peak cgroup memory was 1,875,533,824
bytes, minimum available memory 30,422,777,856 bytes. No swap or OOM
occurred. The concurrent blinded trial precludes a timing comparison.

### Independent source reconstruction

A separate verification after the outcome used only the registered seeds,
intervention schedule, camera and lossless archive to compute all eight
expected packets and canonical JSON responses. It processed the original
results and stored input packets only after constructing all predictions.
This version uses explicit BF16 ties-to-even tests, batched cumulative
sums, lag-indexed convolution and a different expression for SiLU. It
shares the sensor, archive decoder and specified approximation with the
first implementation. Every input byte, 24 stage digests and all eight
canonical receipt hashes matched. This includes the terminal bytes, tape
digests and expected repair counts. The verification took 57.032 seconds,
peaked at 174,784,512 bytes and ran no guest or model worker. It checks
what should have been returned. Only the original run measures execution
and downstream behavior.

## 6. Shared J-space

The V15 reference had 197 and 202 correct signs out of 256 for the two
MiniLM encoders, versus 247 for a donor ridge and 256 for the raw sensor.
Those numbers motivate the stronger controls. They do not establish a
neural advantage.

### Common frame and receivers

`G/JSPACE.md` froze the seven tests, including all comparisons, before
the panels were generated. A 16D object has eight signed properties and
eight nuisance coordinates. Fixed independent linear cameras feed
continuous embeddings into the networks. The sender uses the block-four
Qwen hidden state. It subtracts the calibration mean, projects onto
32 principal components, rescales and rotates into the shared frame J.
All three original rotation digests matched on the 512 calibration
objects. The original centroid is the mean of the three aligned views.
Receiver D was aligned to it by orthogonal Procrustes without refitting
the frame. All receivers for a given panel received identical message
bytes. Each subject contributed 32 binary64 values, or 256 bytes.

| ID | Frozen receiver | Blocks | Width | Max absolute error against FP64 | Relative singular-value tail after 16 |
|---|---|---:|---:|---:|---:|
| B | all-MiniLM-L6-v2 | 6 | 384 | 2.54e−6 | 4.08e−8 |
| C | multi-qa-MiniLM-L6-cos-v1 | 6 | 384 | 2.74e−6 | 4.32e−8 |
| D | all-mpnet-base-v2 | 12 | 768 | 1.04e−6 | 5.87e−8 |

MPNet includes learned relative position bias. The FP64 check used four
two-position rows each for B and C and two for D. These are small
conformance checks. Both numerical paths use the same model weights.
The affine map from a constant-augmented J vector to each receiver
camera was fit by ridge regression. A rank-16 factorization is natural
for this particular 16D source. The small discarded singular-value norm
is a diagnostic. Direct dense sign agreement is a separate gate.

### Custody and readout

The position issue prompted a pre-panel amendment at `f2ea1aa`.
Before generating any hidden inputs, explicit singleton coordinates
`(0,0,0,0)` reproduced 2,949,120 of 2,949,120 historical FP32 words from
576 reset observations at blocks 1, 4, 8, 12 and 18. Calibration was
committed at `e2e7e97` and this conformance result at `cd96c13`.
The registered study implementation and MPNet code remained unchanged.
Both sender files were committed at `f1ed6c7` before either query set was
delivered. The Qwen sender had no queries. Each receiver verified that
its ordinary packet store was masked by a separate store and that it
could not open the Qwen archive, source inputs, sender outputs or sender
traces. The procedural separation and Git history do not constitute
independent custody by a second laboratory.

The shift panel varies signed attribute magnitudes uniformly over
0.1–1.9 with Gaussian nuisances. The replication uses scaled Gaussian
attributes with uniform nuisances. Both normalize each object and
randomize subject order. In each of 64 disjoint pairs, both subjects
share one signed axis question and one signed sum or difference of
two other axes. The correct answer is the sign of the object's dot
product with the query. These are linear questions about synthetic
objects. No natural-language question or answer is sent.

For each model and object, let h(q) be the final hidden vector at the
query slot given the reconstructed object and a physical query q.
The score is wᵀ[h(q) − h(−q)] / 2. One ridge vector w per receiver was
fit on the 512 calibration objects using single axes only. The readout
has no intercept or axis-specific parameters. This is supervised
calibration. A calibrated donor ridge and a direct raw-camera ridge
measure how easily linear methods can solve the task.

### Decision rule

Each receiver on each panel must beat chance separately on the two
question types and beat five controls pooled over both types. These are
a zero message, a norm-preserving rotation, a within-pair subject swap,
crossed question scores and an object-to-query attention cut in every
block. Swapped and crossed scores are exact permutations of the live
scores. A separate late-entry arm cuts attention for the first four
blocks only. The dense, late-entry and classical comparisons are
diagnostics outside the primary family.

Each exact zero receives half credit. Average over each subject pair
before inference. Each primary margin must reach eight percentage
points and its one-sided paired sign-exchange p-value must pass Holm
correction at 0.05 over all 42 comparisons. The exact null calculation
assumes independent sign exchange of the pair differences under the
null. Intervals are pointwise 95% percentile intervals from 20,000
bootstrap draws of 64 pairs with replacement. All 42 must pass.
`G/outcome_audit.py`, committed before opening, independently counts
the sign tail via subset weights, regenerates labels from the axes
and checks integer credits, bounds and all adjusted decisions.

### Blinded results

Both isolated receiver records were committed at `9fdfda7`. The transport
witness was committed at `427fd4d`. Only then were the random seeds for
both panels released and the correct signs computed. The opening, every
contrast and the two negative decisions were published together at
`3e61b14`. The full result file is `neo-guarded-j-20261215-report.json`.
Each row below covers 256 decisions on 128 subjects. The two question
columns have 128 decisions each. No live or classical score was tied.

| Panel | Method | Correct | Accuracy % | Paired 95% interval % | Single % | Two axes % |
|---|---|---:|---:|---:|---:|---:|
| Shift | B | 171 | 66.8 | 60.5–72.7 | 74.2 | 59.4 |
| Shift | C | 161 | 62.9 | 56.6–69.1 | 67.2 | 58.6 |
| Shift | D | 143 | 55.9 | 49.2–62.1 | 54.7 | 57.0 |
| Shift | Donor ridge | 200 | 78.1 | 72.7–83.6 | 77.3 | 78.9 |
| Shift | Raw camera | 256 | 100.0 | 100.0–100.0 | 100.0 | 100.0 |
| Replication | B | 151 | 59.0 | 53.1–64.8 | 67.2 | 50.8 |
| Replication | C | 165 | 64.5 | 58.6–70.3 | 68.8 | 60.2 |
| Replication | D | 145 | 56.6 | 50.8–62.5 | 57.8 | 55.5 |
| Replication | Donor ridge | 203 | 79.3 | 74.6–84.0 | 78.9 | 79.7 |
| Replication | Raw camera | 256 | 100.0 | 100.0–100.0 | 100.0 | 100.0 |

**All 42 primary comparisons.** Entries are live minus comparator in
percentage points. The first two columns compare against 50%. The
remaining five use the matched control. A check mark means both gates
passed on unrounded data. Twenty-five gaps reached eight points. Only
13 passed the Holm threshold and all 13 also cleared the effect floor.

| Panel | ID | Single | Two axes | Null | Rotated | Swap | Crossed | Severed | Passed |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Shift | B | 24.2 ✓ | 9.4 | 13.3 ✓ | 6.2 | 14.1 ✓ | 21.9 ✓ | 15.6 ✓ | 5/7 |
| Shift | C | 17.2 ✓ | 8.6 | 7.8 | 9.0 | 8.6 | 13.3 | 13.3 | 1/7 |
| Shift | D | 4.7 | 7.0 | 4.7 | 3.1 | 3.1 | 12.5 | 3.9 | 0/7 |
| Replication | B | 17.2 ✓ | 0.8 | 5.5 | 1.6 | 8.6 | 10.9 | 10.9 | 1/7 |
| Replication | C | 18.8 ✓ | 10.2 | 9.4 ✓ | 13.7 ✓ | 16.4 ✓ | 20.3 ✓ | 18.8 ✓ | 6/7 |
| Replication | D | 7.8 | 5.5 | 3.9 | 7.8 | 5.5 | 10.9 | 1.6 | 0/7 |

The replicated result for B and C is limited to single axes against
chance. For B, adjusted p was 0.0000165 on shift and 0.00779 on replication.
For C it was 0.00350 and 0.000713. Neither encoder beat all five matched
controls in both panels. C on replication came closest, but its
two-axis improvement of 10.16 points had adjusted p = 0.280. The
pointwise intervals on overall accuracy are a different estimand.

**Control accuracy.** All numbers are counts out of 256. Dense uses the
full affine map. Late permits object-to-query attention only after block
four. Zeroing the message leaves the fitted affine intercept in place.

| Panel | ID | Live | Null | Rotated | Swap | Crossed | Severed | Late | Dense |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Shift | B | 171 | 137 | 155 | 135 | 115 | 131 | 133 | 171 |
| Shift | C | 161 | 141 | 138 | 139 | 127 | 127 | 121 | 161 |
| Shift | D | 143 | 131 | 135 | 135 | 111 | 133 | 129 | 144 |
| Replication | B | 151 | 137 | 147 | 129 | 123 | 123 | 123 | 151 |
| Replication | C | 165 | 141 | 130 | 123 | 113 | 117 | 119 | 165 |
| Replication | D | 145 | 135 | 125 | 131 | 117 | 141 | 143 | 148 |

The best receiver trailed the donor ridge by 11.33 points on shift
and 14.84 on replication. The corresponding descriptive paired
intervals for receiver minus donor were −18.0 to −4.7 and −20.3 to
−9.4 points. These are post-selection descriptions. The raw-camera
result shows the task is linearly accessible under the chosen encoding.
Perfect observed accuracy gives a degenerate empirical bootstrap interval.
It cannot imply zero population error. The evidence does not support
a neural advantage or general-purpose communication.

### Precision, faults and computational cost

The sender used an integer factored projection for the common message.
Both tape seeds yielded identical messages, while disabling the projection
produced zeros. Maximum coordinate error against the floating calculation
was 4.21e−8 on shift and 2.88e−8 on replication. At each receiver, both
seeded rank-16 projections agreed. OP55 compared FP32 rows at zero word
distance, once clean and once with a low bit flipped at a varying coordinate.
The live path consumed the clean selected tensor. Recovery was checked
against its bytes. This guard checks redundant computations that share
the same approximation. The dense path supplies a different reference.

| Panel | ID | Max absolute error | Relative L2 error | Dense sign changes / 256 | Clean rollbacks / 128 | Fault repairs / 128 |
|---|---|---:|---:|---:|---:|---:|
| Shift | B | 1.58e−8 | 1.03e−7 | 0 | 0 | 128 |
| Shift | C | 1.81e−8 | 1.06e−7 | 0 | 0 | 128 |
| Shift | D | 2.92e−8 | 1.07e−7 | 11 | 0 | 128 |
| Replication | B | 1.69e−8 | 1.03e−7 | 0 | 0 | 128 |
| Replication | C | 1.86e−8 | 1.04e−7 | 0 | 0 | 128 |
| Replication | D | 3.10e−8 | 1.09e−7 | 5 | 0 | 128 |

**MPNet failed decision parity on both panels.** The largest absolute
change in its scalar readout was 0.03338 and 0.03529 respectively.
Relative to dense, six correct decisions became wrong and five wrong
ones became correct on shift. The corresponding counts were four and
one on replication. Aggregate accuracy hides this turnover. Neither
the small matrix tail nor an exact rollback guarantees identical neural
decisions. The data do not isolate factorization, quantization, FP32
rounding or amplification inside the network. A useful follow-up would
vary these one at a time on public calibration objects and measure the
first divergent layer before freezing another blind panel.

The independent transport witness checked all 576 programs, 5,376 rows,
36,268,032 logical packet bytes and 21,276,996 serialized trace bytes.
This includes 480 projection and 96 guard programs. Eight registry calls
bring the role total to 584 boots. All returned the expected 16 KiB tape
digest. The witness starts from the recorded sender integer operands.
It checks both sets of receiver inputs, checkpoint selection, reconstructed
bytes for the six encoder paths per model and the donor control. It cannot
recreate the upstream Qwen hidden states or certify neural execution
independently. J transport uses multiple guest calls. The single-guest
branch in sections 4 and 5 is a separate experiment.

| CatCAS service | Boots | Seconds | Peak cgroup bytes | Minimum available bytes |
|---|---:|---:|---:|---:|
| Calibration | 0 | 410.082 | 682,758,144 | 31,255,900,160 |
| Explicit singleton proof | 0 | 163.709 | 1,693,274,112 | 31,392,944,128 |
| Shift sender | 50 | 149.500 | 1,662,713,856 | 30,156,963,840 |
| Replication sender | 50 | 134.257 | 1,659,994,112 | 29,841,891,328 |
| Shift receiver | 242 | 1,281.995 | 478,154,752 | 31,119,392,768 |
| Replication receiver | 242 | 1,281.457 | 478,257,152 | 31,143,591,936 |
| Packet witness | 0 | 19.343 | 177,418,240 | 32,878,616,576 |

Swap and OOM counters were zero for every service above. The four
roles and witness used 2,866.551 summed service seconds. The two
senders overlapped and the receivers ran concurrently. Packet and trace
totals count logical traffic, including repetitions. They are separate
from disk occupancy, peak RAM and the size of the message on the channel.
These measurements include restoration and redundancy and provide no
controlled speedup or memory comparison.

## 7. Reproducibility

From the Neo3000 root, set `BRIDGE` to the pinned Lab knowability_bridge
directory. Use an empty managed disk payload for `TMPDIR` and one BLAS
thread. These checks invoke neither a VM nor a trained model.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
H=tools/qwen35-small-probe/qtape/holo
G="$H/guarded"
python3 -B "$G/verify.py"
python3 -B "$H/v15/verify_all.py"
python3 -B "$G/chain_audit.py" --coordinates
python3 -B "$G/pulse_audit.py"
python3 -B "$G/final_audit.py"
for d in "$G" "$H/v15" "$H/jspace" "$H"
do
    python3 -B -m unittest discover -s "$d"
done
python3 -B "$G/check_words.py"
python3 -B "$G/check_chain.py" "$BRIDGE/v11_modular_core"
python3 -IB "$G/chain_build.py" "$BRIDGE" "$TMPDIR/guest"
python3 -IB "$G/worker_build.py" "$TMPDIR/worker"
python3 -IB "$G/coordinate_build.py" "$TMPDIR/coordinates"
python3 -IB "$G/position_taps_build.py" "$TMPDIR/taps"
```

The offline suite covers 114 tests across the four directories. The arithmetic
check compared 320,000 individual results and 512 BF16 dot products.
Isolated rebuilds matched the chain image, the original worker, the explicit
coordinate worker and the five-layer capture worker byte for byte.
The worker builds require the pinned static libraries identified by
`G/worker_build.json`. See also `G/chain_build.json`, `G/coordinate_build.json`
and `G/position_taps_build.json`. The aggregate check needs Git history
through the opening and the complete ledger. It verifies both rejections
as well as the later results. Running `chain_audit.py` without
`--coordinates` intentionally exits with status 1 and lists the original
five failed predicates. The read-only audit never issues new trials.
A digest is a custody and identity check. Public receipt verification
cannot independently reconstruct withheld raw packets. Those stay on CatCAS.

| Artifact in lab/ | SHA-256 |
|---|---|
| neo-guarded-port-20261215.json | `2143e21b8f5c0edbe906f4a18f17f9baec2f890e4830736aba2265e5e8ed43b2` |
| neo-guarded-beta-20261215-predictions.json | `d46d34398fdc4a9fe5444ebb8d408b786263e4829a888c8860384c8bed588619` |
| neo-guarded-beta-20261215.json | `fb4334fd7116a7172c43f840fadea6bfc16d60444cdacd5657a6d2edd651a3ef` |
| neo-guarded-chain-20261215.json | `b84b8730bd86d3d4c08198052a1fee0782bef01c80427029f871b3dd61256593` |
| neo-guarded-ieee-20261215.json | `f0dd44afef7c04d4d1eec29fb45d47181799764b3f97e7803d3ae44b99e41099` |
| neo-guarded-ieee-20261215-predictions.json | `f7aee81add4b033009b532099332185cc0b4dc28122785e73bc9b955a6ffff1d` |
| neo-guarded-ieee-20261215-replay.json | `3acfd50bf0a370ce0cd3ae7a43261d74a18c657e414122e86deea91d29678795` |
| neo-guarded-coordinates-20261215.json | `8390ab8fe90a55efab2aa3d09187590a5dc4f96b7b7e180709f7cc5029413b81` |
| neo-guarded-coordinates-20261215-predictions.json | `3e80a8fcfa18fe8e051ed028afc9851e841c5483e895cce59f375ca8316802cf` |
| neo-guarded-pulse-20261215.json | `ad2faeee342532cbde1b36a9ace13cc28cf5e63aa1adcea6a6bf53b36bc33558` |
| neo-guarded-pulse-20261215-predictions.json | `b405e632b6bc1991a3e6dbaaf43a820949f59e2c1954a8dee7560ce10a703d50` |
| neo-guarded-pulse-20261215-witness.json | `a002020a4a939070108188395c31217c004381a6ea8519f8dcecf25cd9b195b3` |
| neo-guarded-j-20261215-calibration.json | `395b18e6a1295a83805655f658e6ebcfff6a0275efb13269bb83b9ea3b700600` |
| neo-guarded-j-20261215-positions.json | `3bbe69f451e3ecd329083fc3fedae0f2b1d6e91fb19661e887a206eb06689608` |
| neo-guarded-j-20261215-shift-sender.json | `cf9e52a18c0f8068e2132acb119629a82bd8678f55e8a5e185783df9843877e5` |
| neo-guarded-j-20261215-replica-sender.json | `56388104b6539e07a4d8a7fa92f88adb406e8b913a1c8747b2ab6f3247ba4003` |
| neo-guarded-j-20261215-shift-receiver.json | `5c7ddfc760c7dcbce7755a374acd753acada03b7e40bd117fd47dbf0772ed19b` |
| neo-guarded-j-20261215-replica-receiver.json | `1e0626b53139d82a4690ff338bf9fca6e76595f1e37f90a8751b6923f8ac5e6b` |
| neo-guarded-j-20261215-witness.json | `1e5e70c94974f8645ee95f8aeabd623b99382afa86b1c4146065ecf66452c9c7` |
| neo-guarded-j-20261215-opening.json | `51cbe96439abe3aecc2cc94e93cb365ce66979c82cd470b24fee66c45a0b14a1` |
| neo-guarded-j-20261215-report.json | `e757dd81c33c2085a0a7c7967f4e21f4a1e24499d0ffa59d6411b41b432a4ecf` |

The Lab board records for the original work are `NEO-20261215153129`,
`NEO-20261215154526`, `NEO-20261215160258` and `NEO-20261215161756`.
The recovery and revised comparator are recorded in `NEO-20261215185510`
and `NEO-20261215185918`. See `NEO-20261215191506` for the reciprocal
interventions and `NEO-20261215192916` for the blinded negative result.

## 8. Why MPNet changed 16 signs

**15 December 2026 · CatCAS · retrospective, matched intervention.**
The 11 disagreements on Shift and five on Replica in Section 6 stand.
The diagnosis was registered in `1617d26` and executed before training a
replacement. Files in Sections 8–10 live in
`tools/qwen35-small-probe/qtape/holo/receiver/` unless a path is given.

### What moved

MPNet received two continuous positions. The decision used opposite
versions of the second input. With the object held fixed, write the two
final query states as $h_+$ and $h_-$. The score was

$$
s = w^T f, \qquad f = (h_+ - h_-)/2 .
$$

The old code already converted both hidden vectors to double precision
**before subtraction**. The problem is the size of the retained signal
relative to errors accumulated while producing those states. For signed
changes in the feature the exact relation is $\Delta s = w^T \Delta f$,
so $|\Delta s| \leq \lVert w\rVert_2 \lVert\Delta f\rVert_2$.
The bound held on all measured rows. It is an upper bound, with no
assumption that errors point along the readout.

| Among historical flips | Shift | Replica |
|---|---:|---:|
| Rows | 11 | 5 |
| Median dense query norm | 1.977506 | 1.977516 |
| Median dense half-difference norm | 0.00013841 | 0.00012842 |
| Median norm of live minus dense half-difference | 0.000002043 | 0.000002048 |
| Maximum absolute score change, historical FP32 | 0.0217934 | 0.0209024 |
| Maximum absolute score change, FP64 reference | 1.7692e-8 | 1.9738e-8 |
| Smallest absolute FP64 endpoint margin | 0.0041789 | 0.0009932 |

The fitted MPNet slope norm was 125,086.14. The two MiniLM slope norms
were 1.66 and 1.96. Their output scales differ, so this cross-network
comparison is descriptive. Within MPNet the typical residual feature
was only about 0.007% of the query norm. Tiny differences in the object
first reached the query in attention block one.

### Counterfactuals

The first 16 public calibration rows yielded one FP32 disagreement and
none in double. Next came every historical disagreement and 16 distinct
same-panel, same-query-type controls matched by absolute dense margin.
The replay verified the original input digests and reproduced both FP32
endpoint scores exactly on the selected rows. The controls had zero
endpoint sign changes in both precisions. This selected sample estimates
neither a new error rate nor task accuracy.

| Arithmetic on the 16 historical disagreements | Remaining disagreements |
|---|---:|
| Original FP32 pipeline | 16 |
| Original through block 11, last block in double | 4 |
| Original through block 8, last four in double | 0 |
| Original through block 4, last eight in double | 0 |
| Double throughout from the same FP32 input bytes | 0 |
| Double throughout, final states cast back to FP32 before scoring | 0 |

The double reference retained the original FP32 weights, changed
accumulator precision and used an equivalent erfc expression for GELU.
An independently written head-by-head forward agreed to within 1e-15
for the two orientations of the first item per endpoint and group.
These interventions locate sensitivity in the network computation.
They cannot identify a unique instruction, kernel or rounding mode.
The final four blocks suffice in this sample. Precision requirements
on new inputs remain open.

We also changed one projection step at a time, retaining the original
eight-row scale groups. Dense to rank-16 floating factors changed nine
signs. Rounding operands changed another six, rounding the intermediate
changed eleven and rounding the final projection changed eight.
These are **transitions**. Reversals explain why they sum to 34 on
16 examples. The two double endpoints agreed with each other but
disagreed with the old dense answer on nine rows and the old live
answer on seven. Neither old path supplies ground truth.

The complete per-case paths are reproducible with `trace_audit.py`.
The sealed receipt is `lab/neo-jtrace-20261215.json`, SHA-256
`e4e9bdb97b5d2743913b9d20e9828660b049e75d528b224c0e90a8b8f8a3f708`.
The replay took 216.94 s, peaked at 458,207,232 cgroup bytes and
launched zero guests. See Lab card `NEO-20261215203653`.

## 9. A receiver that answers after reconstruction

### Experimental change

The new decoder produces one 16-dimensional object estimate from
one 32-dimensional message. It receives no query. The source camera
maps a unit vector to 1,024 real inputs. The lossless HOLO archive
supplies Qwen3.5-0.8B BF16 on CatCAS CPU. The sender stops at the
fourth residual before normalization or vocabulary projection.
For the captured residual $h$, frozen mean $\mu$, principal axes $U$
and scaled Procrustes map $R$, the dense message is
$j=(h-\mu)UR$. OP57 evaluates the two products using the earlier
fixed-point representation and two rounding stages. The centering
result is rounded once to FP32 before both paths. The Qwen weights,
observation map, axes, radius and alignment were held fixed.

The shortened graph initially omitted an output index dependency.
The backend stopped before a public row returned. The repaired graph
gathers the requested singleton row. All 576 historical fourth-block
vectors matched bitwise, as did both late reset sentinels. On 9,216
fresh public objects the maximum coordinate discrepancy of the host
integer projection from dense was 4.677e-8 or less. Development used
the simulated arithmetic. The prospective run requires byte equality
with real guest emissions.

The original comparator retains its 512-anchor ridge. The stronger
comparator is an affine ridge trained on 8,192 new messages and selected
by 16-coordinate MSE on 1,024 validation objects. Both it and the new
receiver have the same targets, training rows and validation rows.

The candidate adds a learned correction to the second comparator.
Let $z$ be the centered message transformed by the inverse square root
of its training covariance, and $r=\max(0.25,\lVert z\rVert_2/\sqrt{32})$.
Two networks receive $z$ and two receive $(z/r,\log r)$. Each has
two hidden layers of width 80 with SiLU nonlinearities and 16 linear
outputs. With the training residual scales $D$ and the selected
ridge $L$, the rule is

$$
\hat x(j)=L(j)+\frac D4\sum_{k=1}^{4}g_k(z_k).
$$

Removing that term exactly recovers the data-matched baseline. The
optimizer used FP64 Adam with batches of 256. The selected mean-loss
penalty was 0.001 and the selected checkpoint was epoch 64. A question
$q$ is scored only later, by the sign of $q^T\hat x$. The calibrated
MLP ensemble is a supervised decoder specific to this frame.

| Development only, 1,024 objects | Single-axis accuracy | 16D MSE | Mean cosine |
|---|---:|---:|---:|
| Original ridge | 78.93% | 0.039524 | 0.60586 |
| Matched ridge | 81.91% | 0.035272 | 0.68529 |
| Matched ridge plus residual | 85.45% | 0.026032 | 0.75620 |

### Separation of roles and statistical design

The model and its validation path were committed at `782318b`.
The study code, two key commitments and decision rule were locked at
`4c9c5ae618053d7f75261311e87c47483be224fd` before drawing either
panel. The custodian remained on the workstation. The source job
received only continuous objects. The shuffled messages contained
256 bytes per object. The receiver used a separate packet store with
the model directory, source inputs, sender record, packet trace and
dense references masked. It reconstructed all three arms before the
custodian generated any questions. The same lab controlled custody
and analysis. This is a procedural blind with auditable ordering.

Each panel contains 512 fresh objects. One has independent random
signs and bounded magnitudes with Gaussian nuisance. The other uses
unequal Gaussian signal scales and uniform nuisance. Each object
gets eight single-axis questions, eight signed two-axis combinations
and eight random directions over the signal coordinates. A further
eight directions include all nuisance coordinates and form a separate
stress test. Questions share the same object and each group of eight
objects shares one quantization scale. Therefore each panel has
**64 independent source groups** for the registered comparison,
irrespective of the number of decisions.

The primary estimator averages the 24 signal questions per object
with half credit for ties. After reversing the permutation, bootstrap
whole groups in pairs across arms for 30,000 draws. Intervals are
pointwise 95% percentile intervals. The one-sided conditional test
counts all sign exchanges of group sums by exact integer convolution
and assumes sign symmetry under the exchangeable null. Holm adjustment
covers two contrasts in each of two panels. All four must improve by
at least one percentage point with lower interval endpoint above
zero and adjusted p below 0.05. Lower 16D MSE in both panels, the
control thresholds, exact transport and zero dense decision changes
across all questions and all three readouts are separate gates.

## 10. Blind reconstruction results

**The locked decoder passed all six gates on both panels.** It
answered 21,270 of 24,576 primary questions correctly. The matched
ridge answered 20,427 and the historical ridge answered 19,681.
The residual term added 843 correct answers on balance, a gain
of 3.43 percentage points over the same trained linear component.
The primary comparison is paired within each panel. The pooled count
is descriptive. None of the three arms had a primary tie.

| Primary result | Shift, 12,288 questions | Replica, 12,288 questions |
|---|---:|---:|
| Historical ridge | 10,066 · 81.92% | 9,615 · 78.25% |
| Matched ridge | 10,384 · 84.51% | 10,043 · 81.73% |
| Residual receiver | **10,840 · 88.22%** | **10,430 · 84.88%** |
| Receiver 95% group interval | 87.50–88.93% | 84.18–85.59% |
| Zero message | 50.62% | 49.95% |
| Cyclic coordinate shift | 50.94% | 49.39% |
| Wrong subject | 49.81% | 49.24% |

| Panel and baseline | Gain, percentage points | Paired 95% interval | Holm p | Wins / losses | Groups up / down / tied |
|---|---:|---:|---:|---:|---:|
| Shift, matched | +3.71 | +3.12 to +4.31 | 1.88e-16 | 813 / 357 | 60 / 3 / 1 |
| Replica, matched | +3.15 | +2.56 to +3.74 | 5.81e-15 | 850 / 463 | 57 / 4 / 3 |
| Shift, historical | +6.30 | +5.45 to +7.15 | 3.69e-18 | 1,229 / 455 | 63 / 1 / 0 |
| Replica, historical | +6.63 | +5.71 to +7.54 | 1.33e-17 | 1,419 / 604 | 59 / 4 / 1 |

Wins count a correct residual answer paired with a baseline miss.
Losses count the reverse. The nonlinear term helped on both panels
but changed some correct linear answers into errors. The stronger
matched baseline itself recovered 746 answers over the original map.
The matched comparison isolates the gain beyond the extra calibration.

### Which information survived

Each family contains 4,096 decisions per panel. The last question
family includes nuisance coordinates and is outside the primary score.
These are descriptive breakdowns, with no family-specific claims of
statistical significance.

| Panel and decoder | One axis | Two axes | Random 8D | Random 16D | 16D MSE | Mean cosine |
|---|---:|---:|---:|---:|---:|---:|
| Shift, historical | 84.84% | 80.22% | 80.69% | 76.22% | 0.033215 | 0.7130 |
| Shift, matched | 87.52% | 82.18% | 83.81% | 78.56% | 0.029694 | 0.7694 |
| Shift, residual | **91.16%** | **85.96%** | **87.52%** | **81.54%** | **0.019754** | **0.8281** |
| Replica, historical | 78.66% | 78.83% | 77.25% | 74.58% | 0.036505 | 0.6725 |
| Replica, matched | 82.10% | 82.06% | 81.03% | 77.32% | 0.031292 | 0.7536 |
| Replica, residual | **85.25%** | **84.69%** | **84.69%** | **79.81%** | **0.022420** | **0.8016** |

The average squared error across all 16 coordinates fell 33.48% on
Shift and 28.35% on Replica relative to matched ridge. The full-space
question results and cosines show that significant reconstruction
error remains. The 1,024 new objects were distinct and shared no
exact rows with 10,048 earlier public and exposed examples.

### Precision, restoration and cost

* Both tape seeds, the training arithmetic and the guest agreed on
  every emitted message byte. Disabling the input produced 1,024 zero
  messages. Maximum absolute deviation from dense J was 4.055e-8
  or less. The Q26 approximation remains a numerical approximation.
* OP55 passed all 1,024 clean rows without rollback. A separate pass
  toggled a low bit in one FP32 carrier per row. All 1,024 faults
  rolled back to their clean checkpoints. Reassembled FP64 messages
  and all three decoded outputs were byte-identical to the clean pass.
  The checkpoint is redundant protection. This tests a defined fault
  model with a trusted clean copy.
* Independent Python-integer replay checked 384 OP57 programs with
  3,072 rows and 128 OP55 programs with 2,048 rows. It bound physical
  packet bytes, integer operands, intermediate and final states and
  every row and packet return to the original tape digest. A second
  decoder using BLAS and a tanh identity agreed with the main live
  residual predictions to within 2.23e-16.
* There were **zero sign changes in 32,768 candidate projections** when
  the dense projection replaced the guest projection. Both linear
  controls also preserved all signs. The largest candidate score
  perturbation was 1.649e-7 or less. The smallest absolute candidate
  score was 3.341e-6 or more. These comparisons share objects and use
  the same upstream Qwen state. They establish parity on these decisions.
* The isolated CPU services had an 8 GiB cap, 6 GiB high watermark
  and zero swap. Peak cgroup memory across the five jobs was
  1,785,761,792 bytes and the lowest sampled available host memory was
  31,302,217,728 bytes. No OOM or high-watermark events occurred.
  There was no server, GPU workload, tokenization or vocabulary head.

| CatCAS job | Elapsed seconds | Peak cgroup bytes | Guest boots |
|---|---:|---:|---:|
| Public data capture and conformance | 355.06 | 1,785,761,792 | 0 |
| Fit, validation and reload | 61.04 | 44,298,240 | 0 |
| Blind sender | 223.49 | 1,681,190,912 | 386 |
| Isolated receiver | 49.26 | 107,552,768 | 130 |
| Independent replay | 23.42 | 182,546,432 | 0 |

The five jobs total 712.26 s including 296.17 s for the three blind
jobs. Count the two public jobs once. The separate diagnostic and
aborted engineering launch are excluded and accounted above and in
`PROTOCOL.md`. Totals exclude build, transfer, local scoring and
service setup. The 516 guest starts include four registry checks.
The verified data-plane packets and traces occupied 66,633,728 and
5,018,882 bytes respectively. Guest tape cells closed after each
program. Guest allocators exited, host receipts were retained and
Qwen state was cleared per row. There was no persistent guest across
all objects, no restoration claim for model or host allocator state and
no test of computational savings. The neural layers ran on the CPU.
The guest implemented the projection and protected handoff.

### What the experiment establishes

A fixed 32D Qwen message carries continuous information that the
supervised nonlinear receiver recovered more accurately than either
tested linear readout. The controls show dependence on the correct
subject and coordinate system. The receiver had no access to the
questions when it produced those estimates.

The experiment changes the receiver, training distribution and task
interface relative to Section 6. It does not repair the earlier MPNet
transfer result. No second pretrained language model had to understand
this message. The sender uses a known linear synthetic camera with
an FP32 output. A raw-camera decoder could exploit that map directly. We cannot
infer that Qwen adds information, that latent language has emerged,
or that other models share a general coordinate system.

A decisive next test would freeze these decoder parameters and use an
independently aligned donor. Compare that donor on new objects with
raw-camera, unaligned, orthogonally scrambled and matched direct
baselines. Charge alignment and every repeated projection explicitly.

### Replay and custody

The Git sequence below binds each layer of evidence before the next
one. The HMAC keys are now public, so both panels are spent.

| Commit | Frozen evidence in Neo3000 |
|---|---|
| `782318b` | Public data and parameter receipts |
| `4c9c5ae` | Receiver, endpoints, code, commitments and thresholds |
| `6012119` | All sender messages before permutation and relay |
| `d64c1fe` | All receiver predictions before dense verification |
| `5e56325` | Independent witness and dense vectors before key opening |
| `63f3da9` | Key opening, scored report and independent tests |

Run from the assigned Neo3000 checkout with Python and NumPy.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
r=tools/qwen35-small-probe/qtape/holo/receiver
python3 -B "$r/trace_audit.py"
python3 -B "$r/score.py"
python3 -B -m unittest discover -s "$r"
```

The public score replay verifies the frozen code, regenerated objects,
permutations and questions, predictions, dependencies, group tests and
report. A second scalar implementation uses accurate summation for
every signed projection and an integer generating function for every
exact tail. These are independent calculations within the same lab.
Raw HOLO weights, fitted matrices and original private packet bodies
remain on CatCAS. Replaying their physical computation requires that
environment. The local evidence alone supports a scoring audit.

The complete scored record is `lab/neo-jobject-20261215.json`, SHA-256
`ecde4da3c56b32d1068bee506a7f7cce6a44bbe32b9925f54e04f42c8f1972a8`.
Its locks identify every role. The detailed protocol, including the
failed initial engineering launch, is in `receiver/PROTOCOL.md`.

## 11. Frozen receiver with a different donor

**15 December 2026 · CatCAS · neo-jdonor-20261215.** In Section 10
the receiver was trained on Qwen messages. This experiment replaces
the sender with all-mpnet-base-v2. The receiver has no access to the
new sender's hidden states, labels, alignment coefficients, panel
assignments or questions. It consumes the same 32 real numbers per
observation as before. The signal consists of continuous vectors
throughout, with no tokenization, pooling, vocabulary projection or
generation.

### What was frozen

The starting source revision was `e9ea2a39d30b905d349d2512d60618e89c0b3a3f`.
The fitted archive SHA-256 was
`158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1`.
This binds 43,952 scalar entries, including both linear maps, whitening,
scales, biases and all four nonlinear branches. The code and original
prediction function are committed in `receiver/decoder.py` and
`receiver/trial.py` under `tools/qwen35-small-probe/qtape/holo/`.
The new experiment adds opt-in modules beside those files. The
original experiment and its receipts are unchanged.

MPNet did not contribute to the original three-view J centroid.
Its pretrained weights were already in the lab and were held fixed.
It appeared as a *receiver* in Section 6. Here it supplies an object
state from its fourth block. There is one attention position, so each
attention softmax reduces to weight one. The encoder reads its own
768-coordinate FP32 camera signal. It uses FP64 accumulation and the
frozen FP32 weights. This removes the need to subtract two almost
identical query states.

### Independent alignment

The protocol was registered at `5829fcf`. CatCAS processed 2,048
new public unit vectors through both observation maps. The Qwen
reference used the same lossless BF16 archive, four-block prefix,
centering, PCA, scaled rotation and host integer projection as Section
10. Its 16 historical check rows and two late sentinels matched exactly.
MPNet's two independent double implementations agreed to 3.22e-15
on the public check rows. The largest difference versus the historical
float32 implementation was 2.28e-6 or less.

Let $H$ be the centered MPNet states and $Y$ the centered reference
messages on the public observations. Let $B$ contain the leading 32
orthonormal principal axes of $H$, with the largest absolute loading
of each axis made positive. For $Z=HB$ compute

$$
Z^T Y = U\Sigma V^T, \qquad R=UV^T, \qquad
g=\lVert Y\rVert_F/\lVert Z\rVert_F .
$$

The new sender transmits the approximation to
$\bar j + g(h-\bar h)BR$. The rotation minimizes squared error for
the fixed positive gain, by maximizing $\operatorname{tr}(R^T Z^T Y)$.
The gain matches RMS radius and was 10.5678644. The maximum deviation
of $RR^T$ from identity was 1.78e-15 or less. The relative gap to the
optimal trace was below 4.64e-16. No receiver parameter participates
in this fit. Paired public objects are **required**. This experiment
does not establish spontaneous alignment or learning without pairs.

The primary map was saved before computing the separate controls.
The alignment process had neither the fitted receiver archive nor its
training data mounted for reading. Both sender jobs were denied those
same files. Only the supervised direct comparator was fit to the
16 known public coordinates. It is a diagnostic probe and supplies
no input to the receiver.

### Design and possible failure modes

The two fresh key commitments, exact alignment receipt, scoring code
and blind controllers were frozen at `19c1afeec7442b2f9df6cf8576b352df2ff140fc`.
The task distributions and question families are the ones defined
in Section 9. Each panel contributes 512 objects in 64 scale groups.
The 24 signal questions per object are primary. Eight additional
questions per object include the nuisance coordinates.

| Comparison | Interpretation |
|---|---|
| Unrotated PCA | Same MPNet axes and gain without the learned orientation |
| Wrong pairing | Same alignment rule with target rows shifted by 127 at calibration |
| Rotated coordinates | Cyclic shift of seven coordinates after transfer |
| Zero message | What the decoder can supply from its fixed parameters alone |
| Wrong subject | Prediction moved by one complete eight-object group |
| Qwen | Original sender on the same objects, using host integer arithmetic |
| Frozen linear | Remove the four residual corrections on the MPNet message |
| Supervised direct | Ordinary least squares on the same 32 MPNet scores with the same 2,048 calibration examples |
| Aligned raw camera | Bypass MPNet and align its 16-dimensional camera subspace to J |
| Camera inverse | Apply the known observation matrix pseudoinverse to its FP32 outputs |

The primary rule requires at least 70% correct and a lower 95% bound
above 60% in each panel, with at least ten percentage points advantage
and lower MSE against each of the first five controls. All ten paired
contrasts must have positive interval lower bounds and one-sided Holm
p below 0.05. Exact sign exchanges condition on the magnitudes of
eight-object group differences under the symmetry null. Percentile
intervals resample those same groups together across conditions 30,000
times. They are pointwise, conditional on this calibration, donor,
receiver and test distribution.

The Qwen comparison has a separate three-point noninferiority margin
on each panel. The last four rows form eight additional comparisons.
For superiority over each alternative we require gains above one point
on both panels, positive interval lower limits and Holm p below 0.05
within that second family. None can rescue a failed primary test.

### Execution and blinding

The sender jobs ran in separately capped CPU services on CatCAS,
with the same 1,024 continuous objects and different input matrices.
The blind input SHA-256 was
`7a318d51eb2b5d5749ba7f93eff10f339c3ee741141e19669cf36bfa38e61096`.
The MPNet process had the Qwen model directory and the comparison
coefficients masked. The Qwen process had the MPNet checkpoint and
the entire new mapping masked. Neither had the frozen receiver.
The original Qwen sender is a paired reference here, using the
host implementation of the previously verified Q26 projection.
It supplied no test-time data to MPNet.

The MPNet sender used the guest OP57 bank to project the centered
768-coordinate states to 32 principal coordinates and then 32 J
coordinates. The host added back the public J mean. Both tape seeds
agreed exactly with the integer simulation. The disabled patch
emitted all zeros before adding the public mean. Maximum absolute
error relative to dense J was 3.636e-8 or less. The zero-message
accuracy control feeds zeros to the receiver, with no mean added.

After the two sender receipts were committed at `29e2e98`, the
custodian jointly shuffled both panels and released only the
262,144-byte J matrix to the primary decoder. The receiver job
used a fresh packet store. It denied access to 14 paths including
the inputs, hidden states, both donors, training set, direct and
alignment maps, reference messages, packets and sender receipts.
A separate preflight verified the masks and fitted package identity.
No one-time keys, labels or questions were passed to CatCAS.

The unchanged OP55 and receiver function committed its predictions
at `041c38e`. After this lock a separate CatCAS job reconstructed
the permutation from unique messages, replayed packets with Python
integers, checked the PCA eigen-equations and Procrustes polar factor,
and applied a second decoder implementation using BLAS and tanh.
It also produced the comparator and dense vectors. Those vectors
were committed at `2c6174d33e8fc94948e71f41ac38f98a69a5d4d3`
before key disclosure. Only then did the custodian generate the
questions. The score and opening were committed at `7d768a2`.
Both panels are now spent. The blind separates jobs and artifacts
under one researcher's control. It has no external custodian.

## 12. Transfer results and limits

**The registered transfer test passed. Qwen noninferiority and all
four superiority claims failed.** The same frozen receiver answered
20,007 of 24,576 primary questions correctly from MPNet messages.
Both panels passed every control contrast and the continuous-error
requirement. All 1,024 objects were distinct from each other, the
2,048 alignment rows and 11,072 earlier public and exposed objects.

| Path | Shift | Replica | Pooled |
|---|---:|---:|---:|
| **MPNet → J → frozen receiver** | **82.60%** | **80.22%** | **81.41%** |
| Unrotated PCA | 51.49% | 49.41% | 50.45% |
| Wrong public pairing | 50.64% | 50.37% | 50.51% |
| Rotated J | 49.19% | 47.36% | 48.27% |
| Zero J | 49.71% | 49.05% | 49.38% |
| Wrong object | 49.92% | 50.14% | 50.03% |
| Qwen → J → same receiver | 87.56% | 85.58% | 86.57% |
| MPNet → J → frozen linear branch | 82.79% | 80.62% | 81.70% |
| MPNet → J → original 512-anchor ridge | 81.51% | 78.89% | 80.20% |
| MPNet PCA → separate public linear probe | 99.23% | 98.54% | 98.89% |
| Raw camera → J → same receiver | 91.82% | 90.27% | 91.04% |
| Analytical raw-camera inverse | 100.00% | 100.00% | 100.00% |

The frozen nonlinear receiver scored 10,150/12,288 on Shift
(95% group interval 81.72–83.50%) and 9,857/12,288 on Replica
(79.08–81.28%). No primary decision tied. Each registered comparison
against a damaged or unaligned input favored the aligned receiver in
all 64 groups on each panel. Each one-sided exact tail was
$2^{-64}$ and the largest Holm-adjusted p was $5.422\times10^{-19}$
or less. The alternative is conditional on the pairing geometry.
This small tail does not quantify support for general communication.

| Aligned receiver minus comparator, percentage points | Shift, paired 95% interval | Replica, paired 95% interval |
|---|---:|---:|
| Unrotated PCA | +31.11 [29.69, 32.57] | +30.80 [29.31, 32.27] |
| Wrong public pairing | +31.96 [30.27, 33.68] | +29.84 [28.31, 31.36] |
| Rotated coordinates | +33.41 [31.84, 35.03] | +32.86 [30.92, 34.77] |
| Zero message | +32.89 [31.34, 34.48] | +31.17 [29.13, 33.08] |
| Wrong object | +32.68 [31.17, 34.24] | +30.08 [28.24, 31.89] |
| Qwen | −4.96 [−6.01, −3.87] | −5.36 [−6.68, −4.09] |
| Frozen linear branch | −0.19 [−0.80, +0.42] | −0.40 [−1.05, +0.24] |
| Separate supervised probe | −16.63 [−17.50, −15.73] | −18.33 [−19.43, −17.28] |
| Aligned raw camera | −9.22 [−10.10, −8.34] | −10.05 [−11.06, −9.07] |
| Analytical inverse | −17.40 [−18.28, −16.50] | −19.78 [−20.92, −18.72] |

The two Qwen comparison intervals lie wholly below the registered
−3-point boundary. Removing the nonlinear correction saved 72 primary
errors on balance. Both paired intervals for that contrast include
zero. Its effect on squared error goes the other way. Keeping the
correction reduced 16D MSE from 0.040045 to 0.031636 on Shift and
from 0.041360 to 0.032873 on Replica. Minimizing vector error and
classifying projected signs are different objectives.

| Frozen receiver on MPNet | One axis | Two axes | Random signal | Random full | Cosine |
|---|---:|---:|---:|---:|---:|
| Shift | 85.86% | 80.08% | 81.86% | 77.49% | 0.7416 |
| Replica | 81.47% | 79.57% | 79.61% | 76.61% | 0.7290 |

### Numerical and physical evidence

The original parameter archive retained its exact SHA-256 before
and after decoding. Its arrays were read-only in memory, and the
witness independently checked every stored array hash. The largest
absolute error against the second decoder implementation was below
2.23e-16. The maximum diagnostic error across the separate alignment
checks was below 4e-15. The separate direct probe satisfied its
training normal equations to below 2.90e-15 after division by the
number of examples.

All 32,768 MPNet decisions from the nonlinear receiver agreed with
the corresponding dense projection, including the full-space stress
directions. Maximum score deviation was below 6.75e-8 and the
smallest absolute live score exceeded 7.93e-6. Both linear paths
also had zero sign changes. The older opposite-query MPNet failure
remains recorded in Section 8.

* OP57 used 384 programs and 3,072 rows, including the second tape
  seed and disabled patch. OP55 used 128 programs and 2,048 rows,
  including 1,024 clean and 1,024 deliberately damaged rows. All
  injections rolled back. No clean row rolled back.
* The witness bound and checked 50,905,088 packet bytes and 5,018,882
  trace bytes. All 512 program returns and 5,120 row closures agreed
  with the original tape digests. Four additional registry boots
  brought the total to 516. Each guest terminated after its program.
  Protected recovery used a redundant clean checkpoint. The host
  retained the messages and evidence. This measures integrity and
  signal dependence within a bounded experiment.
* The encoder and decoder ran on the CPU. The guest evaluated the
  primary projection and guarded its delivery. MPNet observations
  were independent singletons. Qwen reset per observation. Model
  processes closed, and the host kept the fitted artifacts. No
  resident model, GPU, or end-to-end tape execution is claimed.

| CatCAS service | Seconds | Peak cgroup bytes | Guest boots |
|---|---:|---:|---:|
| Public alignment and controls | 221.98 | 1,695,494,144 | 0 |
| MPNet sender and projection | 206.24 | 458,727,424 | 386 |
| Qwen reference | 128.86 | 1,681,895,424 | 0 |
| Protected receiver | 49.52 | 102,195,200 | 130 |
| Packet replay and comparator outputs | 22.62 | 192,053,248 | 0 |

Summed job durations were 629.20 s. The sender jobs overlapped.
The individual memory peaks do not represent a simultaneous host
peak. Minimum sampled memory available on CatCAS was 31,173,111,808
bytes. No cgroup high watermark, OOM or swap event occurred. The
service durations omit local custody, scoring, transfer and setup.
There is no claim of an efficiency gain.

## 13. Where the lost accuracy went

The direct MPNet probe scored 98.89% on native PCA scores. Could
quantization have destroyed the information needed to do this from
the transmitted messages? We tested that possibility **after opening**
the results, with no further fitting. This is a diagnostic on the same
objects. It does not replace the frozen receiver's blind score.

The probe $W,b$ was already sealed before either panel was drawn.
The known alignment has invertible linear part $gR$. For the actual
received J bytes the diagnostic used

$$
\tilde z=(j-\bar j)R^T/g, \qquad \tilde y=\tilde z W+b .
$$

A separate CatCAS process read the shuffled, OP55-verified J byte
stream and the pre-existing maps. Both models, inputs, hidden states,
reference messages, previous predictions and receiver weights were
masked. There were no new guest boots or neural forwards. The
diagnostic service measured 0.0413 s and 20,267,008 peak cgroup
bytes. The stored vectors preceded local scoring.

| Diagnostic | Shift | Replica |
|---|---:|---:|
| Direct probe on native MPNet scores | 12,193/12,288 | 12,109/12,288 |
| Same probe from received J bytes | 12,193/12,288 | 12,109/12,288 |
| Largest output-vector L2 difference | 2.49e-7 or less | 1.71e-7 or less |
| Smallest absolute native margin | 2.00e-5 or more | 8.35e-6 or more |
| Strict sign certificates | 16,384/16,384 | 16,384/16,384 |

For each recorded native vector $y$, recovered vector $\tilde y$ and
question $q$, a second local calculation verified the strict inequality

$$
(q^T y)^2 > (q^Tq)\,((\tilde y-y)^T(\tilde y-y)).
$$

Cauchy–Schwarz then forces $q^T y$ and $q^T\tilde y$ to have the same
sign. Each recorded binary64 value is a dyadic rational. By scaling
the two output vectors to a common positive integer denominator and
the query to its own denominator, the comparison can be evaluated
using only arbitrary-precision integers. This succeeded for all
32,768 instances. The guarantee covers the recorded arrays under
exact dot products. It does not certify every possible vector, the
accuracy of the neural layers or lossless transport of every coordinate.

**The delivered J values retained enough information for 24,302
correct primary answers.** The frozen Qwen receiver recovered 20,007
from those same values. The observed gap therefore depends on the
readout and its calibration. The probe had supervised MPNet-specific
examples. Its 98.89% is a measure of recoverable signal under that
extra supervision. It gives no credit to the frozen receiver.

There is a deeper limitation in the task. The synthetic camera is
linear and full row rank before rounding. Its known inverse got every
primary sign right. Even an aligned raw-camera path using the original
frozen receiver outscored both neural senders. These data establish
conditional transfer across a new camera and pretrained encoder with
paired public alignment. They cannot establish that the encoder adds
value, that networks share a native language or that latent reasoning
crosses models.

A stronger next experiment would keep the receiver frozen and ask
for a contextual transformation of two observations. Hold one input
identical across counterfactuals while changing the other. Require
comparison against a raw two-input decoder and an equally supervised
shallow nonlinear baseline. Use disjoint combinations at test time.
That would test learned composition beyond recovering the camera input.

### Reproduction

The experiment protocol is in
`tools/qwen35-small-probe/qtape/holo/receiver/DONOR.md`.
Run these commands from the Neo3000 checkout.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
r=tools/qwen35-small-probe/qtape/holo/receiver
python3 -B "$r/cross_score.py"
python3 -B "$r/cross_inverse.py" verify
python3 -B -m unittest discover -s "$r"
```

The offline checks reconstruct the source and questions from the
public opening, verify the Git locks and source identities, and
recompute paired and per-family results. A separate scalar scorer
and integer generating function verify the decisions and exact
sign-exchange tails. The private physical replay requires the
original CatCAS files. The published hashes bind those artifacts
without distributing the weights or raw packets.

| Evidence in Neo3000 | SHA-256 |
|---|---|
| `lab/neo-jdonor-20261215-alignment.json` | `b99071e557b1edcc1da76c5b20f08642449e310ecb1a1db352804e61cd0fc8e4` |
| `lab/neo-jdonor-20261215-witness.json` | `2d070da925277e70db5d7c6d96e475130eb52bae0ebfe6a809f4c692408e3fdf` |
| `lab/neo-jdonor-20261215-opening.json` | `9c7b431673d5acc25a3cd7bf835c18186a9135012c5e4bd8794909a6bedc32b2` |
| `lab/neo-jdonor-20261215.json` | `ab78826b891fd6d920299163df72d5b7a5ac5afac547a1661a977642e5e4c697` |
| `lab/neo-jdonor-20261215-inverse.json` | `b1e09b59bfc3637a573d326e11ac6ec844a7167aac68a4c4a317be7f0f4b9f59` |

The blind result is frozen at `7d768a2`. The additional diagnostic
was specified at `6e4c553` and committed with the integer check at
`f082671`.
