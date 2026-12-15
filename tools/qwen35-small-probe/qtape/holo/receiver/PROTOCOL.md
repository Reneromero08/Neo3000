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

## Confirmatory trial · neo-jobject-20261215

The locked weights receipt is
`dc932b303ced226eab00365faada8a7932bbff413764f1f6cbbbf4199f03ada5`.
Compare the learned residual addition to the very same skip map with
the correction removed, and to the original 512-anchor map. The fitted
receiver is a smaller supervised network specifically trained to invert
the frozen message. It does not use any MPNet, text or token path.
No retraining, exclusions, alternate checkpoint or outcome-based retry.

### Blinding and interventions

1. Commit all source including the scorer and these two independent
   SHA-256 commitments before drawing any hidden data.
   * Shift `830d4a0ce3811fa2c34f1309e6e2912816f380f005d3bf575d2a579985c69aff`
   * Replica `b2a0beb2b2fcd86807654373fe2d322894dd5b559b3875f88f43c0e1eb86d2d7`
2. Use HMAC-separated streams for observations, order and later queries.
   Keep both 256-bit keys offline from CatCAS. Draw 512 new unit objects
   per distribution, following the two earlier generator laws. Shift
   uses signed uniform magnitudes from 0.10 to 1.90 and Gaussian nuisance
   SD 0.5. Replica uses Gaussian signals scaled from 0.7 to 1.4 and
   uniform nuisances from -0.75 to +0.75. Verify zero exact overlap with
   both previously opened panels and both public sets. No historical
   test object or decision is in the optimizer.
3. Give the sender only the 16D vectors. Require 16 public reference
   vectors and both reset sentinels to agree exactly. Execute OP57 in
   groups of eight with the frozen Qwen basis and orthogonal alignment.
   Require live, second seed and simulated training arithmetic to agree
   bytewise, disabled carriers to emit all zeros, all messages to be
   distinct and max dense deviation below 2e-5. Commit both panels
   together before relaying a single file of shuffled 32D vectors.
4. Isolate receiver from all fresh inputs, sender packets, sender receipt,
   native dense data and model directory. Give it a fresh packet store.
   OP55 transmits the FP64 bits losslessly as four integer-valued FP32
   words per coordinate. Run a clean pass and one deterministic
   single-bit fault per object under another seed. Require zero clean
   rollbacks, all faults rolled back, exact restored message bytes and
   identical predictions. All three methods decode the same actual
   selected messages. Keep the residual output on a seven-coordinate
   cyclic rotation and on all zeros. Predict vectors before any question.
5. Commit those outputs. Independently replay every private integer
   packet with unbounded Python integers and check input, factors,
   scaling, ordering, checkpoints, all outputs and tape returns. Compare
   an alternative BLAS/tanh evaluation with the production decoder on
   both transmitted and dense J to absolute tolerance 1e-11. Seal that
   receipt and the dense predictions before opening the keys. No file
   containing queries, labels or keys enters a CatCAS job. The custodian
   and researcher are in the same lab. Git locks establish sequence
   within this repository, without third-party time attestation.

### Endpoints

Draw eight signed axes in random order, eight signed neighboring
pair sums or differences on this random cycle and eight independent
isotropic directions in the signal subspace per object. This balanced
set of 24 forms the primary accuracy. A further eight full-16D
isotropic directions are a prespecified secondary stress test.
Use the sign of the physical dot product. Award half credit for zero
predictions. A zero ground-truth margin invalidates the trial. Report
all four families, paired wins and losses, continuous errors, cosine
and all dense versus tape sign disagreements.

The primary sampling unit is the original eight-row projection group
sharing one fixed-point scale. Unshuffle before inference statistics.
For each panel and each baseline, compute paired mean differences,
30,000 paired group bootstrap draws for pointwise 95% percentile
intervals and exact one-sided group sign-exchange tails via the
integer half-credit lattice. The latter test assumes independent
exchangeable group differences under the sharp null. Apply Holm
adjustment across the four comparisons at family level 0.05.

Require all four differences at least +1 percentage point, lower
pointwise limits above zero and Holm-adjusted p below 0.05. Require
lower 16D MSE than both baselines in both panels. Require primary
residual accuracy above 60% and each disabled, wrong-coordinate and
wrong-object control below 60% in both panels. The wrong-object control
rotates decoded rows by eight in original order. Require zero dense
sign changes on all 32 directions for each of the three readouts
and all transport, provenance and memory checks. Report every failed
gate even if accuracy rises. Control and subfamily summaries are
descriptive. All claims are conditional on these weights, synthetic
generators, cameras and 32-coordinate frame. No model-to-model language
or efficiency claim follows.
