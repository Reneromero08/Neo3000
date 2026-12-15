# NEO Relay

**Directional transfer between frozen Qwen instances through reversible projections and an orthogonal map**

CatCAS / Neo3000 | Technical report 01 | 15 December 2026 | Evidence snapshot `7faac02`

### Abstract

Can one model instance convey a direction to another without text? We tested two sequential instances of the same Qwen3.5-0.8B BF16 checkpoint on a synthetic steering task. A received a goal direction. B received a private heading and a continuous signal derived from A. A QEMU guest used borrowed memory to compute 36 projections per message. Host code compressed those measurements to eight coordinates, aligned the two frames and decoded the resulting action. The checkpoint stayed frozen. The interface used paired anchors and supervised training.

The first test failed. On new angles, averaging over eight rotations of B's private heading reached the specified threshold exactly. Six of eight bearing blocks fell within 22.5°. The geometric decoder matched this count and achieved lower mean error. Disabling guest writes reduced performance to one block. Replacing the alignment with the identity reduced it to zero.

<!-- figure overview -->

### What the results support

| Question | Finding | Boundary |
| --- | --- | --- |
| Did the archive preserve the pilot? | 29.9037% smaller, matching decoded SHA-256 | Stored file size only |
| Did continuous inference run? | Six distinct inputs, identical 6,144 FP32 outputs across loaders | Single-position hidden states |
| Did V12 return borrowed bytes? | Projection and final tape checks passed | Specified guest region and bus |
| Did the signal carry direction? | 6/8 with the trained neural interface | Small, ordered, same-checkpoint task |
| Did V13 steer subsequent inference? | Eight stored decisions routed correctly | Replay only |

**Main qualification.** The original presentation order admits a perfect position-only solution at the chosen tolerance. We found no such lookup in the prediction code. The protocol did not exclude it by design. Sections 7 to 10 quantify the exposure and describe a replacement that has passed offline tests. A new blinded neural replication remains outstanding.

## 1. Experimental question and custody

### Inputs and information boundaries

Let u(t) = (cos t, sin t). For goal g and heading h the target is u(g - h), expressed as forward and left components. Either input alone leaves the relative angle undetermined when the other angle is free. No answer text, answer list, vocabulary logits or shared KV cache crossed the interface.

| Participant | Observes | Produces |
| --- | --- | --- |
| Sender worker A | One continuous goal observation per call | 1,024 final hidden values |
| V12 guest | Centered, normalized state and a read-only bank | 36 signed sums and branch evidence |
| Host adapter | Sums, fitted bases, anchor pairs, B's sensor map | Eight coordinates, then a 1,024-vector |
| Receiver worker B | Adapted goal plus a private heading embedding | 1,024 final hidden values |
| Trained readout | B's response | Two continuous action components |
| Scorer | Both ground-truth angles and predictions | Errors and control comparisons |

The sender process closed before the receiver process opened. Both ran on the same machine with the same weights. A trusted Python coordinator generated the two angles, supplied the maps, carried calibration data, scheduled trials and scored them. The processes did not independently negotiate a protocol. The eight numbers describe the variable message after calibration. They exclude the banks, stored examples, sensor maps, software, calibration traffic and metadata.

### Evidence chronology

| Implementation | Stage | Decision |
| --- | --- | --- |
| `f0e34f1` | Weight calibration | Two tape seeds agree, disabled route changes |
| `57bb6de` | Continuous loader comparison | Distinct inputs, parity and reset passed |
| `c7c9d5e` | Panel A, single view | Failed cosine and count requirements |
| `e2e6ec3` | Panel B, rotation average | Passed at the exact count boundary |
| `2e01821` | V13 external witness | Routed saved Panel A actions |

Panel A motivated the rotation rule. Retrospective averaging on A was exploratory. B used distinct angles, retained the fitted geometry and reused the training design. Git preserves this sequence locally. It supplies no third-party timestamp or independent preregistration. This report reanalyzes saved data and introduces no new model observations.

## 2. Lossless storage and continuous inference

### What was compressed

The input was a complete GGUF file, including metadata. HOLO v1 partitions it into 1 MiB blocks and chooses the shortest level-3 Zstandard frame per block. The candidates are the original bytes, even and odd byte planes, and one bit of cyclic left rotation per little-endian 16-bit word followed by the same split. The inverse interleaves the planes and rotates right. These are byte permutations and bit permutations. No floating-point value is estimated.

| Quantity | Value | Verification boundary |
| --- | --- | --- |
| Original GGUF | 1,516,744,736 B | Independently pinned input digest |
| Indexed HOLO | 1,063,182,585 B | Archive digest and ledger |
| Difference | 453,562,151 B | 432.5506 MiB per stored copy |
| Header and index | 53,595 B | 56 + 1,447 × 37, included above |
| Blocks by mode | 10 / 4 / 1,433 | Plain / split / rotated split, HOLO.md |
| Reduction | 29.9036575% | 100 × (1 - archive / original) |

The reader verifies the extent, block sizes, individual decoded digests and the SHA-256 of all reconstructed bytes against a separately pinned original. Both files were retained. Without a matched whole-file Zstandard comparison, the incremental compression attributable to the transforms is unknown. Generalization to other checkpoints and quantizations remains untested.

### Loader parity

A bounded seekable stream supplied the archive bytes to the CPU loader. Both loaders materialized dense tensors with memory mapping disabled. Six Gaussian FP32 observations of width 1,024 used NumPy seed 120815 and standard deviation 0.02. Each worker repeated the first input after a reset. Both six-row output byte strings had the same digest. The repeats passed exact numeric equality. Only digests of the hidden tensors are archived.

The probe cleared model memory per observation and supplied one embedding at position zero through `llama_batch.embd`. It ran the 24 layers through final RMS normalization and cut the graph before the vocabulary projection. The API still uses a sequence slot. No tokenizer call or token ID was required for these observations. The experiment did not decode text or test multi-step language quality.

### Loading cost

One dense then indexed comparison measured 1.833 s and 26.713 s to readiness, excluding archive preflight. The indexed path served 23,464 reads totaling 1,537,627,008 decoded bytes. Peak child RSS across this pair was 1,597,868 KiB. A paired maximum cannot identify a memory difference. No VRAM comparison was performed.

## 3. Reversible projection on the V12 guest

### Arithmetic invariant

The registered projection leaf `0x4e454f0c` ran head 200 under OP 44. It accepts 1,024 finite binary32 inputs and four rows of 1,024 BF16 operands. Index i contributes to lane i mod 16. For each row, lane state belongs to the ring of integers modulo 2^576. Define D as the vector of signed, scaled product sums per lane and F as summation of lanes for each output row.

```
Loan start       T                output = 0
First fold       T                output = -F(T)
Scatter          T + D            output unchanged
Second fold      T + D            output = F(T + D) - F(T) = F(D)
Inverse scatter  (T + D) - D = T  output retained separately
```

Addition is modular. Linearity cancels the unknown initial contents. The inverse reverses the traversal and product signs. The identity addresses the auxiliary-memory return condition [3]. It holds for any initial bit pattern under the stated arithmetic, correct addressing, non-aliasing and uninterrupted execution. It is an algebraic argument for the update rule. There is no machine-checked proof of the compiler, guest, host or device stack.

Binary32 and BF16 products are integral multiples of 2^-282. The unsigned significand product is below 2^32 and the largest alignment shift is 506 bits. The magnitude of a 1,024-term sum in scaled units is below 2^548, inside signed 576-bit range. Exactness ends at the integer sums. Conversion to floating point, BF16 anchor rounding, PCA and regression introduce their own numerical effects.

### Evidence of use and return

The loan was 16 lanes × 4 rows × 18 limbs × 4 bytes = **4,608 bytes** within a 16,384-byte guest tape. Head 200 used a separate 288-byte output buffer. The projection checked pre/post hashes before publishing the winner. The router checked the final tape including the eight-word bus. The controller recomputed a trace and compared every emitted sum against an integer oracle. The controller retained classical operands and evidence.

Calibration used four mixed-QKV rows at GGUF byte offset 519,689,120. Row four served as the input. Nine identical four-row groups exercised the wiring. Seeds 17 and 293 agreed. The first group returned (-0.001549, -0.019272, -0.025358, 1.212834), rounded here. Suppression produced zeros and changed OP 45 to OP 43. The live message replaced eight groups with anchor rows.

Read-only weights stayed outside the loan. A fresh guest boot could reuse the same seed. These checks concern guest bytes during a program. They do not establish persistent model residency, restoration of allocator or CPU state, or a lower total space bound.

## 4. The learned communication interface

### From hidden state to an eight-dimensional signal

Three independent 2 × 1,024 Gaussian maps A, B and H used seed 131215 and standard deviation 0.02. They encode the sender's goal, the receiver's calibration goal and the private heading. Each frame used the same 32 ordered angles spaced by 11.25°. A shared angular correspondence therefore entered during training.

In each frame, subtract the mean anchor hidden state and normalize to unit length. Form a bank W with the 32 normalized anchors rounded to BF16 and four archived QKV rows. For a normalized query x, the raw profile is x Wᵀ. Center and standardize each profile component using training statistics, with a scale floor of 10^-8. Project onto the first eight right singular vectors of the standardized training matrix. The two frames fit these bases separately. The anchor component follows the relative representation principle [2].

The live sender obtained its profile from nine guest operations. The host converted the 36 sums and computed the eight-coordinate message. Training used direct arithmetic. These QKV rows acted as measurement vectors on a final hidden state. This experiment did not replace Qwen's internal layer-zero matrix multiplication.

### Orthogonal alignment

Let X and Y be the paired 32 × 8 training coordinates in A and B. The orthogonal least-squares problem has the following solution [1].

```
minimize ||X R - Y||_F² subject to Rᵀ R = I
Xᵀ Y = U S Vᵀ                   R = U Vᵀ
```

The solver allowed reflections. The recorded Frobenius defect of RᵀR was 4.01 × 10^-15. This measures orthogonality only. Alignment quality requires held-out behavior. The sender's anchor digest, map digest, receiver bank and training hidden-state digest agree across panels.

### Fitted input and output maps

A ridge adapter D learned to reconstruct B's sensor inputs from Y. The receiver input was (D(mR) + u(h) H) / √2 for message m. A second ridge model read two action components from B's hidden state. Its 576 training examples covered the Cartesian product of 24 goal angles and 24 headings, in 15° steps. Neither Qwen instance received a parameter update.

For centered targets T and standardized design Z with n rows, each fit used Zᵀ(ZZᵀ + λI)^-1 T with λ = 0.002 ||Z||_F² / n. Input scale had a floor of 10^-6. Prediction restored the target mean. The result depends on supervised labels, shared ordered anchors and a task-specific sensor model.

## 5. Outcomes against the prespecified criteria

For a predicted two-vector p and unit target y, similarity was p·y / max(||p||, 10^-9), clipped to [-1, 1]. The angular score was its arccosine in degrees. A hit required at most 22.5°. MSE averages squared error over both coordinates and all trials. Very small vectors receive a numerical floor. Their resulting angle is a scoring convention.

The original requirements were mean cosine at least 0.8, at least 48 hits in 64 cells, a cosine margin of at least 0.4 over five designated controls and a whole-message permutation fraction below 0.01. The follow-up also required gains in cosine and count over its own single views. The offline audit checks that extra condition. Neither the geometric decoder nor QKV masking entered the margin.

| Panel / route | Hits | Cosine | Mean ° | Worst ° | MSE |
| --- | --- | --- | --- | --- | --- |
| A / neural, single | 35 | 0.73806 | 33.05019 | 157.56741 | 0.22288 |
| A / geometry | 56 | 0.96939 | 11.00698 | 29.30621 | 0.03061 |
| B / neural, single | 29 | 0.75860 | 33.26472 | 169.20829 | 0.24578 |
| B / neural, averaged | 48 | 0.92533 | 18.52066 | 49.87138 | 0.09432 |
| B / geometry | 48 | 0.93060 | 17.08670 | 45.98804 | 0.06940 |
| B / masked QKV | 32 | 0.93065 | 18.78586 | 35.11001 | 0.07596 |
| B / writes off | 8 | 0.00000 | 90.00000 | 163.94010 | 0.54711 |
| B / identity | 0 | -0.36634 | 117.27479 | 174.23873 | 1.14730 |
| B / wrong pairs | 0 | 0.00521 | 89.68029 | 112.91057 | 0.84752 |
| B / shifted message | 0 | -0.03577 | 91.45405 | 113.17851 | 0.79544 |
| B / shifted heading | 0 | 0.03577 | 88.54595 | 139.87138 | 0.76166 |
| B / linear input | 0 | 0.00000 | 90.00000 | 90.39135 | 0.50000 |

**Table 1.** Hits are out of 64 cells. Panel B's neural and linear controls use the same rotation average unless labeled single. Geometry computes the action directly. The margin controls were suppression, two re-pairings of stored outputs, wrong anchor pairs and linear input. Identity used the unchanged eight coordinates. Wrong pairs shifted B's 32 training anchors by eight positions. Masking replaced four measurements by their training means without refitting.

### Decision and effect sizes

Panel A failed both primary performance thresholds. Panel B passed, with zero surplus hits and cosine margin 0.88956 over the designated controls. Its paired change from single views was +19 cells, +0.16673 cosine and -14.744° mean error. Comparing the two panels directly confounds the new angles with the new readout.

Suppression removed all between-message variation at each fixed heading. This supports a dependency on guest writes in this path. It cannot distinguish reversible arithmetic from ordinary arithmetic computing the same sums. The compact decoder matched the hit count and reduced mean error by 1.434°.

## 6. Why 48 cells mean six bearings

### The rotation average projects onto one harmonic

Write the raw two-component response as a complex number z(i,j). Index i selects the goal. Index j selects a heading separated from its neighbor by Δ = π/4. B averages eight private rotations after undoing each rotation. With all indices modulo eight,

```
a(i,j) = (1/8) Σ_k z(i,j+k) exp(+ikΔ)
       = exp(-ijΔ) (1/8) Σ_l z(i,l) exp(+ilΔ).
```

The true action rotates by the same factor exp(-ijΔ). Therefore the angular error of the averaged response is constant within each block. The largest measured within-block spread was below 10^-10 degrees. Each block contributes either zero or eight hits. There are eight bearing blocks, all from one deterministic ring. Random sampling and independence across blocks were never established.

| Block | Goal | Raw hits | Raw MAE | Average | Geometry | Masked |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 27.855° | 4 | 44.163° | 23.179° | 22.058° | 23.031° |
| 1 | 72.855° | 1 | 52.058° | 49.871° | 45.988° | 35.110° |
| 2 | 117.855° | 6 | 17.230° | 7.204° | 5.657° | 0.366° |
| 3 | 162.855° | 3 | 29.740° | 20.296° | 25.470° | 29.651° |
| 4 | 207.855° | 6 | 18.433° | 14.882° | 8.826° | 14.934° |
| 5 | 252.855° | 3 | 33.851° | 10.784° | 12.773° | 11.923° |
| 6 | 297.855° | 3 | 29.584° | 7.611° | 15.887° | 24.294° |
| 7 | 342.855° | 3 | 41.058° | 14.338° | 0.035° | 10.977° |

**Table 2.** Panel B, degrees. Raw hits and raw mean absolute angular error summarize eight individual headings. The last three columns give the block error after averaging, direct geometry, and masking the four weight readings. All eight block means improved over the corresponding raw mean. The neural and geometric routes missed different blocks.

<!-- figure blocks -->

### Sensitivity to angular tolerance

At 20°, 22.5° and 25°, the averaged neural route passes 5, 6 and 7 blocks respectively. Only 22.5° was the original threshold. The change from 22.5° to 25° moves block 0 across the boundary. No 64-trial binomial confidence interval is justified. An isolated request would require eight receiver evaluations. Sharing work across an entire ring conceals that per-request cost.

## 7. Order leakage and the choice of null

### A perfect score is possible with no message

Both panels used g(i) = 45°(i + α) and h(j) = 45°(j + β) for i,j from 0 to 7. The target therefore has angle 45°(i - j) + 45°(α - β). A function of position alone can emit the angle 45°(i - j). It does not require either offset.

| Panel | α | β | Constant signed target offset | Position-only hits |
| --- | --- | --- | --- | --- |
| A | 0.370 | 0.730 | -16.200° | 64/64 |
| B | 0.619 | 0.293 | +14.670° | 64/64 |

**Table 3.** Retrospective adversarial control. Both absolute offsets fall below 22.5°. Panel B's target angles are also only 0.330° from the nearest 15° training action. Distinct held-out inputs still sample a densely covered transformation.

The inspected receiver passes a vector into a reset worker. No row index appears in that input, and the same presentation order with writes off produced only eight hits. The construction establishes a vulnerability in the benchmark available to a position-aware procedure. It does not demonstrate that the recorded receiver used that information.

<!-- figure offset -->

### What 2 in 40,320 measures

For each bijection of eight whole response blocks to eight target blocks, recompute mean cosine across all headings. Include the identity. Count ties within 10^-12. In each panel exactly 2/40,320 assignments equaled or exceeded the recorded score. In B, swapping blocks 1 and 2 improved cosine from 0.92533 to 0.94408. The recorded alignment was second among those assignments.

Exact enumeration removes Monte Carlo noise. A statistical test still requires a defensible symmetry of the null distribution [4]. The ring was fixed and ordered. If the allowed reassignments instead preserve circular order and vary only the global starting phase, the observed alignment ranks first of eight shifts in both panels. The descriptive tail is 1/8. These are different comparison sets.

The original gate used all permutations and passed its arithmetic check. Neither tail establishes the probability of general communication, rules out the position shortcut, or quantifies generalization to a population of models. The original failure also had a 2/40,320 tail.

## 8. What can a smaller decoder recover?

### A matched algebraic alternative

The geometry control maps D(mR) back through the pseudoinverse of B, normalizes the resulting direction and rotates it by the negative private heading. Its mean error was 11.007° on A and 17.087° on B. It used the same sender and learned translation, bypassing the receiver's Qwen forward pass and action readout. The stored control has access to the two terms separately.

There is also a constructive decoder for their sum in real arithmetic. The targets of D all lie in the row span of B. Ridge regression outputs linear combinations of centered targets plus their mean, so D(mR) = vB for some two-vector v. Stack the two rows of B above the two rows of H to form C. For receiver input x,

```
x = (vB + u(h)H) / √2            √2 x C⁺ = [v, u(h)]
```

The regenerated C has singular values 0.66207, 0.63731, 0.62316 and 0.61224. Its condition number is 1.08139. A fixed linear projection followed by normalization and a two-dimensional rotation thus suffices in exact arithmetic given the maps. Quantization of x to FP32 and the unavailable per-request input bytes preclude a claim of measured numerical equivalence for this proposed control.

<!-- figure sensitivity -->

### Why the linear baseline is weak

Each training input has additive form b(i) + h(j), while the response requires products between the two directions. For a balanced Cartesian product of full circles, the targets sum to zero within every row and column. Consequently the feature-target cross product vanishes, even after centering and feature scaling. Linear ridge returns zero in exact arithmetic. Panel B's averaged linear output norms were below 7 × 10^-12. An interaction-aware control is essential.

### Does the weight block help?

Removing the four QKV measurements reduced B's hits from 48 to 32 but improved cosine from 0.92533 to 0.93065 and worst error from 49.87° to 35.11°. On A the masked decoder also scored two more hits. These mixed signs preclude a general benefit claim. A new comparison should separately refit each feature set and retain a matched random-row control.

## 9. Independent checks of the saved signals

### Decoder using only the transmitted coordinates

We performed a post hoc retrieval analysis with a different information budget. Use Panel A's eight saved messages, labeled with their actual goal angles, as a reference library. For each anonymous Panel B message, return the bearing of the closest reference in ordinary Euclidean distance in the sender's eight-dimensional space. The lookup receives no test angle, heading, trial number, model output or receiver map. Reordering queries and references preserved the decoded values.

| Panel B query | Reference returned | Bearing error | At most 22.5° |
| --- | --- | --- | --- |
| 0 | 0 | 11.205° | Yes |
| 1 | 2 | 33.795° | No |
| 2 | 2 | 11.205° | Yes |
| 3 | 3 | 11.205° | Yes |
| 4 | 4 | 11.205° | Yes |
| 5 | 5 | 11.205° | Yes |
| 6 | 6 | 11.205° | Yes |
| 7 | 7 | 11.205° | Yes |

**Table 4.** The retrospective decoder reached 7/8, mean error 14.029° and cosine 0.96220. The 11.205° repeats reflect the fixed offset between the two rings. The decoder received eight extra labeled examples from the earlier test. This is evidence of recoverable directional structure in the saved vectors. It is an exploratory diagnostic with a different training budget. It cannot establish a comparative performance advantage.

### V13 replay after scoring

The unmodified AGS V13 implementation at `8ee223d56` consumed the first heading from each Panel A block. For saved action (f, l), the host rounded 100,000 × (f, l, -f, -l) to four integers. OP 46 checked a mode-1 witness. OP 44 then routed according to two sector bits. The sector sequence was 0, 0, 1, 1, 2, 3, 3, 3. All eight paths matched the prescribed sector and their direct consumer digests. A standalone one-bit witness corruption was rejected.

These were application scores. The test checked a routing mechanism against its intended destinations. It neither measured eight correct navigation decisions nor fed a result back into a new neural observation. An unkeyed digest detects changes against a known value. It cannot authenticate a producer.

### Why no new performance claim follows

The permutation recalculation, tolerance sweep, order shortcut, sensor factorization and retrieval analysis all use existing evidence. They were chosen after inspecting the runs. They consume no new independent trials. The SHA-256 commitments protect reproducibility of saved inputs to this analysis within the pinned history.

## 10. A protocol for isolated requests

**Status on 15 December 2026.** The harness and adversarial fixtures pass offline. No Qwen measurements exist for this design. The following protocol replaces the ordered grid for a future experiment. It cannot retroactively strengthen the original design.

### Commit before collecting

Freeze the candidate code, checkpoint digests, sensor maps, training set, arms, cost budget, thresholds and a fresh run identifier before contact. An independent coordinator samples a private 32-byte seed and records its domain-separated SHA-256 commitment with an external timestamp. HMAC-SHA256 derives separate streams for goals, headings, presentation order and a second schedule. Each of 64 requests gets a new goal and a new private heading from separate uniform angular draws. Check the two streams for duplicate values. No future evaluation seed appears in this report.

### Minimize the prediction interface

The coordinator retains the joins. Each call accepts exactly 80 bytes, ten little-endian binary64 values. The first eight are the message. The last two encode the receiver's unit heading. No IDs, order offsets, answer candidates or goal labels appear. The eight private rotations are computed within that call. Re-present each identical packet in a second order with no fixed presentation slots, using a fresh receiver. Reject changes over 10^-10 per component, missing values, stale digests, nonfinite outputs or a missing arm.

The two schedules differ by one cycle through all 64 positions. Under exact equality, a deterministic rule that uses only the slot must return the same answer at every slot to survive this test. A receiver with access to the hidden join falls outside that argument.

The four neural conditions are aligned, writes off, identity and wrong anchor pairs. The geometric decoder is mandatory. Preserve the raw views and the second pass. Seal all predictions before opening the seed for scoring. The Python interface enforces shape, input binding, completeness and reordering checks. The coordinator and callbacks are trusted. A live study still needs process separation, restricted inputs, independent seed custody and proof of publication order.

### Decisions before replication

Score one averaged action per request. Report the first view separately. The proposed transfer rule requires 48/64 hits, mean cosine at least 0.8 and at least 0.4 cosine margin over the strongest of the three negative conditions. Record rotation improvement only if both count and cosine improve. Always report paired error against geometry. This is a new rule, distinct from the original grid permutation gate.

A position-dependent synthetic receiver failed. The analytic fixture passed in both orders. The tests also rejected changed commitments, altered views and absent controls. A passing fixture says the harness behaves as specified. A real execution must still show that the measured neural path received only permitted inputs.

## 11. Resource accounting and falsification

### Measurement boundaries

Each panel used two model loads, six CPU threads per worker, one sequential QEMU TCG vCPU per guest and no GPU offload. Per panel, A consumed 32 anchor observations and eight test observations. B consumed 32 anchors, 576 training observations and 320 test observations from five 64-cell conditions. The total was 968 isolated positions per panel. Shifted controls reused outputs. The geometric and linear controls required no new Qwen call.

| Quantity | A | B |
| --- | --- | --- |
| Worker observations | 40 + 928 | 40 + 928 |
| Guest measurement programs | 8 enabled + 8 suppressed | 8 enabled + 8 suppressed |
| Timed panel interval | 204.080 s | 203.767 s |
| Cgroup peak | 1,729,130,496 B | 1,726,480,384 B |
| Peak child RSS | 1,596,384 KiB | 1,595,964 KiB |
| Recorded swap peak / OOM events | 0 / 0 | 0 / 0 |

The timed interval begins after archive verification. These measurements include calibration and control arms. Deriving production throughput from this interval would be misleading. The tape accounting excluded host packets, output buffers, code, loaded weights, model allocations and audit metadata. CPU model state was discarded on exit. The 64-byte coordinate vector is only the logical sender payload.

The proposed isolated protocol requires 64 × 8 × 2 = 1,024 receiver views per neural arm before training or calibration. Four neural conditions imply 4,096 views. The second pass audits order dependence. It contributes no new experimental units.

### Experiments that could change the conclusion

**Transfer.** If randomized, isolated trials lose the control margin, retain the demonstration of grid performance and withdraw a claim of order-robust transfer. Publish all scheduled attempts, including failures and resource refusals. Replicate across seeds and separately trained checkpoints before discussing cross-model generality.

**Necessity.** Compare an ordinary host dot product, a fresh clean workspace and the dirty loan with identical inputs. Instrument bytes, inverse work and wall time. Add matched random features and the four-coordinate interaction decoder. A tie establishes equivalent behavior for that boundary. A resource claim needs an independently measured advantage at matched quality.

**Feedback.** Route a fresh output before the next observation, intervene on the selected branch with the same starting state and measure the next neural response. Merely replaying an action cannot distinguish closed-loop control from a log reader.

## 12. Reproduction and source register

### Recompute without a model

Use the existing Neo3000 checkout. The five primary records were present together at `7faac020ef8678277e83727a3218cba7739780cf`. The analysis and prospective tests accompany this paper. The local recheck used Python 3.14.4, NumPy 2.3.5 and system libzstd. No server, model, guest or network is needed for these commands.

```sh
cd tools/qwen35-small-probe/qtape/holo
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m unittest test_holo test_geometry test_transfer test_relay
python3 -B audit.py
python3 -B relay_analysis.py
python3 -B relay_tables.py
```

The first audit checks the recorded identities, worker boundaries, saved scores, permutation counts and V13 choices. The second implementation independently constructs complex targets, recomputes the metrics, reconstructs the harmonic average and evaluates the retrospective checks. The table check compares all four numbered tables, archive totals and five file digests with this document.

### Primary data

Under `lab/`, expand each key as `neo-holo-KEY-20261215.json`. The first five SHA-256 values below follow execution order.

```
v12-weights   0c845b1736dc6ce3c067e8bbb3182de4b0c10142c65542b691e763c4338e7e2c
embeddings    09718bf50e623d52bf44934fc87bae8c0cc4cb5c796f39f696b21d1a5403d29a
bearing       e9fd2a6a17ac974563e8c5001d375e3122c4541abbaa411fac64dd369c96c2d8
compass       090fbadb00c2d6ba00d4c9bfa97cb923bca7d0f87a8fea591b6431884f49b984
steer         84c21a08d827bbf65b189dfd104ee94edec06fb98ebfc33f8e42c2f795a0327c
GGUF          cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5
HOLO          be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f
```

### What can be independently checked

The repository contains final action vectors, B's raw views, sender codes, run summaries and digests. The storage byte count comes from the experiment ledger. The mode histogram comes from the archive report. The live runner checked the complete loan and numerical oracle. The compact records preserve selected hashes and flags. A verifier with only this checkout cannot reconstruct every private guest packet, the complete hidden states, the exact bytes read from disk or the execution history. A hash alone cannot prove which program ran. An independent replication requires a separate experiment ID, the pinned checkpoint and guest builds, recovered fits or retraining, a fresh challenge and its own evidence.

## 13. Implementation and prior work

### Local sources

Paths are relative to the Neo3000 root. The original results remain unchanged.

| Path or symbol | What to inspect |
| --- | --- |
| `HOLO.md` and `lab/results.jsonl` | Archive mode counts and five dated records |
| `tools/qwen35-small-probe/qtape/` | Root for the following implementation paths |
| `holo/holo.py` | Block transform, frame checks, preflight and seek bounds |
| `head.h` and `v11/modules/rows.c` | Scaled integers, lane arithmetic and inverse |
| `v11/native/projection.c` and `holo/tape.py` | Loan hashes, trace, oracle and disabled control |
| `v11/decode/worker.py` and `holo/latent.cpp` | Graph cut, continuous input and CPU state reset |
| `holo/forward.py` and `holo/geometry.py` | Stream checks, frames, SVD and paired regression |
| `holo/exchange.py` and `holo/steer.py` | Original tests, averaging and post-score replay |
| `holo/relay_analysis.py` and `holo/blind.py` | Retrospective calculations and prospective protocol |

### Relationship to prior work

[1] P. H. Schönemann (1966). [A generalized solution of the orthogonal Procrustes problem](https://link.springer.com/article/10.1007/BF02289451). Psychometrika 31, 1-10. The least-squares alignment in Section 4 belongs to this established method. Fitting a coordinate transform cannot by itself identify shared semantics.

[2] L. Moschella et al. (ICLR 2023). [Relative representations enable zero-shot latent space communication](https://arxiv.org/abs/2209.15430). The 32 relative measurements use a related anchor principle. This study additionally used explicit paired calibration, a learned inverse sensor and a supervised steering decoder. A zero-shot claim would exceed the design.

[3] H. Buhrman, R. Cleve, M. Koucký, B. Loff and F. Speelman (STOC 2014). [Computing with a full memory](https://ir.cwi.nl/pub/22659/). Catalytic space requires returning auxiliary memory from an arbitrary initial state. Section 3 gives a finite modular identity for one operation. No complexity-class separation, scalable clean-space saving or unbounded computation follows.

[4] J. Hemerik and J. Goeman (2018). [Exact testing with random permutations](https://link.springer.com/article/10.1007/s11749-017-0571-1). TEST 27, 811-825. The distinction between full enumeration and the validity of group invariance motivates Section 7.

**Conclusion.** The archived system exhibits a recoverable directional signal, a reversible guest projection and tokenizer-free hidden-state evaluation in a calibrated task. The most informative open question is whether this signal survives isolated random requests when position, calibration access and decoder cost are controlled.
