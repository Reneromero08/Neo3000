# NEO 182 · Where does a shared message lose information?

**16 December 2026 · CatCAS · Checkpoint 2 · Tokenizer-free**

[Registered decisions](../tools/qwen35-small-probe/qtape/holo/neutral182/PROTOCOL.md) ·
[Calibration](neo-infinity-neutral-182-fit.json) ·
[Blind results](neo-infinity-neutral-182-result.json) ·
[Independent replay](neo-infinity-neutral-182-independent.json) ·
[Error decomposition](neo-infinity-neutral-182-accounting.json)

**Decision.** Keep exact arithmetic as the reference. Both orders carried
subject-specific information through two receiving models. Neither met
the registered private-only margin or beat arithmetic. Balanced anchors
and extra width passed for Qwen alone. None of the three senders
established coordinate equivalence. All four study-wide gates failed.
The largest actionable discrepancy is between each donor's own readout
and the common Qwen readout at exactly the same width.

## Experimental boundary

[Study 181](QUAL181.md) changed both the input distribution and the
question support. Its signed attributes were queried only on the first
half, but strokes were queried on all coordinates. This follow-up crosses
both halves with both subject types and exchanges halves within subjects.
The present random-sphere population differs from the earlier signed
attributes. The original decoder and its task network remain unchanged.
The new calibration fits separate affine probes, so this does not retest
the exact 181 reader. The pinned DeepSeek lead critiqued the design
prospectively and received no new seeds, test inputs or answers.

A is Qwen3.5-0.8B from its lossless HOLO archive, D is MPNet and B is
all-MiniLM. Each takes continuous Q19 vectors through a different fixed
dense camera. At the sender we record block four in each model. The
second experiment uses only A as sender, then actual D and B receiving
slots in both orders. Each recipient uses its first attention block and
a learned linear head. The operation weights reside in the complete
model-plus-head system. The study cannot assign arithmetic reasoning
to a pretrained transformer.

## 1–2 · Coordinate balance and information accounting

The 768 neutral anchors consist of 24 independent 16-dimensional
orthonormal bases and their half-swaps. The paired control attenuates
coordinates 9–16 fivefold before normalization. Each arm has the same
example count, four-block captures, rank budgets, ridge rule and common
target domain. Attenuation also affects the other half through the
normalization. Paired anchors are calibration data only. The remaining
256 validation and 256 spent stroke rows never enter these fits.

The fixed cameras are linear to float32 rounding. They are recreated
locally from the pinned sensor laws. The complete four-block hidden
states were measured on CatCAS. Both stages use a linear probe with
the same 16 targets and penalty of 0.001 times centered training power.
Full-stage probes differ in input dimension and parameter count.
At any given PCA width the own and transferred probes have exactly the
same input dimension. An own probe fits from that model’s coordinates.
A direct route maps into the Qwen chart and uses the frozen Qwen probe.
An orthogonal change of basis is invertible. A gap here measures the
compatibility of a particular fit and decoder. Even a large gap cannot
show that information was erased.

## 3–5 · Width, functional alignment and a common chart

Fit separate nested PCA charts of widths 16, 32, 64, 128 and 256.
Subtract training means and divide each chart by its own RMS radius.
Direct uses a paired orthogonal rotation, including possible reflection.
Composition maps D→B→A or B→D→A at the same intermediate layer.
Joint aligns all three to an iterated centroid and maps back to A.
The A→D→A round trip is a consistency check. No intermediate network
runs during algebraic composition. The wrong map cyclically shifts
the 768 pairing labels by 131. All routes use identical measured states.

Functional selection uses validation direction and agreement signs,
with the weakest sender setting the width objective. The minimum
validation accuracies by increasing width were 62.8%, 66.6%, 67.8%,
68.4% and 73.5%. J256 won. Direct won for both transferred senders.
J32 remained the predeclared relay interface. This is a functional
map comparison at fixed sender depth. We did not search sender layers.
See [Plato’s Key](https://hazyresearch.stanford.edu/blog/2026-11-25-platos-key)
for the distinct factual state-swap study that motivated these controls.

## 6 · Native receiving slots

Two positions carry the incoming vector and the recipient’s private
operand. We run the same block twice, once live, once with the incoming
edge to the second position cut. The readout sees the live-minus-cut
difference and the cut state. Each head is supervised on 1,536 synthetic
examples. A different 256 choose between one and two layers and three
ridge penalties. The final 256 form 128 self-qualification pairs sharing
the same private operand. This qualifies a direct input through the
native slot. It does not test arbitrary full-width state transplantation.

| Recipient | Depth | Penalty | Correct coordinate orders / 2,048 | Live MSE | Cut MSE |
|---|---:|---:|---:|---:|---:|
| MPNet | 1 | .001 | 1,983 | .004734 | 9.192710 |
| MiniLM | 1 | .03 | 1,942 | .002839 | .119440 |

The cut tied every pair. Its extreme MPNet error reflects a response
outside the usual calibration range and weakens this control alone.
We require a real alternate message and an exact private-only baseline.
Coordinate counts are descriptive. The pair is the inferential unit.

## 7 · Ordered computation and physical returns

For input x, MPNet approximates D(x,u) = (shift-right-three(x) + u)/√2
and MiniLM approximates B(x,v) = (reverse(x) + v)/√2. The order matters.
In the first phase each V16 OP166 loan delivered eight Q19 objects into
the live callback. Three CPU models and the width projections consumed
those replies. Neither the wider codes nor the fits themselves travelled
through the guest. The sender was denied both historical decoder archives.

In the second phase, a separate unit denied the raw subject packet
received the first 256 Qwen J32 codes. These are the original subjects,
without the twins. For each eight-row batch, the V16 guest carried one
binary64 J32 and four two-vector returns on a single occupied owner.
Both orders share that owner and the same private vectors. For each
order the first receiver's 16-dimensional result and its cut counterpart
are packed together. A second physical transmission exchanges the live
intermediate between partners. The second model consumes the actual
guest reply each time. The final estimates are host outputs. The
intermediate has explicit task coordinates, not an unobserved language.

The tape assay compares intact and altered transactions. Host inputs,
intermediates, weights, metadata, buffers and output witnesses remain
ordinary classical state. There is no exclusive tape custody. Guest
OP166 cells, owner commitments and outer physical tape hashes are
checked at return. Transient model contexts, guest RAM and allocators
are closed, without a claim of reversible host restoration. No GPU,
KV continuation, language tokens, server, speed or unbounded claim.

## Blind transfer results

We drew 128 unit-sphere subjects and 128 two-stroke subjects plus their
half-swaps. Each subject contributes eight binary decisions across twins,
halves and questions. Direction asks for the sign of a random projection.
Agreement asks for the sign of a product on an orthogonal pair. Both
use the same probes across halves and twins, drawn after sealing the
predictions. Each row below represents 256 independent subjects.

| Neutral direct accuracy (%) | J16 | J32 | J64 | J128 | J256 | J256 vs J32 wins/losses | Raw p |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen | 60.01 | 66.50 | 67.82 | 70.41 | 73.34 | 129/60 | 2.87e-7 |
| MPNet | 70.46 | 77.05 | 77.59 | 78.61 | 78.96 | 63/34 | .00211 |
| MiniLM | 73.78 | 79.49 | 81.35 | 82.18 | 82.37 | 68/39 | .00326 |

| J256 accuracy (%) | Own | Direct | Composed | Joint | Wrong | Attenuated direct |
|---|---:|---:|---:|---:|---:|---:|
| Qwen | 73.34 | 73.34 | 73.34 | 73.34 | 50.20 | 64.84 |
| MPNet | 96.34 | 78.96 | 76.66 | 78.17 | 50.88 | 80.96 |
| MiniLM | 94.58 | 82.37 | 81.54 | 82.28 | 50.24 | 80.66 |

The own fit is a different trained head. The registered direct route
beat chance and the mispaired control for every sender. Composition and
joint alignment gave no observed advantage over direct. Only Qwen met
both width criteria, a one-point improvement and a one-sided paired
sign test below .05/29 ≈ .001724. Tests drop ties. Their null concerns
win probability conditional on non-ties, with mean gains checked
separately. These tests assume independent units with fair signs under
the null. A mean of 50% alone does not guarantee fair signs on grouped
decisions. The wrong map is the more informative negative control.

| J256 neutral minus attenuated (points) | Overall | Last eight | Neutral first minus last | Paired 99% interval |
|---|---:|---:|---:|---:|
| Qwen | +8.50 | +11.33 | +1.37 | [−4.69, +7.52] |
| MPNet | −2.00 | −10.84 | +2.25 | [−2.83, +7.52] |
| MiniLM | +1.71 | −3.91 | +2.44 | [−2.44, +7.42] |

Every sender cleared 60% in each panel and half. Qwen alone cleared
the required +2 and +5 points with corrected support. None of the
20,000-resample intervals fit strictly within ±5 points. Small mean
gaps do not establish neutrality. The intervention changes calibration
for both donor and target. It cannot separate their contributions.

## Where recoverability changes

On the 256 spent Study 181 strokes, first/last eight coordinate MSE
changed from .02599/.04577 on legacy Qwen to .04218/.04347 on neutral
direct J32. MPNet changed from .03078/.05024 to .02643/.02225. The old
and new fits differ. Qwen's better balance partly came from a worse
first half. This fails the two-sided improvement requirement for an
181 replication. See the per-axis arrays in the calibration receipt.

**Fresh two-stroke MSE** averages 128 subjects and their twins, with
16 coordinates per row. All stage comparisons are descriptive.

| Sender | Camera | Block four | Own J32 | Direct J32 | Own J256 | Direct J256 |
|---|---:|---:|---:|---:|---:|---:|
| Qwen | .000016 | .023164 | .042321 | .042321 | .027181 | .027181 |
| MPNet | .000017 | .000719 | .000756 | .023598 | .000719 | .060446 |
| MiniLM | .000018 | .000790 | .001007 | .014277 | .000790 | .087076 |

A sign score can rise as numerical precision deteriorates. Write the
squared error as (r−s)² + 2rs(1−cos θ), for predicted and true norms r
and s. Divide by 16 to get coordinate MSE. In direct J256, MPNet and
MiniLM produced mean norms 1.579 and 1.968 on near-unit targets.
Radius error alone contributed .03211 and .06501. Their mean cosines
were .872 and .912. Qwen's mean norm was .544 and cosine .805.

As a post-opening diagnostic, dividing each direct J256 output by its
own norm gives stroke MSE .02438, .01600 and .01101 in A, D, B order.
These values use the known unit-sphere prior. Positive rescaling cannot
repair a flipped projection sign. It also does not close the own-head
gap. No locked score was changed. For reproduction from the study folder

```python
import numpy as np
import blind182 as b
from geometry182 import data
x = b.cues().reshape(2, 256, 16)[:, 128:] / 524288.
for k in "ADB":
    v = data("blind")["N" + k + "256"][:, 1].reshape(2, 256, 16)[:, 128:]
    print(k, np.mean((v / np.linalg.norm(v, axis=-1, keepdims=True) - x)**2))
```

## Does the recipient use the message?

Each of 128 independent pairs shares private inputs within the pair.
The table reports coordinate MSE against the true ordered target.
Each control must lose by at least 10% of its own mean loss with
paired support below .05/29. Both panel rankings must reach 60%.

| Path after Qwen | Live | First cut | Second cut | Swap | Reversed | Omit second | Private only | Arithmetic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MPNet → MiniLM | .015156 | .144044 | .113783 | .021219 | .108496 | .098049 | .015625 | .010576 |
| MiniLM → MPNet | .016274 | .056512 | 9.302394 | .022585 | .105912 | .100259 | .015625 | .010576 |

The live message beat partner substitution on 127/128 and 126/128
pairs (raw p = 3.79e-37 and 2.43e-35). The cut, reversal and omission
controls all lost 128/128. Live coordinate rank accuracy on sphere
and stroke pairs was 70.21% and 65.43% for D→B, 69.73% and 66.99%
for B→D. Substitution reverses the paired order by construction.
Absolute signs alone are misleading. Private inputs alone gave 83.52%
and 82.42% absolute signs yet tied every pair.

The decisive failures are the private-only and arithmetic comparisons.
Live won 75/128 and 53/128 against private alone (+3.00% and −4.15%
loss reduction, raw p = .0315 and .9792). It won 4/128 and 2/128
against arithmetic. Both operations use orthogonal permutations, so
with exact arithmetic all private terms cancel in prediction error and
the composed squared error equals one quarter of the initial decoded
MSE. The observed .042304 / 4 = .010576 checks that baseline. This
identity is specific to the chosen laws. A different estimator might
denoise the initial message.

As an independent diagnostic subtract partners before scoring. This
cancels the target's private offset, including its order cue. Difference
MSE was .021107 and .020878 live, .033669 and .034535 reversed,
.045360 and .046121 mutated, .029120 with zero difference, and
.019866 arithmetic. This supports order-sensitive use of the input in
this engineered system. The absolute-error criteria remain failed.

## Evidence trail and replay

One trusted custodian committed the protocol and fitted choices
(`b7706bb`), subject and pad digests (`005ad9f`), sender outputs
(`a04875a`), late query and operand digests (`bd4dac4`), and all
relay forecasts (`17e2a85`). The keys and scores entered Git at
`4902b69`. This is a checkable sequence of commitments with one
draw and no blind retries. It cannot prove custodian ignorance.
Two public preparation issues, a module name collision and comparing
a tuple with its JSON list, were resolved before drawing. Re-encoding
reproduced the calibration digest.

| Blind phase | Occupied returns | Loans | Epochs | Serial bytes in / out | Peak bytes | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| [Sender](neo-infinity-neutral-182-blind.json) | 8 | 64 | 64 | 717056 / 104640 | 1765068800 | 127.64 |
| [Relay](neo-infinity-neutral-182-relay.json) | 32 | 320 | 1600 | 13866240 / 2573760 | 460365824 | 161.10 |

Each phase also used ten startup checks. The 40 occupied owners
returned all outer tape digests, with 8,192 active bytes of 16,384
and 4,992 proposal rounds. Traffic excludes boot and outer framing.
The blind Qwen job counted 520 steps including startup. CPU services
had an 8 GiB hard limit, 6 GiB high threshold and zero swap. Neither
blind job recorded a high-memory or OOM event. The public rehearsal
matched all three calibration captures on 64 rows. See the study entry
in [the ledger](results.jsonl) for successful job costs.

Wire replay required exact bytes. Maximum linear replay discrepancies
were 4.89e−15 and 3.61e−14 or smaller. The independent scorer rechecked
300 panel cells, 29 tests and Git order. A supplemental [binary64
reference](neo-infinity-neutral-182-reference.json) recomputed live
and cut receiving states on all 2,048 inputs via two-way logistic
attention. Maximum absolute discrepancy from the stored float32
states was 3.51e−6 or less. This used the same weights and camera
boundary. The first reference stopped on a wrong MPNet layer name.
Exclusive creation blocked reuse of that attempt. The corrected
checker used its own v2 receipt. Those two failed checks took about
6.7 seconds combined outside the ledger. No relay forecast changed.

Offline replay from the repository root with NumPy 2.3.5 and the
recorded linear algebra environment

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd tools/qwen35-small-probe/qtape/holo/neutral182
python3 -B checks.py
python3 -B tamper.py
python3 -B blind182.py verify
python3 -B independent.py
python3 -B accounting.py
```

Four public tests and three tamper suites passed, including 14
corruptions and premature access checks. This replay uses committed
captures. Recomputing the neural states requires CatCAS weights.

## Next decision

Use spent subjects first. Hold the Qwen probe fixed, then compare
donor-specific calibration with one jointly supervised chart and
a scale-only control at equal parameter budgets. Require improvements
on both halves, measured in continuous error and late signs, including
a test with variable radii. Separately qualify the two recipients with
ideal first messages before blaming the first sender for all relay loss.
Keep an untouched draw for confirmation after locking those choices.
