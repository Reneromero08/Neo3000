# Does moving from 0.8B to 2B fix the tokenizer-free tests?

16 December 2026, Arizona · [Frozen protocol](../tools/qwen35-small-probe/qtape/holo/scale/PLAN.md) · [Evidence and per-token losses](neo-scale-v1.json)

**The 2B checkpoint improved English perplexity on every passage. The
tokenizer-free comparison gave no consistent size advantage.** Changing
the input mapping reversed the ordering of the two models on digit
identity. The clearest positive signal was transfer of broad class
information across models. Exact image recovery was rare. Neither
feed-forward removal preserved any exact output. Zero whole forwards
eliminated. This diagnostic leaves the [ordinary storage counterexample](PARKING.md)
and the [whole-forward decision](WHOLE_FORWARD.md) in force.

## What was compared

The [0.8B](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/tree/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0)
and [2B](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/tree/f6d5376be1edb4d416d56da11e5397a961aca8ae)
Qwen3.5 GGUF checkpoints both ran on CatCAS CPU with 24 blocks,
BF16 weights and F16 K/V. Their residual widths were 1,024 and 2,048.
[Hashes](../tools/qwen35-small-probe/qtape/holo/scale/manifest.json)
identify the weights, inputs and scoring key. The checkpoints can differ
in training, learned features and architecture beyond width. Two
checkpoints cannot establish a scaling law.

**Main experiment.** Use 500 handwritten digits for calibration, then
300 different images for evaluation, 30 per class. Fixed signed
permutation stacks embed each centered, unit-length 64-pixel vector in
two independent orientations at each width. These preserve the input
cosines and give each row RMS 0.01875. Present each as one continuous
observation with a cleared context and four explicit position zeros.
No token IDs, tokenizer, vocabulary projection, vision encoder, answer
labels or task instructions enter this path. Each graph required bitwise
A/B/A replay with a distinct B. This is a public, off-distribution test
of digit information preserved by a particular input adapter. Earlier
public panels may overlap. There is no blind or writer-independent claim.

Readouts fit only calibration rows. Estimates pool matched observations
over two mappings. Intervals use 4,000 stratified resamples of the 300
evaluation images, preserving the two views of each image together.
They condition on anchors, orientations, models and the retrieval gallery.
They do not capture uncertainty across new mappings or model families.

## 1. Class information

A nearest-centroid classifier uses calibration-centered unit vectors and
normalized class means. A fixed linear ridge readout provides a second check.

| Representation | Centroid, map A | Centroid, map B | Ridge, A | Ridge, B |
|---|---:|---:|---:|---:|
| Pixels | 84.7% | 84.7% | 86.0% | 86.0% |
| 0.8B block 6 | 58.0% | 59.7% | 81.0% | 79.3% |
| 2B block 6 | 66.7% | 41.7% | 87.3% | 82.0% |
| 0.8B block 12 | 36.0% | 39.7% | 69.7% | 61.7% |
| 2B block 12 | 45.0% | 32.0% | 75.3% | 73.3% |
| 0.8B final | 44.0% | 41.7% | 50.7% | 48.7% |
| 2B final | 50.7% | 38.7% | 50.3% | 42.3% |

Mean final centroid accuracy was 42.83% and 44.67%. The paired gain
was **+1.83 percentage points** (95% interval −2.67 to +6.50).
Shuffled calibration labels gave 10.3–13.0% at the final state.
The larger model's 12-point spread between mappings exceeded its
mean advantage. Digit identity was easier to read early. Neither
checkpoint improved on the raw centroid at the final boundary.

## 2. How predictable was the final state?

Use linear ridge with a fixed 0.1 diagonal addition to the Gram matrix.
Inputs and final targets use calibration centering and per-row unit
normalization. Skill is one minus held-out squared error divided by
the error of always predicting the calibration mean. Zero ties the mean.

| Source | 0.8B A | 0.8B B | 2B A | 2B B |
|---|---:|---:|---:|---:|
| Pixels | −.041 | −.033 | −.054 | −.058 |
| Block 6 | −.170 | −.189 | −.148 | −.073 |
| Block 12 | −.071 | −.110 | −.141 | −.064 |
| Block 12 with shuffled target pairs | −.520 | −.587 | −.388 | −.349 |

Pooling squared errors, midpoint skill was −.091 and −.103. The
difference was −.012 (95% interval −.034 to +.011). The separate
forecast of the raw increment from block 12 to 24 cut error by 6.8–18.1%
relative to copying block 12. It lost to predicting the mean increment
on every map. A positive cosine or a win over copying can conceal this.
The result applies to the frozen predictor. It does not rule out nonlinear
forecasting.

## 3. Shared J-space geometry

Fit independent rank-16 PCA on unlabeled calibration outputs, normalize
rows and fit an orthogonal Procrustes map. For each held-out sender,
retrieve from all 300 destination images. Also apply the destination's
fixed class centroids after alignment. Use the transpose for the reverse
direction. The denominator below counts two directions and two mappings
of the same 300 images.

| Cross-size control | Exact nearest image | Destination class correct |
|---|---:|---:|
| Aligned | 10 / 1,200 (0.83%) | 306 / 1,200 (25.50%) |
| Permuted anchor pairs | 2 / 1,200 (0.17%) | 122 / 1,200 (10.17%) |
| Unaligned | 6 / 1,200 (0.50%) | 112 / 1,200 (9.33%) |

Aligned class transfer ranged from 21.3% to 28.3% across the four
comparisons. Linear centered kernel alignment was .376 and .339 across
sizes. Within each model across orientations it was .313 and .404.
Within-model exact retrieval was also weak (5/600 and 6/600).
The identical-pixel positive control retrieved 300/300 in each direction
and classified 84%. That control uses the same pixel geometry on each side.
Even an aligned match can come from common inputs. No evidence here
establishes general-purpose communication or a message unavailable
to a direct reader.

## 4. Removing actual computation

The [isolated graph](../tools/qwen35-small-probe/qtape/holo/scale/build.py)
keeps attention and its residual, then skips the post-attention norm and
FFN in exactly one block per intervention. Score the normalized final
vector against the full graph and reuse its fixed centroids. Each row
covers 300 images twice. Relative error is the mean per-image L2 change
divided by the original vector norm, shown separately by map.

| Checkpoint | Block skipped | Bit-exact vectors | Changed class | Relative error A / B |
|---|---:|---:|---:|---:|
| 0.8B | 13 | 0/600 | 209/600 | .738 / .764 |
| 0.8B | 21 | 0/600 | 89/600 | .352 / .351 |
| 2B | 13 | 0/600 | 234/600 | .877 / .830 |
| 2B | 21 | 0/600 | 128/600 | .497 / .475 |

All 2,400 comparisons changed the vector. Some aggregate accuracies barely
moved despite changed decisions. These particular omissions failed exact
reuse. Other blocks, compensating algorithms and text logits were not
tested for redundancy.

## Separate text experiment

A separate process kept the full vocabulary head. Four
[original English passages](../tools/qwen35-small-probe/qtape/holo/scale/passages.txt)
each started from a reset. Both native tokenizers emitted identical IDs,
and decoding those stored pieces matched all input bytes. Each first
token provided context only. Every later token was scored from the
preceding position with full-vocabulary natural-log softmax. Pooled
perplexity is exp(sum of losses / 323), without averaging passage scores.

| Passage | Targets | 0.8B | 2B |
|---|---:|---:|---:|
| Harbor | 84 | 28.52 | 19.77 |
| Weather | 75 | 36.74 | 26.54 |
| Dinner | 79 | 24.45 | 17.92 |
| Recipe | 85 | 17.08 | 13.35 |
| **Pooled** | **323** | **25.45** | **18.64** |

The larger model's pooled perplexity was **26.77% lower**. Total loss
fell from 1,045.504 to 944.879 nats. Bits per predicted byte fell from
.9322 to .8425 over 1,618 bytes. This is a short paired illustration,
with no corpus-level generalization or contamination guarantee. It
does not measure perplexity on continuous inputs. No token scores were
used to fit or select the main study.

## Reproduction and decision

The [worker](../tools/qwen35-small-probe/qtape/holo/scale/worker.cpp)
made 1,600 full digit evaluations, 1,200 modified evaluations and nine
repeatability calls per model. Four text prefills per model were separate.
Digit worker times were 418.5 and 1,012.7 seconds. Text times were 57.5
and 134.8 seconds. Peak whole-job cgroup charge across all four jobs
was 7,265,935,360 bytes with a 9 GiB ceiling, swap disabled and no OOM
events. These are single runs including setup and instrumentation.
The network transfer is excluded. No speed or resource win is claimed.

Acquisition revision 5bb156da636437e13c2edd39b08d3d91ffa544d3.
Scoring revision 1aa043e2dbe8577da2ee905e9ce2ab8dddb4f6dd.
CatCAS ran the statistics on both full captures. A second execution on
the local host checked every returned field with numeric tolerance 1e-7.
This is a cross-machine replay of the same analysis code. The portable
record includes per-image decisions, squared errors, retrieval indices,
token IDs, per-token losses and raw capture hashes. The large tensors
remain on CatCAS and in managed evidence storage. Portable checks
recompute derived values without regenerating the neural traces.

From the repository root, the following checks need Python and NumPy.
Set DIGITS to the matching scikit-learn digits.csv.gz for input validation.

```sh
d=tools/qwen35-small-probe/qtape/holo/scale
OPENBLAS_NUM_THREADS=1 python3 -B -W error "$d/test_scale.py"
OPENBLAS_NUM_THREADS=1 python3 -B -W error "$d/audit.py"
```

Pinned DeepSeek reviewed the design. I adopted multiple orientations,
pixel and shuffled controls, repeated FFN interventions and byte accounting.
Two later inputs outside the managed format prevented dispatcher verification
for post-run review. No replacement session was started.

**Decision.** Keep perplexity as a separate model qualification. Do not
use it as the selection rule for a continuous adapter. Require a useful
task whose unmodified reference beats a direct sensor baseline consistently
across orientations before interpreting a reconstruction failure as a
capacity limit. This study supplies no reason to reopen the closed
catalytic experiments or to continue a size sweep automatically.
