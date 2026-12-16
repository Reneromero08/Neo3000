# NEO 181 · Can one frozen receiver answer two late questions from either sender?

**CatCAS · 16 December 2026 · Checkpoint 2**

[Locked protocol](../tools/qwen35-small-probe/qtape/holo/qual181/PROTOCOL.md) ·
[Calibration](neo-infinity-qual-181-analysis.json) ·
[Blind results](neo-infinity-qual-181-result.json) ·
[Independent counts](neo-infinity-qual-181-independent.json) ·
[Analytic control](neo-infinity-qual-181-mechanism.json) ·
[Reader receipts](neo-infinity-qual-181-predict.json)

## Why change the receiver?

[Study 180](CAUSAL180.md) found that changing values reversed rankings
without changing answer signs. The pinned DeepSeek methods review suggested
qualifying both operations separately, changing one input at a time and
retaining a static control. It saw no new test inputs or answers.
We reused 180 only for diagnosis. The thresholds for that diagnosis
are [here](../tools/qwen35-small-probe/qtape/holo/qual181/DIAGNOSIS.md).

### 1. Qualify MPNet with direct access

The two worlds in each pair share the four signed query probes. We
asked for direction and agreement by the odd and even contrasts of
one scalar Dw. With 128 pairs and 256 images the counts were

| Message available to MPNet | Direction rank | Agreement rank | Correct signs D / A | Both worlds correct when truth flips D / A |
|---|---:|---:|---:|---:|
| Qwen J lifted after four blocks | 67 | 63 | 139 / 131 | 0 of 65 / 0 of 77 |
| True camera from entry | 78 | 64 | 116 / 128 | 3 of 65 / 4 of 77 |
| True camera after four blocks | 71 | 60 | 139 / 131 | 0 of 65 / 0 of 77 |
| Incoming edge cut | 0 | 0 | 127 / 119 | 0 of 65 / 0 of 77 |

The old instrument failed even with direct access. Its failure cannot
diagnose the adequacy of J alone. The original and cut responses were
recovered to 9.10 × 10⁻¹¹ maximum absolute error. Every cut pair tied.

### 2. Localize the concentration

One pair contributed 63.42% of the squared scalar differences between
worlds. With a direct camera from entry the largest share was 11.56%.
As an exploratory check we traced the most extreme J pair in each
half (zero-based 6 and 102) backward through the network. Their combined
share of squared Euclidean query differences rose as follows.

| Zero-based layer | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Share in % | 2.0 | 5.1 | 13.2 | 28.4 | 62.9 | 77.4 | 89.6 | 81.1 |

The exceptional separation already exists before Dw. These are
outcome-selected trajectories. They do not establish a unique origin.
Median separation actually fell from 0.0498 to 0.0146.

On pairs 1–64 the largest local incoming K/V sensitivity was layer 6,
head 1, with 4.29% of total local squared change. On pairs 65–128
mixing that head halfway with its partner moved the largest scalar
energy share from 53.84% to 53.61%. Comparison head 4 gave 55.17%.
Direction ranks moved from 40/64 to 39/64, agreement stayed at 34/64.
These are partial interventions. Neither isolates a necessary head.

### 3. Retain all 768 terminal coordinates

[Full capture](neo-infinity-qual-181-diagnose.npz) contains all four
routes, 256 images, four queries each. The diagnostic ridge fit only
the first 64 pairs, centered using the training mean, with penalty
0.01 times the mean Gram diagonal. On the remaining 64 pairs its
direction / agreement ranks were 23 / 25 from J, 29 / 28 from entry,
37 / 29 from late camera and 0 / 0 after the cut. No route passed.
This excludes a rescue by this probe. Nonlinear or differently accessed
information could remain. No diagnostic fit entered the blind reader.

### 4–5. Supply an explicit instruction and train a small receiver

After the unchanged J32 decoder produces z, feed the 32 products
(4zᵢuᵢ, 4zᵢvᵢ) into two eight-unit branches with activation h + h².
A learned logistic gate mixes both branch outputs to produce one scalar.
Its four continuous inputs come from noisy opposite prototypes in
random order. This makes operation identification intentionally easy.
The desired margins are 4(x·u) and 16(x·u)(x·v). The branch structure,
input products and weak initial gate orientation favor these functions.

[550 parameters](neo-infinity-qual-181-freeze.json), 4,400 bytes in
binary64, were fitted on 768,000 synthetic examples only. On a separate
development draw the signs were right 1,023/1,024 for each task and the
ranks 512/512 and 511/512. Duplicate delivery of 256 archived Study 179
messages matched the historical decoded vectors exactly over 192 loans.
On those two-stroke objects ranks were only 90/128 and 68/128, warning
that clean-input proficiency need not survive decoding. See the
[preflight failures](../tools/qwen35-small-probe/qtape/holo/qual181/INCIDENT.md)
for a publication error and a moving-revision check during calibration.

### 6. Freeze and transfer

Qwen3.5-0.8B HOLO and MPNet each processed the same 768 Q19 objects,
without tokens, vocabulary lookup or text generation. Each sender uses
a four-block representation and its own fixed map into J32. MPNet had
already been aligned to Qwen with 2,048 paired anchors. It is a second
sender with prior alignment, not a zero-shot unaligned model. Both use
the same 43,952-parameter frozen decoder and identical new receiver.
The largest dense projection differences were 3.88 × 10⁻⁸ for Qwen
and 2.60 × 10⁻⁸ for MPNet. The Qwen path checked four anchors before
and after. No model server was used.

## 7. Blind V16 confirmation

**The shared receiver passed on signed attributes and failed to
generalize to two-stroke images.** One learned interface conditionally
uses both senders' representations. Its behavior is almost entirely
reproducible with explicit arithmetic. There is no evidence here that
either transformer acquired an instruction-following circuit.

[Protocol](../tools/qwen35-small-probe/qtape/holo/qual181/PROTOCOL.md)
0ca0a66 preceded the image commitment 83c14c5. Both J streams were
committed at c4f397a before drawing instructions, axes and owner pads
(4c17c55). The CatCAS sender was denied both old receiver files. The
reader was denied the original cue packet. Forecasts were sealed at
318e590 before opening 180318d. Separate processes, one trusted local
custodian holding untracked keys. Git order is auditable but cannot
prove key secrecy or independent custody. No panel replacement or
threshold changes. Both senders share the worlds, questions and decoder.

Each count below is direction / agreement. Rank scores order two worlds
by the requested continuous margin. Intervals are descriptive 95% Wilson.
Singles score each image. Joint requires both signs correct on pairs
whose true signs differ. The last column requires both instructions
correct for one image when their true signs are opposite.

| Sender and panel | Ranks | Rank intervals (%) | Singles | Joint | Opposite requests |
|---|---:|---:|---:|---:|---:|
| Qwen attributes | 215 / 197 of 256 | 79.0–88.0 / 71.4–81.7 | 427 / 390 of 512 | 81/122 · 79/129 | 181/247 |
| MPNet attributes | 199 / 178 of 256 | 72.2–82.4 / 63.6–74.8 | 409 / 353 of 512 | 79/122 · 56/129 | 160/247 |
| Qwen strokes | 95 / 82 of 128 | 66.0–81.0 / 55.5–71.9 | 186 / 156 of 256 | 36/62 · 16/56 | 63/120 |
| MPNet strokes | 98 / 80 of 128 | 68.5–83.1 / 53.9–70.4 | 179 / 152 of 256 | 27/62 · 14/56 | 67/120 |

### Selectivity and controls

| Primary intervention | Qwen ranks D / A | MPNet ranks D / A |
|---|---:|---:|
| Live | 215 / 197 | 199 / 178 |
| Replace branch 0 with partner | 41 / 199 | 58 / 177 |
| Replace branch 1 with partner | 215 / 57 | 198 / 79 |
| Restore | 215 / 197 | 199 / 178 |
| Remove first axis | 119 / 130 | 112 / 123 |
| Remove second axis | 214 / 124 | 200 / 124 |
| Rotate J coordinates | 140 / 123 | 107 / 111 |
| Other instruction | 137 / 131 | 130 / 129 |
| Swap subjects | 41 / 59 | 57 / 78 |
| Constant input | 0 / 0 | 0 / 0 |
| Linear decoder arithmetic | 194 / 186 | 200 / 181 |
| Nonlinear decoder arithmetic | 214 / 197 | 200 / 178 |
| True camera arithmetic | 256 / 256 | 256 / 256 |

Both requested signs were correct on 381/512 Qwen and 325/512 MPNet
objects, versus 224 and 212 with a neutral gate and 314 and 261 with
rolled instructions. The intended swaps changed rank correctness on
239–249 of 256 pairs, the other swaps on 7–17. Restoration was exact.
Mean gate weight on the intended branch was 0.921. Swapping a dominant
branch mechanically tends to reverse a ranking. The more informative
controls are correct answers under opposing requests and the effect of
removing an axis. The second axis matters selectively for agreement.

All 20 primary one-sided sign tests cleared the fixed Bonferroni
threshold 0.05/40 = 0.00125. Maximum unadjusted p was 1.12 × 10⁻⁵.
The roll couples four pairs. The [supplement](../tools/qwen35-small-probe/qtape/holo/qual181/SENSITIVITY.md)
committed before the instruction draw aggregated each complete block
and repeated the 40 tests. Maximum primary p was 3.09 × 10⁻⁵. Tests
condition on nonzero differences and require exchangeability of their
signs under the null. This is a dependence check on the same observations.
Both stress cells failed family and utility. Agreement joint rates
were 28.6% and 25%, below 35%. MPNet agreement singles were 59.4%,
below 60%. Against the wrong request, agreement p was 0.0598 and 0.0249.

### What the positive result actually requires

A fixed sign test of the code against (+1, −1, +1, +1) identified 768/768
requests. Using that test to select the requested formula on decoded z
reproduced **1,534/1,536** rankings and **3,064/3,072** individual signs
across all cells. The learned network gained one primary ranking on
Qwen and lost one on MPNet. It tied arithmetic on both stress panels.
The simpler linear reconstruction even won both MPNet primary ranks
by count. The experiment offers no advantage over explicit calculation.
Continuous inputs still carry an intentionally encoded binary request.

In an [additional check after opening](neo-infinity-qual-181-stress.json)
we substituted true x for z with the same network and instructions.
All 768 objects passed both signs and all 384 pairs passed both rankings.
On two-stroke decoded arithmetic the first axis alone flipped for 50
Qwen objects, the second alone for 51. MPNet counts were 51 and 54.
Both axes flipped together on another 20 and 25, preserving agreement.
Exactly one flip explains all 101 and 105 arithmetic agreement errors.
Mean decoded cosine fell from 0.830 to 0.649 for Qwen and 0.739 to
0.612 for MPNet. This locates a failure before the final operation.
It does not distinguish loss in the camera, alignment, J bottleneck
or shared decoder. The panel is now spent.

### Tape and numerical audit

The V16 OP166 guest carried both binary64 J streams and the late
instructions. Host CPU callbacks decoded and scored the received bytes
during the live exchange. The host retained buffers. The network was
not executed inside the guest. The 58 reader boots include 48 occupied
test owners and 10 attachment checks. A separate dictionary replay
verified 576 loans, 2,880 epochs, 8,640 proposal rounds, transmitted
and received hashes, individual owner returns and outer tape hashes.
Accounted loan traffic was 24,959,232 bytes in and 4,632,768 bytes out.
The sender and reader peaked at 1,684,946,944 and 94,420,992 bytes,
respectively, without swap, high-limit events or OOM. No speed,
memory-saving, unbounded-computation or tape-necessity claim.

A second neural implementation agreed within 3.56 × 10⁻¹⁵ on the same
decoded inputs. A [separate decoder replay](neo-infinity-qual-181-decoder-check.json)
verified the original weights by hash in memory and recomputed all
1,536 rows plus rotated controls. Maximum scalar error 5.33 × 10⁻¹⁵,
zero sign differences. The independent scalar scorer reproduced
all four tables of counts and 40 exact paired tests. Its first launch
resolved a same-named historical diagnostic module. Moving the local
import ahead of historical path setup fixed that verifier. No change
to the registered scorer, fixtures or sealed forecasts.

### Reproduce from Neo3000

Use NumPy 2.3.5, one BLAS thread and the original Git ancestry. The
following commands require neither models nor guest boots.

~~~sh
cd tools/qwen35-small-probe/qtape/holo/qual181
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B test181.py
python3 -B tamper181.py
python3 -B blind181.py verify
python3 -B independent181.py
python3 -B mechanism181.py
python3 -B stress181.py
~~~

For an additional end-to-end decoder check, run
`python3 -B decoder_check181.py catcas` with authorized SSH access or
supply the historical frozen fit via stdin in `stdin` mode. No weights
are committed. Sender archives are required to regenerate the original
model representations. Offline verification begins at the sealed sender
outputs. The receipt digests and ordered Git history provide integrity
checks within this trust boundary.

**Next discriminating experiment.** On spent images compare the
true camera, sender hidden states, pre-alignment features and J32 at
fixed supervision and capacity. Measure projection errors separately
on each axis. Freeze the first intervention that rescues both on
calibration, then test fresh two-stroke scenes against the same coded
arithmetic baseline. Keep general shared J-space communication open.
