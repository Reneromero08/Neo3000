# Can a bounded response replace all 24 Qwen blocks?

16 December 2026 · CatCAS · [frozen public plan](SECANT_PLAN.md) · [whole-forward gate](WHOLE_FORWARD.md)

**Rejected. Zero verified catalytic passes eliminated.** The proposed
reversible computation returned exactly the ordinary two-anchor prediction
on all 64 trials. Neither route reproduced a single full output. Even
an oracle choosing the best slope could not fit a whole line. Stop this
mechanism. There is no reason to move this interpolation into QEMU.

## What actually ran

The [precontact revision](../scripts/neo_secant.py) was
`b930ee927b2db213568f69ed124362824cd0f0cb`. One public diagnostic
service on CatCAS ran the pinned [isolated worker](../tools/qwen35-small-probe/qtape/holo/latent.cpp)
with Qwen3.5-0.8B BF16, six CPU threads, continuous input embeddings
and empty model memory per call. No token IDs, tokenizer calls, server,
GPU, text generation, LM head or guest. The measured boundary is the
entire 1,024-word FP32 hidden vector after 24 blocks. No claim about
KV, recurrent continuation or the necessity of this boundary to a task.

Six historical inputs reproduced [their full output digest](neo-holo-embeddings-20261215.json).
The first input reproduced its words at the end. The service emitted
eight anchor vectors, obtained 32 random bytes, computed and emitted
the forecast hash, then requested 64 new full reference vectors. One
process controlled these stages. This establishes order in the reviewed
code, without independent blind custody. Calibration and scoring were
kept out of the predictor. No repeats or discarded lines.

Four fixed lines use x_i = m_i/4096 with integer m_i between −128 and
128, and v_i = ±1/256. The endpoints are x and x+v. Each later input
is x + (k/65536)v with one interior k drawn per stratum of width 4096.
The denominator is 2²⁴ and the numerator has magnitude below 2²⁰.
The emitted input words are exactly collinear. The replay checks all
72 panel inputs are distinct. The perturbation is a dense edit before
block zero. No target activation or prefix is provided on the new path.

## Arithmetic and strongest direct counterexample

Let A and B be two charged full anchor results in integer units of
2⁻¹⁴⁹. Use one occupied 320-bit word r. All arithmetic before signed
interpretation is modulo 2³²⁰. For each coordinate compute

~~~text
z = 65536 A − k r
r = r + B − A
z = z + k r
r = r − B + A
~~~

This returns r exactly. The output numerator is (65536−k)A+kB for
every owner value, including wraparound. Its absolute magnitude is
below 2²⁹³. Scale by 2⁻¹⁶⁵ and round once to nearest even. Direct
integer interpolation computes exactly that result with **no loan**.
This is a software simulation of reversible arithmetic, using ordinary
Python storage. There is no persistent information in the returned
word. The two retained anchors are 8,192 payload bytes per line in
both arms. The candidate additionally borrows 40 logical bytes.
Those figures exclude execution temporaries, code, Python overhead
and audit buffers. They are not physical memory savings.

| Predictor | Exact vectors / 64 | Median relative L2 error | Worst relative L2 error |
|---|---:|---:|---:|
| Reversible secant | 0 | 0.68085 | 0.89936 |
| Ordinary secant | 0 | 0.68085 | 0.89936 |
| Nearest anchor | 0 | 0.75696 | 1.08651 |
| Disabled update, persist A | 0 | 0.89517 | 1.25274 |
| Wrong second anchor | 0 | 0.91284 | 1.56587 |

All 65,536 predicted words missed the reference bits. Even the best
row had relative error 0.08478. Substituting another line's B or
suppressing the update changed 64/64 predictions each. Restoring B
recovered the secant in 192/192 replay groups using three owner
patterns, including all ones. The ordinary substitution changed
0/64. Recovering the predictor did not recover Qwen's answer.
The four lines are the independent design units for interpretation.
These are descriptive measurements on fixed lines, without a
population or workload estimate.

**Cost.** The realized total was 79 full calls (7 controls + 8 anchors
+ 64 reference calls). Direct evaluation needs 64 target calls. At
exact precision the proposed method would need all 64 as fallbacks
even with perfect error detection. With both anchors charged that
makes 72 versus 64, or eight extra calls before any update, transfer,
verification or restoration. Even giving it both anchors free leaves
zero savings. A cache of the two exact inputs has no interior hits.
This comparison needs no assertion that dense evaluation is optimal.

A true derivative was never computed. In the direct forward-mode
implementation of Y = WX, the tangent is W times the input tangent.
Even just three dense feed-forward matrices per block imply
24 × 3 × 1,024 × 3,584 = 264,241,152 extra scalar products of weights
and activations for one ordinary dense tangent sweep, before attention,
recurrence and nonlinearities. This is an implementation estimate,
neither a measured cost nor a lower bound. The rank test below even
grants a free slope.

The cgroup peaked at 1,656,233,984 bytes with no OOM events. The
service retained a 5 GiB hard cap, no swap and a 300-second timeout.
Four isolated cores initially left six workers competing on two CPUs.
During this one run I pinned newly created helper threads to CPUs 1–5
inside the service's existing 0–5 allowance (345 helper thread IDs).
The frozen computation and inputs were unchanged. No timing inference
is valid from this run. No persistent scheduler change was made.

## A finite obstruction independent of the fitted slope

Consider any predicted vector c + U g(t) with fixed c and U per line,
even if g is arbitrary, with one final FP32 rounding. Subtracting a
base row leaves rank at most the number of columns of U. For 18
observations choose 17 output coordinates and form the square difference
matrix D. Give every original coordinate an independent displacement
of one full FP32 ULP (larger adjacent spacing). Thus the error matrix
on differences satisfies |Δ| ≤ E, with E the sum of the two row radii.

[Replay one](../scripts/neo_secant_verify.py) uses a numerical pivot
choice and approximate inverse W, then checks a sufficient condition
entirely with integers after rescaling by powers of two.

~~~text
‖ |I − WD| + |W|E ‖∞ < 1
~~~

The matrix norm is maximum absolute row sum. The inequality puts
W(D+Δ) strictly within unit distance of I, so D+Δ must be nonsingular.
[Replay two](../scripts/test_neo_secant.py) uses exact rational
Gauss–Jordan elimination on the stored minors. It separately checks
‖D⁻¹‖∞ ‖E‖∞ < 1 and repeats with both anchors excluded. A common
absolute error δ must reach at least 1/(2 n ‖D⁻¹‖∞) to allow a singular
n-by-n minor, since the difference error norm is at most 2 n δ.

| Line | Full rank | Interior-only rank | Full exact-inverse norm product, rounded up | Interior-only absolute error floor, rounded down |
|---|---:|---:|---:|---:|
| 1 | 17 | 15 | 0.00016742 | 0.00375 |
| 2 | 17 | 15 | 0.00007466 | 0.01103 |
| 3 | 17 | 15 | 0.00011357 | 0.00495 |
| 4 | 17 | 15 | 0.00024396 | 0.00689 |

A fixed affine output span of dimension below 15 cannot fit even
the 16 interior vectors on any tested line at this precision. The
18-point bound is 17. These ranks are maximal for their sample sizes.
They constrain the **output span**, not latent dimension, required
bits, intrinsic dimension or computational complexity. A single
nonlinear scalar parameter can trace a curve with full affine rank.
The bound targets the actual emitted Qwen words, without assuming
that a smooth ideal network matches the discrete implementation.
It does not rule out different rounding inside other implementations,
piecewise methods, independent exact events, or arbitrary nonlinear
updates. It provides no evidence that simply raising the rank will work.

## Decision and reproduction

The pinned DeepSeek lead (worker_ref `94341c74f63e2d710507`, zero
helpers) reviewed the proposal and returned for an adversarial review.
I used its anchor comparator and kept the claim local to the emitted
words. The suggested partial suffix bypass still executes the target
prefix and cannot qualify. The mathematical obstruction only closes
this affine family. For any proposed nonlinear replacement, first
identify a real consumer of both states and the resource that fails
when exactly the same update uses ordinary memory. Without both,
leave the whole-forward question open. No further tuning or new draw.

[Raw public panel](neo-secant-v1.bin) SHA-256
`87a5765a137cbb48aacccb3863ed28335426c54f594122f1ff281bdb929b93a6`.
The file contains eight little-endian FP32 anchor rows, 32 seed bytes,
32 prediction digest bytes, 64 little-endian FP32 target rows, then
UTF-8 JSON with model, executable, reference and output hashes.
[Primary receipt](neo-secant-v1.json) and [exact minor selections](neo-secant-v1-minors.json)
are replayable offline. Do not rerun the consumed CatCAS contact.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -W error scripts/neo_secant_verify.py
python3 -B -W error scripts/test_neo_secant.py --proof
python3 -B -W error scripts/test_neo_secant.py
~~~
