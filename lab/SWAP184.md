# Study 184 · Swap shift and reversal between MPNet and MiniLM

**16 December 2026 · CatCAS · V16 OP166 · Checkpoint 2**

[Protocol](../tools/qwen35-small-probe/qtape/holo/swap184/PROTOCOL.md) ·
[Public qualifications](neo-infinity-swap-184-fit.json) ·
[Blind results](neo-infinity-swap-184-result.json) ·
[Independent reconstruction](neo-infinity-swap-184-independent.json) ·
[Binary64 check](neo-infinity-swap-184-precision.json)

**The first-position loss gap followed the recipient across the swap.**
MiniLM saved 49.72% on shift and 50.16% on reversal relative to MPNet
under the native fits. It won 121 and 125 of 128 pairs respectively.
All ten recipient comparisons passed, including equal feature counts
and matched penalties. The smallest observed saving was 43.56%.

Within each model, the two operations met the registered equivalence
bounds. The ratio of mean shift to reversal loss was 0.9999 in MPNet
and 1.0087 in MiniLM. This conclusion concerns two specified permutations
and these input distributions. The two pipelines differ in camera,
feature scale, weights and architecture. No architecture-only conclusion
is warranted.

**The largest local discrepancy is recovery of the incoming message.**
In the factorized native fits, MPNet's message MSE was .007854 and
MiniLM's .003917. Their private operand errors were .000296 and .000169.
The message term contributes about 97% of the between-model difference
in the two squared-error terms before the cross term. That identifies
a useful next test. Change camera seeds and normalization while keeping
each model and operand panel fixed. Check that the ranking persists.

**All four live routes passed the dependence criteria.** The crossed
routes beat private inputs alone by 19.77% and 27.70% and beat physical
message substitution on 127 and 128 pairs. Exact arithmetic still won
124 to 128 pairs per route. No computational advantage is claimed.

Finishing with MiniLM reduced observed final MSE by 7.97% for shift
then reverse and 9.65% for reverse then shift. Neither sign test met
the corrected threshold. The descriptive mean intervals below exclude
zero, but those intervals concern a different statistic and do not
override the registered decisions.

## Blind results

D is MPNet and B MiniLM. S shifts and R reverses. Each of the
following first-position cells uses both private operands on the
same Qwen messages. Loss is coordinate MSE. Savings are relative to D.

| Setting | D shift | D reverse | B shift | B reverse | Shift saved % | Reverse saved % |
|---|---:|---:|---:|---:|---:|---:|
| common001 | 0.004073 | 0.004073 | 0.002299 | 0.002274 | 43.56 | 44.16 |
| common030 | 0.008619 | 0.008576 | 0.002048 | 0.002030 | 76.24 | 76.33 |
| equal001 | 0.004787 | 0.004783 | 0.002299 | 0.002274 | 51.98 | 52.45 |
| equal030 | 0.008636 | 0.008594 | 0.002048 | 0.002030 | 76.29 | 76.38 |
| native | 0.004073 | 0.004073 | 0.002048 | 0.002030 | 49.72 | 50.16 |

The two common settings use full features with the same penalty.
Equal uses 768 features on both sides. Suffixes 001 and 030 denote
penalties .001 and .03. The following intervals show paired absolute
MSE differences. Positive favors MiniLM.

| Setting | D−B shift [99%] | D−B reverse [99%] |
|---|---:|---:|
| native | 0.002025 [0.001737, 0.002315] | 0.002043 [0.001768, 0.002334] |
| common001 | 0.001774 [0.001482, 0.002074] | 0.001799 [0.001511, 0.002092] |
| common030 | 0.006571 [0.005962, 0.007224] | 0.006546 [0.005955, 0.007183] |
| equal001 | 0.002488 [0.002156, 0.002829] | 0.002508 [0.002186, 0.002841] |
| equal030 | 0.006588 [0.005980, 0.007241] | 0.006564 [0.005972, 0.007202] |

Equivalence assesses the native readouts. Values below one favor shift.

| Model | Mean S / mean R | Median S/R | p lower | p upper | Equivalent |
|---|---:|---:|---:|---:|---:|
| B | 1.008710 | 1.013173 | 6.9976e-22 | 4.2943e-16 | True |
| D | 0.999891 | 1.003262 | 2.1262e-18 | 2.2379e-15 | True |

Separate input and private reconstruction errors from the independent
fit. Cross terms have the sign and units used in the equation below.

| Pipeline | Message MSE | Private MSE | Shift cross | Reverse cross |
|---|---:|---:|---:|---:|
| Dnative | 0.007854 | 0.000296 | -0.000002 | -0.000002 |
| Bnative | 0.003917 | 0.000169 | 0.000005 | -0.000013 |

### End-to-end relay

Within each law the target is identical. Rank scores are percentages.
The private-only control substitutes zero for the sender message.

| Route | Live MSE | Private | Arithmetic | Partner swap | Sphere rank | Stroke rank |
|---|---:|---:|---:|---:|---:|---:|
| D → B SR | 0.012340 | 0.016714 | 0.007459 | 0.024081 | 77.83 | 74.80 |
| B → D SR | 0.013409 | 0.016714 | 0.007459 | 0.025311 | 77.64 | 75.78 |
| B → D RS | 0.013375 | 0.016714 | 0.007459 | 0.025548 | 77.44 | 74.80 |
| D → B RS | 0.012084 | 0.016714 | 0.007459 | 0.023723 | 76.07 | 75.10 |

The local errors below use the actual input at each step. They are
not additive. Positive MSE savings favor the live relay.

| Route | First local | Second local | Saved vs private [99%] | Saved vs arithmetic [99%] |
|---|---:|---:|---:|---:|
| D → B SR | 0.004105 | 0.002407 | 0.004374 [0.003363, 0.005427] | -0.004881 [-0.005512, -0.004275] |
| B → D SR | 0.002107 | 0.004348 | 0.003305 [0.002259, 0.004346] | -0.005950 [-0.006738, -0.005220] |
| B → D RS | 0.001956 | 0.004340 | 0.003339 [0.002177, 0.004506] | -0.005916 [-0.006703, -0.005154] |
| D → B RS | 0.004081 | 0.002395 | 0.004630 [0.003639, 0.005630] | -0.004625 [-0.005258, -0.004018] |

Paired order contrast with the law held fixed. A positive difference
favors finishing with MiniLM.

| Law | BD minus DB MSE [99%] | Saved % | Wins | Losses | p | Passed |
|---|---:|---:|---:|---:|---:|---:|
| RS | 0.001291 [0.000291, 0.002295] | 9.65 | 81 | 47 | 0.0016871 | False |
| SR | 0.001069 [0.000107, 0.002064] | 7.97 | 77 | 51 | 0.013368 | False |

## Why cross the roles?

[Study 183](CAL183.md) measured more local error in MPNet than in
MiniLM. MPNet always performed a cyclic shift and MiniLM always
reversed the coordinates. That design could not distinguish difficulty
of the operation from difficulty of reading that model's receiving
state. We now give each model both jobs on the same fresh inputs.

Use D for MPNet and B for MiniLM. Define S(x,u) = (roll(x,3)+u)/√2
and R(x,v) = (reverse(x)+v)/√2. The operands u and v follow the
operation. An order denotes execution from left to right.

| Assignment | First model | Second model | Law | Target with true input x |
|---|---|---|---|---|
| Original | D | B | SR | R(S(x,u),v) |
| Original | B | D | RS | S(R(x,v),u) |
| Crossed | D | B | RS | S(R(x,v),u) |
| Crossed | B | D | SR | R(S(x,u),v) |

Each fixed law therefore has exactly the same target and private
operands in both assignments. Each fixed model order changes law.
The assignments ran sequentially, original first, in separate
restricted processes. The question concerns numerical results.
Timing and process-order effects cannot be separated.

## Fit and qualification

We preserved the 183 Qwen3.5-0.8B HOLO sender, fourth-block features,
256-PC to shared J32 projection and affine decoder. Only Qwen feeds
the relay. The other sender captures are retained for protocol replay.
All models use continuous vectors, with no text tokenization, server
or language generation. The two recipient backbones, their distinct
input cameras, selected first block and original readouts are frozen.

Each new readout uses the same original 1,536 public Study 182 rows
as its predecessor. We regenerated the original coefficients and
required exact bytes. No candidate selection on this draw. MPNet
observes 768 features per state and uses ridge .001. MiniLM observes
384 and uses .03. A readout consumes the receiving slot's live-minus-cut
difference and its cut state, centered and scaled on training data.
One learned affine map produces 16 coordinates. With intercepts, the
native coefficient counts are 24,592 and 12,304 respectively.

All four fits passed the public gate before any new draw. On the 256
original qualification examples the incoming-edge cut tied every pair.
Require at least 65% of coordinate orders correct and at least 10%
less loss than the cut. Each coordinate count is descriptive.

| Model | Law | Correct / 2,048 | MSE | Cut MSE |
|---|---|---:|---:|---:|
| MPNet | Shift | 1,983 | .004734 | 9.192710 |
| MPNet | Reverse | 1,982 | .004716 | 9.198831 |
| MiniLM | Shift | 1,939 | .002835 | .118694 |
| MiniLM | Reverse | 1,942 | .002839 | .119440 |

The very large MPNet cut offsets make cuts weak evidence on their own.
The physical partner substitution and the exact private-only baseline
address that weakness. Public qualification reused development data.
It is separate from the fresh blind trial.

## What identifies the recipient effect?

For every original and crossed run, save first-position states from
each receiving model on the exact decoded input z. Apply both of that
model's fitted heads offline to each state. Each model now has both
private operands under both laws for every subject. Use the correct
operation on z as local target. The upstream Qwen reconstruction error
is excluded from that target. Average over coordinates, both private
operands and both partners for one loss per pair. This is an offline
cross-read of measured states, not additional physical tape trials.
At the second position the arriving message is itself a prediction.
Its error is descriptive because changing the first model changes
the second model's input.

The native comparison preserves each pipeline. Repeat the first-state
comparison with a common ridge penalty at each of .001 and .03, then
with each penalty after a training-only PCA truncation to 768 features
per model. This gives 12,304 fitted readout coefficients per side in
the reduced space. The stored projections, camera dimensions, effective
rank, model weights and computational costs can still differ. The
equal-feature fits are controls on stored states. They did not drive
the live relay. The pinned DeepSeek Flash lead reviewed these issues
before the draw. No private trial data were sent.

## Which part computes the operation?

For fixed features, centering, intercept, training rows and penalty,
ridge regression is linear in its target matrix. Let H be the feature
matrix and let F map a training target to the fitted coefficient
matrix, including its intercept. Fit the concatenated target [X,U]
once. Write the resulting two blocks as Wₓ and Wᵤ. For any fixed
permutation matrix P acting on row vectors,

    F((XP + U)/√2) = (Wₓ P + Wᵤ)/√2.

This is a checkable restriction. A second implementation fits [X,U]
by singular-value decomposition. It checks every original and swapped
coefficient for both native and matched heads against that formula.
The same decomposition gives a local error identity. For each observed
state, let eₓ be the error in estimating z and eᵤ the private-input
error. Then

    MSE(P) = (mean(eₓ²) + mean(eᵤ²))/2 + mean((eₓ P) ⊙ eᵤ).

Only the final cross term changes between permutations on an identical
state. A small difference between S and R is therefore consistent with
small error cross-correlations. The operation is specified by choosing
the head. This design cannot show that a transformer selected the
operation, performed it unaided or learned an instruction language.

## Trial and statistical contract

Draw 256 independent subjects in four equal groups, unit and scaled
sphere inputs, then unit and scaled two-stroke inputs. Scaled radii use
the equal mixture of uniforms [.55,.80] and [1.20,1.45], before Q19
rounding. The sender also captures 256 coordinate half-swaps, excluded
from the relay. Check exact overlap against calibration and prior
draws. After committing sender predictions, draw fresh independent unit
vectors u and v, each shared by adjacent partners. This makes the
128 pairs the inferential units. No coordinate-level independence
assumption is used.

All 44 comparisons use exact upper binomial tails on positive non-tied
pair differences under a fair-sign null. Require p < .05/44 ≈ .001136
plus the registered effect margins. Loss gains use the control mean
as denominator. Ignore differences within 1e−12 after normalization.
The test measures win probability. It does not itself bound mean loss.
Descriptive 99% paired intervals use 20,000 stratified bootstrap draws
and are not simultaneous intervals.

* Ten local comparisons require MiniLM to save 10% of MPNet loss on
  each law under every feature and penalty setting.
* Four one-sided tests ask whether the median paired native shift
  to reversal loss ratio lies strictly between .90 and 1.10 for each
  model. The ratio of means must also lie between .95 and 1.05.
  A failed equivalence gate is inconclusive about an operation effect.
* Each of four routes must beat cuts at each edge, a partner swap
  on the wire, reversed order, exact composition with zero message,
  and omission of the second block. Require at least 10% improvement,
  paired support, and at least 60% paired coordinate orders correct
  on both subject families. A separate arithmetic test per route
  requires the same margin and support. These are 28 comparisons.
* Two order tests ask whether finishing with MiniLM saves at least
  2% for each fixed law against finishing with MPNet.

Exact arithmetic uses z and the identical operands. In either order
the two permutations are orthogonal and the private terms cancel
in the error. Its MSE against the true target is exactly MSE(z,x)/4.
This baseline knows the law and is not an oracle for x.

## Evidence boundary

The [sender](neo-infinity-swap-184-blind.json), [original
relay](neo-infinity-swap-184-relay.json) and [crossed
relay](neo-infinity-swap-184-swap-relay.json) have separate receipts.
A single custodian held the keys locally. Git commits verify record
ordering, not adversarial isolation of the custodian. No second draw,
candidate substitution or update to a backbone or the shared decoder.

The V16 OP166 guest delivered eight Q19 rows per sender loan. The
camera and CPU inference callback consumed the replies. Each relay
owner carried eight J32 messages and both model orders. For each
order, the guest transmitted the first 16-dimensional result together
with the cut result, then the actual altered return from exchanging
partners. The second model consumed the guest replies. The same
guest seeds were used with independent owner pads. Host callbacks
retained neural and arithmetic witnesses. No claim of exclusive tape
custody, reversible host memory, speedup or unbounded reuse follows.

| Event | Commit |
|---|---|
| Qualification and spent-data crossover | `cc42f02` |
| Lock plan, decisions and custodian | `fcea5dd` |
| Bind draw | `7a0bfad` |
| Supplemental scorer, adversarial tests and precision kernel | `e5b1dcb` |
| Seal sender forecasts before private operands | `9edddc1` |
| Bind both relay packets | `e383e74` |
| Seal original relay before crossover | `9bac608` |
| Seal crossed relay before disclosure | `6dddda1` |
| Publish keys and scores | `5638b84` |

## Replay

Use the repository history, NumPy 2.3.5 and the recorded linear algebra
environment. The following checks require no model weights, guest or
server. The saved independent attention receipt comes from CatCAS.
The verification suite checks its code and input bindings. Offline
replay does not rerun the neural backbones.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd tools/qwen35-small-probe/qtape/holo/swap184
python3 -B tests184.py
python3 -B heads184.py
python3 -B study184.py verify
python3 -B independent184.py
python3 -B integrity184.py
```

All four public rehearsal tests and four integrity suites passed.
The integrity suites checked the law and operand bindings, 49 deliberate
receipt, packet and re-sealed array perturbations, and the independent
attention receipt.

## Full registered comparisons

Wins and losses exclude ties. Gain is the relative loss reduction in
percent except for the four equivalence tests, which show sign counts
against the stated boundary. Raw p-values use the .05/44 cutoff.

| Arm | Comparison | W | L | Gain % | p | Decision |
|---|---:|---:|---:|---:|---:|---:|
| common001 | B vs D R | 119 | 9 | 44.16 | 6.0516e-26 | pass |
| common001 | B vs D S | 118 | 10 | 43.56 | 7.2716e-25 | pass |
| common030 | B vs D R | 128 | 0 | 76.33 | 2.9387e-39 | pass |
| common030 | B vs D S | 128 | 0 | 76.24 | 2.9387e-39 | pass |
| equal001 | B vs D R | 126 | 2 | 52.45 | 2.4265e-35 | pass |
| equal001 | B vs D S | 125 | 3 | 51.98 | 1.0275e-33 | pass |
| equal030 | B vs D R | 128 | 0 | 76.38 | 2.9387e-39 | pass |
| equal030 | B vs D S | 128 | 0 | 76.29 | 2.9387e-39 | pass |
| native | B vs D R | 125 | 3 | 50.16 | 1.0275e-33 | pass |
| native | B vs D S | 121 | 7 | 49.72 | 2.9453e-28 | pass |
| B | lower | 115 | 13 | — | 6.9976e-22 | pass |
| B | upper | 108 | 20 | — | 4.2943e-16 | pass |
| D | lower | 111 | 17 | — | 2.1262e-18 | pass |
| D | upper | 107 | 21 | — | 2.2379e-15 | pass |
| D → B SR | arithmetic | 3 | 125 | -65.44 | 1 | fail |
| D → B SR | first_cut | 128 | 0 | 91.05 | 2.9387e-39 | pass |
| D → B SR | mutation | 127 | 1 | 48.75 | 3.791e-37 | pass |
| D → B SR | omitted | 128 | 0 | 88.79 | 2.9387e-39 | pass |
| D → B SR | private | 107 | 21 | 26.17 | 2.2379e-15 | pass |
| D → B SR | reverse | 128 | 0 | 89.79 | 2.9387e-39 | pass |
| D → B SR | second_cut | 128 | 0 | 89.79 | 2.9387e-39 | pass |
| B → D SR | arithmetic | 0 | 128 | -79.77 | 1 | fail |
| B → D SR | first_cut | 128 | 0 | 76.69 | 2.9387e-39 | pass |
| B → D SR | mutation | 127 | 1 | 47.02 | 3.791e-37 | pass |
| B → D SR | omitted | 128 | 0 | 87.57 | 2.9387e-39 | pass |
| B → D SR | private | 97 | 31 | 19.77 | 2.078e-09 | pass |
| B → D SR | reverse | 128 | 0 | 88.68 | 2.9387e-39 | pass |
| B → D SR | second_cut | 128 | 0 | 99.85 | 2.9387e-39 | pass |
| B → D RS | arithmetic | 2 | 126 | -79.32 | 1 | fail |
| B → D RS | first_cut | 128 | 0 | 78.60 | 2.9387e-39 | pass |
| B → D RS | mutation | 128 | 0 | 47.65 | 2.9387e-39 | pass |
| B → D RS | omitted | 128 | 0 | 87.74 | 2.9387e-39 | pass |
| B → D RS | private | 100 | 28 | 19.98 | 5.4757e-11 | pass |
| B → D RS | reverse | 128 | 0 | 88.80 | 2.9387e-39 | pass |
| B → D RS | second_cut | 128 | 0 | 99.85 | 2.9387e-39 | pass |
| D → B RS | arithmetic | 4 | 124 | -62.01 | 1 | fail |
| D → B RS | first_cut | 128 | 0 | 91.49 | 2.9387e-39 | pass |
| D → B RS | mutation | 128 | 0 | 49.06 | 2.9387e-39 | pass |
| D → B RS | omitted | 128 | 0 | 88.96 | 2.9387e-39 | pass |
| D → B RS | private | 110 | 18 | 27.70 | 1.3271e-17 | pass |
| D → B RS | reverse | 128 | 0 | 89.80 | 2.9387e-39 | pass |
| D → B RS | second_cut | 128 | 0 | 89.61 | 2.9387e-39 | pass |
| RS | DB vs BD | 81 | 47 | 9.65 | 0.0016871 | fail |
| SR | DB vs BD | 77 | 51 | 7.97 | 0.013368 | fail |

## Costs and fidelity


| Job | Boots | Returns | Loans | Epochs | Serial in/out bytes | Peak bytes | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| blind | 18 | 8 | 64 | 64 | 717056 / 104640 | 1737875456 | 125.33 |
| relay | 42 | 32 | 320 | 1600 | 13866240 / 2573760 | 460226560 | 161.06 |
| swap-relay | 42 | 32 | 320 | 1600 | 13866240 / 2573760 | 460263424 | 163.54 |
| precision | 0 | 0 | 0 | 0 | 0 / 0 | 457863168 | 71.37 |

Serial counts exclude outer framing. Boot counts include ten startup
checks per primary job. Job times cover CatCAS accounting windows
only. The sender counted 520 Qwen steps including eight checks.
The 72 occupied owners completed 704 loans in 3,264 epochs and
9,792 proposal rounds. Each used 8,192 active bytes of a 16,384-byte
tape. No OOM, pressure or swap was recorded. CPU jobs had a 6 GiB
high threshold and 8 GiB hard limit.

The independent scorer verified 44 tests and 32 route/control cells.
Maximum absolute coefficient difference across 20 readouts was 2.822e-12.
Maximum linear wire replay discrepancy was 3.186e-14. The binary64 attention
reference recomputed 4096 receiving inputs and their edge-cut states.
Maximum absolute discrepancy against recorded float32 states was 3.723e-06.
