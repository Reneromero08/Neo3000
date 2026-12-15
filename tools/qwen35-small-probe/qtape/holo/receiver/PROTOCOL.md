# Tokenizer-free J-space receiver experiments

## MPNet discrepancy localization · neo-jtrace-20261215

This is a retrospective diagnosis with new interventions. Preserve the
original result at eb2d212 and all 16 changed signs. Do not reissue a
prior trial. No tuning or accuracy selection on either exposed panel.
Run on CatCAS CPU only under the existing isolated 8 GiB limit with 6 GiB
high watermark, no swap, no network or server. Use the same weights,
camera, linear direction, projections and opposite continuous queries.

Start with the first 16 public calibration objects, one axis per row
cycling through eight axes. Then include every sign disagreement between
dense and guarded MPNet scores from both published panels. For each case
choose the unused same-panel nonflip with the same query type nearest
in absolute dense margin, breaking ties by row number. These controls
are descriptive. Do not infer new rates from this selected sample.

Recompute the five affine paths in order with the original eight-row
scale groups. Compare the dense map, rank-16 floating factors, rounded
integer operands without intermediate rounding, first collapse rounded
and both collapses rounded. Require full live and dense input digests to
match the previously witnessed bytes. Require dense and live FP32
forward scores within 1e-8 of the sealed scores with identical signs.
Count every intermediate sign change, including cancellations. Record
per-block object and query differences, opposite-query feature sizes,
the frozen slope norm and actual score changes. No conclusion that one
rounding step uniquely caused an observed disagreement follows from a
sequential decomposition.

Keep the same FP32 object and query bytes and recompute both endpoints
with FP64 throughout the network. Check the double implementation against
the existing head-by-head reference on both orientations of the first
row of each group (maximum hidden error below 1e-8). Also round only the
last double hidden vectors back to FP32 before the original double
readout. For all historical flips keep the original FP32 computation
through block 4, 8 or 11 and complete the suffix in double precision.
Reference equality of signs after changing precision tests whether the
small input perturbation is sufficient under the higher precision
implementation. Record how many differences survive each intervention.
Do not substitute any new prediction for the historical outcomes.
The proposed numerical mechanism is cancellation of almost identical
query features amplified by a large learned readout. Report the scale
even if this hypothesis fails. No guest or Qwen forward in this audit.

## Fresh public data · neo-janchors-20261215

Build an opt-in early stop after Qwen3.5-0.8B BF16 residual block four
using the same static libraries and four explicit singleton coordinates.
Keep the archived camera, centering, basis and emission map unchanged.
Require exact FP32 byte identity with all 576 previously sealed fourth
block outputs on CatCAS, then replay two sentinels after the last row.
A failed check disqualifies the shortcut. No tokenizer or LM head.

Draw 8,192 training and 1,024 validation unit vectors with a fixed public
seed. Vary signal distributions and the energy of the nuisance subspace.
Do not reuse queries, labels or rows from any hidden experiment. Encode
with the same eight-row Q26 OP57 arithmetic on the host for training.
Require finite, unique projected messages and max coordinate error below
2e-5 versus dense. Check this host arithmetic against the actual guest
in the prospective study. Seal the public split, inputs, hidden digest,
continuous messages, resource accounting and calibration file hash.
Training and model selection may use this development split only.
Fresh blind trials and thresholds will be registered after calibration.

Engineering incident before calibration. The first launcher stopped
without returning a single public vector. GGML had no backing buffer
for the unconsumed output indices in the shortened graph. Peak
1,667,457,024 bytes and 58.593 CPU seconds. Preserve its started ticket
and the build in be7381f. Select the requested row after residual four
and use the capture role of the same study for the sealed results.

## Query-independent learning · neo-janchors-20261215-fit

Hold the original 512-anchor ridge fixed. Fit a second standardized
affine ridge from the exact 8,192 training messages and all 16 targets.
Use an unpenalized intercept and select the training-average ridge
penalty in {0, 0.00001, 0.0001, 0.001, 0.01, 0.1, 1} by lowest public
validation MSE. Zero is ordinary least squares. Keep that exact map as
the skip connection for the new receiver. The intervention is the
addition of a learned nonlinear correction. No access to a question,
answer list, held-out object or identifier in any readout.

Fit four deterministic float64 two-hidden-layer networks (80 SiLU
units per layer) to the standardized training residuals. All receive
a whitened message. Two see its coordinates directly and two see
a stabilized direction and log radius. Use fixed seeds in decoder.py,
Adam, batches of 256, a decaying learning rate and 64 epochs. Select
one common checkpoint from {4,8,16,24,32,48,64} by the lowest mean
squared error of the ensemble on all 16 coordinates of the validation
set. Average the four corrections with equal weights. Retain the full
validation path and individual errors. Check the reloaded parameters
before sealing. This is development evidence only. No blind inputs
until model selection, code, custody rules and test gates are locked.
