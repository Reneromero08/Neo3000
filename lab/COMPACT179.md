# NEO 179 · Precision per byte on the V16 dirty tape

16 December 2026 · CatCAS · [protocol](../tools/qwen35-small-probe/qtape/holo/compact179/PROTOCOL.md) · [scores and paired intervals](neo-infinity-compact-179-results.json) · [reader hashes](neo-infinity-compact-179-fit.json)

**Use refined for the tested prediction task and exact for fidelity.**
The 4,312-byte supervised reader saved 95.48% of the original numerical
storage and gained 798 correct decisions. It passes both preregistered
quality tests on both panels. At that same budget, pure imitation lost
308 decisions. Lossless compression reached 58,624 bytes. Neither
candidate is deployed.

## Blind results

Lower Brier is better. Each panel has 32,768 answers. The last three
columns pool 65,536 answers and compare changes against the teacher.

| Reader | Bytes | Two strokes | Three strokes | Correct | Sign flips | Changed forecasts |
|---|---:|---:|---:|---:|---:|---:|
| teacher | 95,328 | 0.176731 | 0.175549 | 48,479 | 0 | 0 |
| exact | 58,624 | 0.176731 | 0.175549 | 48,479 | 0 | 0 |
| all32 | 47,712 | 0.176728 | 0.175549 | 48,479 | 0 | 1 |
| all16 | 23,904 | 0.176775 | 0.175725 | 48,472 | 171 | 744 |
| medium | 12,376 | 0.176280 | 0.175871 | 48,490 | 2,101 | 9,884 |
| affine | 4,312 | 0.183776 | 0.185068 | 47,254 | 10,089 | 65,536 |
| double | 4,312 | 0.183258 | 0.183775 | 47,561 | 7,752 | 29,394 |
| half | 4,312 | 0.178489 | 0.177968 | 48,171 | 3,582 | 15,553 |
| refined | 4,312 | 0.169579 | 0.170091 | 49,277 | 8,496 | 30,769 |
| single | 4,312 | 0.179925 | 0.179573 | 48,096 | 4,993 | 20,838 |
| byte | 4,300 | 0.177074 | 0.177371 | 48,367 | 3,772 | 16,479 |

### Primary paired differences

Candidate minus teacher. Percentile intervals resample 64 whole scenes
30,000 times within each panel. A candidate must pass all four comparisons
at an upper one-sided .025 cutoff each, allocating .05 across the two
candidates. These are approximate marginal intervals. They do not bound
all possible inputs. The other nine arms are references or diagnostics.

| Candidate | Strokes | Δ Brier [95% interval] | Δ error in percentage points [95% interval] |
|---|---:|---:|---:|
| Refined | 2 | −.007152 [−.010293, −.003963] | −1.303 [−1.984, −.607] |
| Refined | 3 | −.005458 [−.008502, −.002315] | −1.132 [−1.724, −.540] |
| Half | 2 | +.001758 [+.000349, +.003208] | +.473 [+.189, +.763] |
| Half | 3 | +.002418 [+.000934, +.003834] | +.467 [+.128, +.787] |

Refined flipped 8,496 decisions, correcting 4,647 and breaking 3,849.
Even the FP32 full dictionary changed a confidence bin once. Agreement
on all signs alone would have missed that change. These are two synthetic
image distributions and eight fixed question banks. No language, general
transfer or indefinite reuse claim follows.

**Next control.** Hold the 1,024 old training rows and optimizer budget
fixed. Vary the mixture between teacher and true cue, and fit affine and
full kernel controls with equal access to supervision. Compare on a new
draw. The present contrast confounds training distribution, supervision
and iteration count. It cannot isolate the cause of the improvement.

## Question and scope

Can a J-only readout preserve [178](JONLY178.md) kernel forecasts on a
4,312-byte budget? That budget is the cost of 32 × 16 affine coefficients,
16 intercepts, one blend and ten confidence values in binary64. A reader
receives its own serialized state, unit J32 and the output of the shared
frozen receiver on J. There are no raw cues, paid reports, orientation
changes, answer indices, tokens or language generation in the read task.
Each cue has 48 sign and 16 sign-agreement questions. The 128 independent
scenes each contain eight cues. Results are paired within scene.

## What compression means here

The full teacher has 248 rows of 32 normalized key coordinates and 16 dual
coefficients, plus 12 doubles. Its kernel is exp(−2 max(0, 2 − 2 u·k)).
The original pre-normalization keys lie on dyadic grids. For each row,
scale by a power of two until the largest magnitude is in [2²⁵, 2²⁶).
All scaled values in this dictionary are integers. Store 27-bit two’s
complement coordinates in row order, low bit first, without padding.
The scale cancels in normalization. Keep all coefficients and settings
unchanged. That costs 26,784 + 31,744 + 96 = **58,624 bytes**, saving
36,704 bytes. Verify all recovered binary64 entries by byte comparison.
This identity depends on this dictionary and numerical implementation.
It gives no lower bound on further compression.

For smaller stores, fit exp(u·K − 4)V with learned keys K, without assuming
unit keys. Divide each residual by the original teacher vector norm.
Solve for V by ridge regression at each key update, then optimize K using
the envelope gradient. The fit uses 2,296 spent examples. Another 512
spent examples measure agreement. The byte variant uses separate FP16
row scales, refits V after rounding K, and stores signed bytes. The refined
student uses old cue labels alongside teacher directions and is a different
estimator. The original blending and confidence rules remain fixed.
Arithmetic after unpacking stays binary64. Reader bytes exclude code,
transport, host expansion, Qwen, projection and the shared receiver.
All readers coexist in the experiment. File savings do not measure RAM.

## Decision policy

[Study 176](DECISIONS176.md) already enumerates sensor purchases under a
known four-orientation law and optimizes expected Brier gain. Arithmetic
with its own purchases scored .068926 and with J purchases .070400 there.
Those scores use different information and cannot be compared with 179.
The reader in 179 estimates answers. It never selects a measurement.

For an unknown sensor law, a practical challenger is a numeric
[Vowpal Wabbit contextual bandit](https://vowpalwabbit.org/docs/vowpal_wabbit/python/latest/tutorials/python_Contextual_bandits_and_Vowpal_Wabbit.html).
Use J and uncertainty as context, one legal sensor bundle per action,
and held-out Brier plus the same purchase cost as loss. Log action
probabilities with exploration on training scenes, freeze the policy,
then compare with the exact planner and uniform purchases on fresh scenes.
[Laya](https://github.com/NandhaKishorM/laya) has a
[text decision interface](https://huggingface.co/convaiinnovations/laya)
for predefined alternatives. Its tokenizer would change the experiment.
Neither package was installed or used in scoring.

## Custody, controls and limits

The original Neo checkout contains code ed65c30, historical fit 9c3447d,
random draw commitments 5444f54 and sealed J 91d1764. The separate CPU
encoder ran the four-block HOLO Qwen3.5-0.8B path for 1,024 observations
plus eight anchor checks. Maximum J disagreement with dense projection
was 5.183e-8. The reader unit had no network or access to the cue packet.
Opening keys remained on the coordinator. This separation depends on
audited code and the trusted operator. It does not prevent a malicious
coordinator from reading local keys early.

The guest carried four compact readers (half, refined, byte, double)
in one installation boot. All arms received J through V16. The exact
58,624-byte asset and other controls stayed on the host. CPU callbacks
ran the numerical calculations after retrieving guest replies. This
tests restoration and transport. It does not establish a computational
advantage over ordinary storage or operation without a host copy.

All six reduced fits reached the preregistered iteration limits.
The fit is reproducible under the recorded numerical stack, with no
claim of global optimality. AGS Delegate routed four exploration,
four work and four review sessions through OpenCode Go DeepSeek
V4.1 Flash. They received excerpts only. A concern about byte padding
was checked by explicitly flattening the bit array and testing a second
scalar decoder. Historical teacher inputs are SHA-256 pinned. We added
finite and forecast-range checks. The review did not run CatCAS.

### Verification and cost

Prediction commit 6bca3ce precedes opening 9c1ee69. All 128 journal
seals matched. No new normalized J duplicated a historical row. Each of
272 five-epoch loans and all 17 outer owners verified on replay. A second
implementation independently reconstructed 720,896 probabilities and
22 panel scores. Five wire corruptions and 1,408 one-step probability
edits were detected. In 128 checks, replacing seven lanes left the first
unaffected. A separate bootstrap calculation reproduced both decisions.

The first supplemental exporter check demanded cross-machine byte equality
of coordinates and failed. The same-host teacher and exact outputs match
byte for byte on each machine. Across machines the maximum absolute gap
was 1.102e−14 for exact and 7.167e−15 for refined, both under the original
1e−10 cross-machine replay limit. Forecasts matched exactly in both cases.
The revised supplemental test checks each guarantee separately. The
protocol, inputs, forecasts, scoring and acceptance rules stayed fixed.

Scientific services took 93.37 s and 85.35 s internally, peaking at
1,680,957,440 and 92,360,704 bytes. Zero swap, high-memory events or
OOMs. The 37 boots include 20 compatibility checks. Serial traffic was
11,786,304 and 2,187,696 bytes across both directions. HOLO streamed
1,537,627,008 bytes. The combined reader callbacks took 1.292 s.
This excludes pilot, offline fitting, transfer setup and replay.
The eight committed evidence files total 7,780,869 bytes.

## Offline replay and export

Use the original checkout and history, NumPy 2.3.5, SciPy 1.16.3 and
single-threaded BLAS. Optimizer outputs can depend on numerical libraries.
The exporter refuses a changed fit and an existing destination.
Set DEST and REFINED to distinct fresh disk-backed file paths before exporting.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd tools/qwen35-small-probe/qtape/holo/compact179
python3 -B test179.py
python3 -B score179.py
python3 -B audit/verify179.py
python3 -B audit/guard179.py
python3 -B standalone.py exact "$DEST"
python3 -B standalone.py refined "$REFINED"
python3 -B audit/artifact179.py "$DEST" "$REFINED"
~~~

SHA-256 of the exact reader is
`c61e46d07cf67089fe190753238573e2442d093641fe7ef075ade36e57b52e7a`.
Use `standalone.predict("exact", raw_bytes, J, z)` for eight J32 rows
and their eight frozen 16-coordinate outputs, both in binary64. The
loader checks the committed hash. Rebuilding from historical data is
needed for export only.

For the smaller supervised reader use `"refined"` and SHA-256
`b2b368195b05ebc8beced5b430ba74efc154928b68bd83e7ee03590dd58bccdf`.
Results digest
`95a57ad9c403bc4cfa5f213d8365d9081b38e249ce9e8c29b990bf04df67df2d`.
Shared AGS handoff NEO-20261216191247, commit 41b8d4f95.
