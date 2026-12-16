# Can a nonlinear response to four simultaneous edits skip a Qwen forward?

16 December 2026 · [Frozen plan](JOINT_PLAN.md) · [Evidence](neo-joint-v1.json) · [Raw observations](neo-joint-v1.bin)

**Zero verified whole passes.** Direct XOR duplicated every forecast without
borrowing any memory. Neither path recovered a single held-out Qwen state.
The data also reject proper-subset addition in real arithmetic, even if
each constituent is an arbitrary nonlinear function. This is a stop for
this particular scheme. It leaves open an algorithm that computes the
joint interaction cheaply.

## Start with the comparator

Let C be a clean space cap, B an occupied array that must be returned
exactly, and P the allowed instructions. If both machines have identical
access to C and B, identical input, operations and costs, any catalytic
program is also a legal program for the conventional machine. Start them
in the same state and couple any random bits. Induction on instructions
gives the same state, return, owner contents and cost at every step.
There is **no strict advantage over the best program in that identical
class**, even for arbitrary nonlinear computation. No extra clean copy
of B is needed for this argument.

A meaningful narrower comparison keeps the same physical owner, space,
output and time obligations while comparing an implementation that
leaves the owner untouched with one that borrows and restores it. A
demonstrated saving there would measure the value of temporary write
access. The general simulation argument does not settle this narrower
comparison. Our actual replacement below **never writes the owner**.
It defeats this candidate even under that narrower rule.

## Mechanism and frontier

I checked the AGS board through KBQA-20261216233557 and the Compass
discussion COMPASS-20261216233546 about information lost by marginal
summaries. The latter motivated testing genuinely simultaneous edits.
I replayed the V16 release and the geometry_causal confirmation cohort
offline. That B5 comparison still says STOP_LOCAL_TUNING. The direct
recursive frame was 48 bytes versus 64 in the variants. Neither the
V16 restoration result nor the Gemma cache-size report establishes an
exact neural shortcut. The Lab's PERFORMANCE_QUALIFICATIONS.md reports
only 2% matching token positions for that Gemma cache example.

The concrete primitive came from AGS under THOUGHT/LAB/CAT_CAS/active,
compass_wall_bridge/cw06_universal_t3_f2_sharpness.py,
SHA-256 `470f3d436a858d50db35da476fab6d40d3d6787d8a5c70d5d25882eb9f753ac2`.
CW-06A implements a general Boolean output through three whole-block
XOR calls on four dirty and three clean bits here. For an address
(y,z) with three low bits y and one high bit z, it uses

~~~text
g0(y) = f(y,0)
g1(y) = f(y,0) XOR f(y,1)
f(y,z) = g0(y) XOR (z AND g1(y)).
~~~

The reversible control logic is real. The output gates read both table
entries including the requested one. Three address calls are not three
evaluations of Qwen. A complete table already includes the answer.

Our [four-switch specialization](../scripts/neo_joint.py) packs a whole
1,024-word state into one logical vector, with vector operations charged
as such. Give the predictor the other 15 outputs and no target. On
the Boolean cube every output bit has a unique multilinear polynomial
over GF(2). Allow all constant, single, pair and triple terms without a
fitting or parameter budget. The 15 observations leave one free
parameter, which can be taken as the four-way coefficient. Other
coefficients can depend on that choice. Every proper monomial appears
an even number of times. Setting the four-way term to zero uniquely
predicts XOR of the 15 prior rows. Use that substitution only where
CW-06 requests the withheld row. This permits nonlinear interactions
while prohibiting answer lookup.

The ordinary solver streams the same 15 rows directly into a 4,096-byte
output, copying one and XORing fourteen. It needs no additional
vector, no writable owner and no second pass. The candidate computes
that forecast inside a table read, then reads its partner, forms the
correction and applies the reversible routing. Both are given identical
observations. The implementation retains 61,440 bytes of prior state per
scene plus container, correction, output and temporary storage. Four
dirty bits and three clean bits describe only the abstract address
machine. They are not the space cost of the Python computation.

## CatCAS measurement

Precontact revision `1569780db4da273dc2d99eebb9bdcbbfec315f38`. One
public diagnostic on a fresh seed. Each scene has four disjoint groups
of 256 continuous input coordinates. Toggle each group by a signed
1/256 vector. Every input is an exact dyadic FP32 vector. All 64
inputs and all 16 states within each scene were distinct. These are
synthetic observations. The motivating consumer is a simultaneous
sensor-failure analysis, not an established use requiring all 15 priors.

One pinned CPU worker executed all 24 blocks of Qwen3.5-0.8B BF16,
clearing memory per input and returning all 1,024 FP32 words before
the vocabulary head. Six historical outputs matched their pinned
digest and the first input matched again after the panel. The controller
emitted the combined forecast digest before evaluating the four withheld
targets. The seed and routing were visible to that controller. This was
not independently blind custody. No server, GPU, tokenization, QEMU
execution or receiver training. CW-06 ran as software with a simulated
dirty register. The worker's helper threads were pinned within its
existing CPU allocation. No persistent host settings changed. The
5 GiB service peaked at 1,647,067,136 bytes with swap prohibited and
zero OOM events. No timing claim.

| Scene | Held address | Incorrect bits of 32,768 | Exact words of 1,024 | Real contrast witness coordinate | Conservative absolute error floor |
|---|---:|---:|---:|---:|---:|
| 1 | 15 | 16,408 | 0 | 152 | 2.104 |
| 2 | 7 | 16,320 | 0 | 415 | 4.625 |
| 3 | 13 | 16,369 | 0 | 196 | 2.681 |
| 4 | 11 | 16,556 | 0 | 3 | 4.361 |

All forecast words were finite. The Hamming counts are neither entropy
estimates nor independent samples. All 64 owner replays restored the
dirty bits, cleared the auxiliary register and matched direct prediction.
The full-table control reproduced all 1,024 address and owner checks
after scoring. Removing the target-dependent correction failed 4/4.
Rotating the correction to the next scene failed 4/4. Restoring the true
correction recovers the target by definition. This control is circular
and receives no inference credit.

**Full-call ledger.** 60 context observations, four held-out reference
calls and seven controls make 71 real calls. Serving only the four
queries would take four direct calls. Exact fallback after buying the
history would cost 64. If the consumer independently requires all 60
prior observations, it still takes four additional calls in both cases.
Every comparison yields zero avoided passes.

## A separate real-arithmetic proof

For a single coordinate let y(b) be its value at corner b. Set
s(b) = (−1)^popcount(b) and D = Σ s(b)y(b). Every real function that
ignores at least one switch cancels in pairs. So does every sum of such
functions, regardless of their internal complexity. Conversely the
proper-subset functions span the 15-dimensional kernel of D via the
15 proper multilinear monomials. The best uniform error over all
corners is exactly |D|/16. The lower bound follows by the triangle
inequality. Subtracting s(b)D/16 from each output attains it.

Allow each observation one full larger adjacent FP32 ULP. With their
sum R, a conservative lower bound is max(0, |D|−R)/16. This is a
worst-corner bound over a cube, not an error guarantee for an individual
forecast. The [rational replay](../scripts/neo_joint_verify.py) found
|D| > R for every one of the 4,096 scene-coordinate combinations.
An [independent integer check](../scripts/test_neo_joint.py) decodes
sign, exponent and fraction into units of 2⁻¹⁴⁹ and uses four stages of
subtraction to reproduce the bounds. This rules out an explanation
based solely on the XOR representation or final rounding. It does not
localize the effect to a layer or remove intermediate numerical effects.
A general nonlinear function of all four inputs can evade both tests.

## Does a larger model change the decision?

There are two distinct questions. A larger model might change the size
of interactions, task accuracy or transferable features. Only the 0.8B
checkpoint was measured here. These inputs are synthetic embeddings
outside a demonstrated language task. A failure to interpolate says
nothing about poor language reasoning. No model could change the
ordinary solver's ability to reproduce this forecast. Even a perfect
predictor in this family would still tie the ordinary route.

[Language perplexity](../tools/perplexity/perplexity.cpp) exponentiates
average negative log probability of reference tokens. The [isolated
worker](../tools/qwen35-small-probe/qtape/holo/latent.cpp) accepts one
embedding, omits the vocabulary projection and has no reference token
stream. Perplexity is undefined for this experiment. Smaller models
cannot be blamed or cleared for earlier semantic studies on this basis.

To isolate size in a future useful task, vary checkpoint size within a
family, hold precision, worlds and decision fixed, use disjoint alignment
anchors for input-width differences and freeze the readout. Qualify
each model's *own full reference* first on the same held-out decisions.
Then measure exact replacement relative to each reference and compare
against its own stronger ordinary implementation at matched budgets.
A larger checkpoint that solves a task the smaller one fails would
identify a capacity or representation issue worth isolating. It would
not establish forward elimination. No new size sweep on this pilot.

## Decision and offline verification

Close the family. An untested alternative would have to derive the
joint correction from model structure without target access, and show
why the ordinary path cannot do it within a named resource bound.
A correction table or paid reconstruction cannot meet that condition.
No qualifying mechanism is known. No autonomous scaling or tuning.

The pinned AGS DeepSeek lead, worker_ref `94341c74f63e2d710507`, reviewed
the preflight and the result without tools or helpers. I narrowed its
initial simulation argument to equal permissions and verified the
stronger owner-free replacement separately. Its suggestion to count
output classes alone would ignore side information. We did not use
that shortcut.

Panel SHA-256 `0e954aafe5b2dcda177a3d59c8b0916cf9698dddef6722fdcc6a894717902d09`.
The raw file contains a 32-byte seed, 60 prior rows in increasing
address order per scene excluding the held address, the 32-byte
prediction seal, four target rows and JSON metadata. Rows contain
1,024 little-endian FP32 words. Replay without rerunning the contact.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 -B -W error scripts/neo_joint_verify.py
OPENBLAS_NUM_THREADS=1 python3 -B -W error scripts/test_neo_joint.py
~~~
