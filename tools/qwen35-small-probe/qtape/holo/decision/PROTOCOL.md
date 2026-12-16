# NEO 176 · Buying a missing observation while the tape is live

16 December 2026. One prospective draw at code freeze. New user-directed
successor after 175. No reruns of spent panels. This is a synthetic test
of useful information retained through a frozen channel. No language,
server, fine-tuning, GPU, terminal image or test-time calibration.

## Decision and available evidence

Generate 64 independent scenes with eight independent Q19 two-stroke
images each. Every cue has four equiprobable completions under independent
horizontal and vertical reflection bits H,V. A and B report H and H xor V
respectively, each erased independently with probability 1/4. Charge one
per request including erasures. Each arm commits to a subset of cost
at most (2,1,2,1,1,2,1,2) per scene before either reading arrives.
The arms share the same potential reports. Changing orientation with the
same cue changes the target without any change to the first packet.

For each cue ask 48 integer hyperplane sign questions and 16 sign
agreements. Zero is positive. Fixed seed 176. The first four banks
are invariant, horizontally odd, vertically odd or odd under either
single reflection, respectively. The remaining banks are unrestricted.
For a vertical odd sign, neither A nor B alone gives information about V.
Their combination can decide it. Never discard unresolved possibilities.

One step of the four-block Qwen3.5-0.8B HOLO worker per observation.
No tokenizer or vocabulary. Use the exact Study 174 projector, frozen
43,952-entry receiver with package SHA-256
`158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1`,
read-only tensors, before/after hashes, independent projection and SiLU
witnesses, eight position-zero reference calls. The only calibration is
a separate ten-bin probability table for each readout. Use 248 spent
first-view observations in 174 at all four synthetic orientations.
Use the smaller absolute margin for agreements, boundaries 2,5,10,20,
Laplace smoothing and a floor of 1/2 for estimated correctness.

## Exact benchmark

For each possible question answer probability f(H,V), expand under
uniform worlds in the orthogonal signs of A, B, and their product.
Conditional expectation preserves precisely the terms supported by
delivered sensors. By orthogonality, requesting A alone saves 3/4 of
the squared A coefficient in expected squared loss. B has the analogous
law. Both add 9/16 of the squared interaction. Average over questions
and maximize under the stated budget, rounding gains to 14 decimals
with ties in the order none, A, B, both. Independently enumerate every
world, erasure pattern and feasible menu to verify optimality.

Compare J to two compact arithmetic readers. Both use the exact integer
target on each possible world and return the uniform posterior mean on
survivors. One gets exactly the J purchases, the other optimizes its
own purchases. Since conditional squared risk equals conditional
variance plus squared distance from that mean, no function of the same
inputs can improve expected Brier loss. A measured sample win would
call for checking leakage, sampling and implementation. Quantify loss
from planning separately from loss in the representation. A memory
cache has no hits if all raw cues are distinct. Clean ordinary arrays
must reproduce every taped prediction. Never credit speed from parity.

## One-shot custody

1. Commit code and this protocol. On the local custodian run
   `python3 -B study.py draw`. Commit only the design with SHA-256
   commitments to four secret seeds, code, first envelope and calibration.
   Opening stays local. No worker receives gold, unpurchased reports,
   secret seeds or scoring code. The custodian is trusted.
2. Run `study.py first`. On CatCAS use the frozen V16 OP166 extension,
   one live loan per scene, eight per 8 KiB occupied owner. Public
   identity addresses have norm 8191. The first guest reply feeds the
   callback before hop two. Its norm routes to the zero witness, with
   null remaining payload. No terminal decoding. Seal predictions for
   all worlds, paid decisions and J evidence in the live callback.
   Commit receipts and arrays before releasing any readings.
3. Run `study.py paid`. A fresh set of eight occupied owners carries
   only the two selected reports per policy including missing flags.
   The same service can see both policies' readings. The J path has
   access only to its slice by code, verified by perturbation. It uses
   previously committed hypotheses. No new neural call. Seal answers
   before hop two. Keep exact certificates separate from probabilities.
   Commit both files before `score.py open`. No score-based stopping.
4. A clean dictionary and independent XOR implementation must reproduce
   every request hash, reply, intermediate live digest, inner owner
   return and final tape SHA. Any discrepancy, refusal, pressure event,
   nonfinite value, changed receiver or false certificate fails the run.
   Host retains ordinary copies of inputs, hypotheses and evidence.
   The 16 KiB guest tape returns exactly. Guest metadata is cleared or
   closed with the VM. Model worker, KV state and allocator close on
   exit. No restoration claim about host state. Carrier necessity is open.

## Locked analysis

The primary estimand is J minus optimized arithmetic Brier loss over
all 32,768 scheduled decisions. The matched arithmetic comparison
isolates readout loss. Require a mean improvement of at least 0.01 and
a one-sided exact paired sign test at 0.025 against both optimized
arithmetic and within-scene rotated J before any incremental utility
claim. Drop exact scene ties only from sign tests. With 64 non-tied
independent scenes 41 wins suffice, giving 87.85% power at scene win
probability 0.70 for each sign test alone. A shuffled-only win is
evidence of retained information. Report paired 20,000-resample
scene bootstrap 95% intervals as descriptive. All other controls are
diagnostic, including frozen linear, Q14, pre-purchase, sensor cuts,
inverted readings, probability deciles and coverage at confidence 0.90
with an empirical error target of 10%. A 0.5 forecast earns half
accuracy. Count abstentions in the denominator for coverage. Certify
only unanimous exact arithmetic answers under the stated sensor law.
Cap each service at 900 seconds, 8 GiB maximum, 6 GiB high, no swap.

Replay after opening with NumPy 2.3.5 from this folder using
`python3 -B test_decision.py` and `python3 -B score.py`.
