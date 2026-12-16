# NEO 178 · J-only readers at equal numerical storage

16 December 2026. One new contact after 05c200d and AGS
NEO-20261216184030. The only intervention is the readout after a common
frozen receiver. No server, tokenizer, vocabulary, refit of receiver or
post-draw model choice. Test the signed Feral rule from 177 with no
gating or temporal context. No reported sensors, orientation ambiguity
or raw-camera arm enters this endpoint. Scores are on unreflected
questions and cannot be compared directly with the paid losses in 177.

## Budget and training

Freeze numerical assets before generating either panel. All four readers
use the same 248 independent-of-test calibration pairs from Study 174.
Unit J32 keys predict the Q19 cue scaled by 2^-19. The 16-dimensional
historical cue serves as a training target. No test-time model sees a
fresh cue beyond its J. Only the upstream encoder and the local scorer
receive the raw test input.

Each deployed arm is 11,916 little-endian binary64 scalars, 95,328 bytes.
This includes 11,904 table entries, two inference settings and ten
reliabilities. Check shape, digest and actual byte count. Use full double
precision in all tables. Feral could store historical Q19 outputs more
compactly and linear ridge can collapse its entire table into 33×16
coefficients. Verify that collapse. Matching counts the deployed arrays,
not irreducible complexity, shared weights, peak allocations, diagnostics
or training cost. No padding is used. Each method processes only its own
table. They run in one service for a paired comparison.

* Feral stores 248 keys and values. Take the mean of the top three signed
  cosine neighbors with stable ties. Also run permuted values with seed
  178 at Feral's historical equal blend as a negative control.
* Linear ridge stores the same keys and 248×16 dual coefficients, using
  dot product plus bias kernel constant .1 or 1. Report the much smaller
  primal equivalent as an implementation cost control.
* Gaussian kernel ridge uses identical keys and its own 248×16 dual
  coefficients with exp(−gamma times squared unit distance). Try gamma
  .125, .5, 1, 2, 4, 8 and 16.
* Expanded ridge spends the whole budget on a 744×16 primal map.
  Use intercept, 32 linear terms, 527 quadratic terms excluding the
  redundant last square, and 184 fixed distinct cubic products. Scale
  higher degrees by a and a² for a in .5, 1, 2 and 4.

Solve regularized normal equations on the sample Gram matrix at penalties
.0001, .001, .01, .1, 1 and 10. Select settings and direction blend
(.25, .5, .75 or 1 weight on the added readout) by least mean cosine
loss on the 512 spent Study 176 cues. First minimum wins. Restore the
unchanged frozen reconstruction norm after blending. On a disjoint
512-cue iid calibration panel from spent 177, fit each arm's confidence
using 176's fixed absolute margin bins split by question type, Laplace
smoothing and .5 floor. Include the unchanged receiver by itself with
its own 80-byte calibration. Fit no parameters on the fresh draw.

## Custody and physical tests

Commit protocol and code, then fit and commit all deployed models. Draw
two independent panels with fresh secret seeds and a third owner seed.
The local steward commits seed hashes and encoder input digest, holding
openings outside Git. Each panel contains 64 scenes of eight independent
4×4 Q19 images, the first from the two-stroke law of 176, the second
from three independent strokes using the same ranges and rendering.
Require all 1,024 images distinct and disjoint from historical examples.
Do not redraw or select scenes. Each lane uses Study 176's fixed 48
sign and 16 agreement questions. Ties in signs are positive.

Encode once on CatCAS via four-block CPU HOLO Qwen3.5-0.8B with eight
reference calls, frozen 174 projection and independent replay check.
Commit J and receipt. The second service receives only J, fixed arrays
and independent owner pads. Mask the raw encoder file by systemd and
verify access denial. No labels, raw cues, encoder activations or paid
reports in the input. Same-user trusted custody, no claim of adversarial
isolation. The receiver package SHA-256 is
158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1.
Verify read-only tensors, file hashes and an independent forward witness.
No second model call. Use private networks, priority 12, idle I/O,
8 GiB maximum, 6 GiB high, 900 seconds, zero swap.

Transmit every 8×32 J scene via two V16 OP166 mode-2 loans, each four
data epochs plus one XOR check epoch. Split the exact binary64 byte
stream by lane into unsigned little-endian 16-bit words. No quantization.
Forward only the recombined guest responses to the frozen receiver and
readouts. Seal probabilities and directions while the final loan is live.
Hash the reassembled bytes, verify parity and compare every limb to the
input. Ordinary memory holds the first half and source. Host code does
the numerical work. Eight scenes per 8 KiB occupied owner. Verify all
256 inner owner returns and 16 whole 16 KiB tape returns, physical
intermediate hashes, masks, plain-array predictions and journals.
Any refusal, drift, pressure, duplicate or integrity failure blocks
claims. Commit predictions before opening. No repetition after contact.
No tape necessity, speed, general language or unbounded claim.

## Primary analysis

Score all 32,768 unreflected binary probabilities per panel by mean
squared error (Brier, lower wins). Pair by 64 scenes, averaging all
512 decisions per scene. Primary Feral superiority requires wins over
linear, expanded and Gaussian kernel ridge in both panels. Test seven
pairs per panel, Feral versus the other five, plus kernel versus linear
and expanded. Exact two-sided paired sign tests discard exact scene
ties, all ties give p=1. Bonferroni across 14 comparisons. Require
adjusted p ≤ .05, concordant majority and mean direction, and at least
.002 mean improvement. Failure does not establish equivalence. Report
descriptive 95% intervals from 20,000 paired whole-scene resamples.
Cosine, uncalibrated sign hits, agreement hits, coverage, accuracy and
calibration errors are secondary. No changes after inspection.

Run locally with NumPy 2.3.5, one BLAS thread and python3 -B.
Before the draw run test178.py and pilot.py. Use custodian178.py with
fit, draw, encode, read in separate committed stages and score178.py
open once. After opening, replay with score178.py without arguments.
