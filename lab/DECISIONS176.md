# NEO 176 · Decisions before the tape returns

16 December 2026 Arizona · CatCAS · V16 OP166 · [prospective protocol](../tools/qwen35-small-probe/qtape/holo/decision/PROTOCOL.md) · [results](neo-infinity-decide-176-results.json)

**Reject incremental neural utility on this task.** The frozen J channel
carried decision-relevant information. It beat the shuffled channel in
every scene and lost to compact arithmetic in every scene, even with
identical paid measurements. The 128 live loans returned correctly.
Ordinary storage reproduced the forecasts. Dirty storage was useful
as a transport in this implementation. Its necessity remains open.

## What ran

The first live V16 read delivered eight 4×4 images per scene to the CPU
callback. The four-block Qwen3.5-0.8B HOLO worker processed each cue once
without vocabulary or tokens. A frozen projection produced 32-dimensional
J and the unchanged 43,952-entry receiver produced 16 coordinates.
The engine evaluated 48 signs and 16 agreements under four possible
reflections per cue. It retained the possible answers and ranked zero,
one or two sensor reads by expected squared loss reduction. The only
confidence calibration used 248 first views from the spent 174 panel.

A second service consumed only previously sealed predictions and the
requested sensor reports. It eliminated incompatible orientations,
reported probabilities and separately released unanimous arithmetic
answers. Both policies shared this service and input packet. Their slices
were separated by code, with cross-policy removal tests. Each loan sealed
its decision before the second hop, while the guest was waiting. Terminal
pixels were zero. The public routing schedule made no neural selections.

## Locked endpoints

64 independent scenes, 512 unique observations, 32,768 questions. Brier
loss is mean squared probability error. Lower is better. Accuracy includes
half credit at probability 0.5. The independent sampling unit is a scene.

| Reader | Brier loss | Accuracy |
|---|---:|---:|
| Arithmetic, own purchases | 0.068926 | 86.67% |
| Arithmetic, J purchases | 0.070400 | 86.41% |
| Q14, J purchases | 0.070400 | 86.41% |
| Arithmetic before purchases | 0.157570 | 71.10% |
| Frozen J residual | 0.212930 | 65.14% |
| Frozen J linear | 0.224662 | 62.26% |
| J before purchases | 0.229658 | 59.59% |
| J with inverted sensor bits | 0.269234 | 54.28% |
| J rotated one lane | 0.274961 | 53.25% |

J minus optimized arithmetic was +0.144004 (paired scene bootstrap
95% interval +0.13793 to +0.15009). J won 0/64, one-sided sign p=1
for improvement. Shuffled minus intact was +0.062031 (+0.05434 to
+0.06981), 64/64 wins, p=2⁻⁶⁴. Only the latter cleared the 0.01
and 0.025 gates. The matched arithmetic loss gap was +0.142530.
Diagnostic comparisons favored intact J over linear in 59/64 scenes
and over its own pre-purchase prediction in 57/64.

At confidence ≥0.90 J answered 949 (2.90%) and missed 48 (5.06%).
This clears the empirical 10% error target at low coverage. Ten-bin ECE
was 0.00831. These numbers give no distribution-free error guarantee.
Arithmetic certified 23,496 (71.70%) with zero errors. With J purchases
it certified 23,225. These certificates require the correct world set
and truthful or erased sensors. No coverage claim extends to noisy flips.

## The useful interaction

Sensor A reports the horizontal flip H. B reports H xor V. Either
alone leaves the vertical flip V uniformly unknown. Removing either
instrument left every one of the 48 vertically odd signs per designated
cue at 0.5. Both buyers selected the pair on all 64 such cues. Independent
erasures left both readings available on 31. All 1,488 affected signs
became certifiable. This is a constructed algebraic interaction.
The planner found it without a hand-coded exception for that lane.

Each buyer paid 640 units of a possible 768, including erased readings.
They chose different masks on 41 of 512 cues. Every disagreement was
on one of the two unrestricted banks with a one-unit budget. Q14 and
Q19 agreed on every raw answer in this draw. A cache keyed by exact
input has no repeat to exploit.

## Where the loss entered

**Post-opening diagnostic.** Hold the 512 images fixed and integrate over
all four orientations and all four sensor availability patterns with
their exact probabilities. The J, matched arithmetic and optimized
arithmetic expected losses are 0.21118459, 0.06751108 and 0.06624079.
Thus (matched − optimized)/(J − optimized) = 0.008764. The purchase
policy explains **0.88%** of this gap. The remaining 99.12% includes
the encoder, projection, frozen decoder and probability calibration.
The experiment cannot isolate any one of those components.

For target Y and available information I, let μ = E[Y|I]. Then
E[(Y−p)²|I] = Var(Y|I) + (p−μ)² for every forecast based on I.
Arithmetic computes μ exactly here. The mask search also attains the
lowest expected loss among feasible subsets, verified by independent
enumeration. A neural population win on the same inputs under this
known law is therefore ruled out. This benchmark measures fidelity.
A genuine advantage study needs an unknown observation law and equal
calibration access for the compact competitor.

## Accounting and negative controls

- Two reduced-priority, private-network CPU units. The first used
  520 forwards including eight references. HOLO streamed 1,537,627,008
  bytes in 23,464 requests. Forward replies alone carried 587,860,000
  bytes including state and diagnostic activations. First and paid
  units ran for about 96.2 and 9.9 s. Peak charged memory was 2.620
  and 0.086 GiB. No high, max, OOM or swap events. Both units exited.
- Timed callback sections totaled 26.713 s for encoding, 0.103 s for
  the decoder and J planner, and 0.033 s for exact signs and planning.
  These nested job measurements exclude setup, duplicate checks and
  transport. They do not establish a general speed ratio.
- Eight scientific boots per stage and ten compatibility boots per
  service. Each scientific boot reused one occupied 8 KiB region for
  eight loans. Each inner return checked the occupied owner digest.
  Each boot then unmasked the owner and checked the full 16 KiB tape.
  Across both stages 128 inner and 16 outer returns passed. The
  independent wire replay counted 1,434,112 input and 209,280 output
  bytes excluding the fixed framing terms in checkwire.boot.
- The host retained classical copies, 2,647,634 bytes of committed study
  evidence, and ordinary prediction arrays. VM process, model context,
  KV and allocator state closed. No GPU state was used. Neither host
  state restoration nor a distinct catalytic resource was demonstrated.
- Independent projection and decoder maximum differences were
  3.60e−8 and 1.95e−16 or less. All 128 live callback digests matched
  the service journals. Replaying altered owner, transmitted, received,
  intermediate-state and final-return records failed as required.
  All 64 changed forecasts broke their seals while preserving plans.

## Reproduce without a model

Use Python with NumPy 2.3.5 and the original Git history. From
`tools/qwen35-small-probe/qtape/holo/decision` run

~~~sh
OPENBLAS_NUM_THREADS=1 python3 -B -W error test_decision.py
OPENBLAS_NUM_THREADS=1 python3 -B -W error score.py
OPENBLAS_NUM_THREADS=1 python3 -B -W error audit/recheck.py
~~~

The third program is a post-opening audit. It requires both receipt
commits to precede the opening, checks the independent control slices
and integrates the loss. The model is never executed by these replays.
They verify retained outputs and live receipts, not independent re-execution
of the frozen neural kernels. The local custodian held the secret seeds.
The blind boundary is between that trusted custodian and CatCAS.

| Milestone | Neo3000 commit |
|---|---|
| Frozen code | `f62ba35` |
| Public design and commitments | `a41cf3a` |
| First forecasts and purchases | `d6b3a75` |
| Final forecasts | `4adb12f` |
| Opening and scores | `24d3481` |

The AGS Delegate route was `opencode-go/deepseek-v4.1-flash` with four
explorers, four design workers and three fresh reviewers in the AGS Lab.
The coordinator used the task-specific binary Brier objective and checked
it by enumeration. The worker's alternative four-class identity loss
would reward discovering irrelevant world distinctions. Lab notices
`NEO-20261216180619` and `NEO-20261216181042` record the handoff.
