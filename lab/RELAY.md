# Blinded latent transfer on CatCAS

**15 December 2026 · CatCAS · Qwen3.5-0.8B BF16 → MiniLM-L6-v2**

**An eight-number message carried useful information about individual handwritten digits between two frozen checkpoints. General-purpose latent communication remains unproven.** On the final 261 images, the calibrated receiver recognized 120 digits versus 34 with writes disabled. Among images of the same digit, assigning the message to its own image reduced spatial error by 20.66% relative to random reassignment. The same small channel with both transformers bypassed recognized 202.

The strongest evidence comes from a failure. The first alignment missed both objectives. An improved projection passed on 128 fresh images but performed worse than the training average across all balanced questions. A fixed correction then passed every predeclared criterion on the remaining 261. All three panels, including the failures, are retained below in the order the study developed.

[Final results](#final-confirmation--all-six-criteria-passed) · [Offline verification](#reproducing-the-evidence-offline) · [Blind directions](#the-direction-signal-survives-the-new-blind-test) · [V14 diagnostic](#v14-diagnostic--arithmetic-and-storage-only)

# NEO Relay replication

## neo-relay-blind-20261215 | frozen design

Does the original calibrated bearing signal survive hidden trial order on 64 new, independently sampled requests? Baseline `a42177e` and [prior design](../NEO_RELAY.md), section 10. No grid or common angular offset. This test concerns a single task and one checkpoint. It can fail even if a sender signal exists.

- The coordinator retains a random 32-byte opening locally. Seed commitment `86a927a06ed7fa81c03d26625713945504177ca5a0fa1a87e6224712b208b457`. Goal stream SHA-256 `5cb74cf1071378208597f2058187ac6b4663772ffa580ec66db6422187d5ca79`. The CatCAS controller is `52672be0f2be5564cc67569425ca873bc0e634c3fc684c57bb325bc8301fa83d`. The content pins, maps, angular draws, registration, ridge, scoring and controls in `blind.py` and `isolate.py` are frozen. The two model roles use the same sealed 0.8B BF16 HOLO file. No fitting on test data.
- CatCAS gets the goals alone first. Use the 32 sender anchors and 64 fresh observations. Run all eight-dimensional messages with and without V12 tape writes. Suppression must remove raw profile variation. No host repair. Each of the 128 programs checks all 36 sums and tape return. Preserve records.
- The second service cannot read goal, sender result or old run directories. Send calibration and two orders of fixed width 80-byte requests. Dispatch the aligned, writes-off, identity, wrong-anchor and direct geometric arms. Eight private rotations per request. One fresh neural process for every arm/pass and cleared state at every position. Reject reordered view changes above 1e-10. Require 96 sender, 608 fitting and 4,096 test positions. Record measured costs. The two schedules count once.
- Record SHA-256 of the raw responses and a canonical prediction commitment in Git before revealing the seed and grading. This is a local sequence of commits, without a third-party timestamp. Integrity, resource, ordering or completeness failures invalidate the test. No retry after contact. Private packets stay in the CatCAS deployment.
- Require at least 48/64 averaged actions within 22.5°, mean cosine at least 0.8 and a cosine lead at least 0.4 over the best of the three negative arms. Grade rotation gains only if both cosine and count increase over single views. Report mean error against the compact decoder separately. One seed, fixed sensors, no superiority test. No evidence for generality from this gate alone.
- Run serially as the inference user with no network, CPU only, low priority, no server, no swap use, initial available memory over 12 GiB and sampled headroom over 6 GiB. Allow 35 min per stage. Preserve the original controls even if other studies follow.

## Additional bearing analyses, before unblinding

The primary rules above remain frozen. For context, compute a two-sided 95% binomial interval by exact tail inversion for each count conditional on fixed weights, maps and protocol. Show paired differences in angular error with 20,000 query-level percentile bootstrap draws and exact discordant hit tests. These are descriptive secondary comparisons. Validate both scoring formulas, tangent-plane angle and cosine. No repeated view adds a trial. Do not substitute a different readout on this seed.

## neo-relay-images-20261215 | frozen cross-checkpoint test

**Hypothesis.** A single unlabelled eight-component mapping from one frozen Qwen checkpoint into a different frozen MiniLM checkpoint preserves information for both ten-class recognition and answering a private continuous measurement. This tests the communication architecture on a new modality. It fits new maps. It cannot demonstrate transfer of the particular bearing map, zero-shot learning, or a general language.

### Provenance and partitions

- Use [Alpaydin & Kaynak, Optical Recognition of Handwritten Digits, 1998](https://archive.ics.uci.edu/dataset/80/optical%2Brecognition%2Bof%2Bhandwritten%2Bdigits) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), the 1,797 distinct 8 × 8 images in [scikit-learn's digits copy](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html). We partition, normalize and derive patch contrasts. This is an internal random image split of the distributed test set. No claim about new writers or the original UCI train/test partition. Compressed file SHA-256 `09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22`.
- Local 32-byte opening committed as `649e1720229cd4ecdcfe53051e98c98e9156cdce8d39db75937412f813b02306`. Four domain-separated draws specify the disjoint sample split, first permutation, one-cycle reorder, and per-item private ink query. No trial IDs or test labels in model packets. Sender input SHA-256 `3831e7e0cbe70505a84a7d51ef2cda44ec266cfb4427609c680806285cd07f08`.
- Use 512 paired calibration images with no labels, 768 additional examples available only to the receiver for fitting a readout and 128 test images reserved for the two endpoints. Leave the remaining images unused. Row order for the two presentation passes must have no fixed slots. Both raw predictions must agree within 10^-5, with identical class decisions. Repetitions count once.
- Qwen3.5-0.8B BF16, indexed HOLO as in the first trial. Receiver weights from [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, SHA-256 `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db`. Continuous one-position evaluation uses its six encoder blocks without token lookup, pooler, dropout or sentence preprocessing. Softmax over one position is unity. Require maximum absolute discrepancy below 0.0003 against an independent full Q/K/V float64 implementation on four fixed synthetic observations. This checks numerical agreement on probes only.

### Intervention, comparisons and costs

1. Subtract the calibration image mean and normalize each vector. Use separate fixed Gaussian 64-to-1,024 and 64-to-384 maps. Center the sender hidden states. Fit PCA on calibration only. The first eight directions rounded to BF16 form the V12 bank. Recover eight signed sums per test item on the guest with and without writes. Check each sum against the integer oracle and check the tape and bus. The calibration frame uses direct dot products. Standardize from calibration statistics alone.
2. Independently standardize eight MiniLM principal coordinates. Fit the orthogonal map using the 512 unlabelled pairs. A ridge inverse maps native receiver coordinates into B's continuous inputs. The separate 768 examples train a ridge readout through this inverse and a further MiniLM pass. Each test message produces ten class scores and sixteen estimates of ink fractions in disjoint 2 × 2 patches. No task selector, true class, test pixels or ink query enters B. No shared KV, vocabulary or text input. Both readouts use the same 8 × binary64 message.
3. Freeze aligned, V12 writes disabled, identity and wrong correspondence (fixed full permutation) arms, plus a one-row cyclic reassignment at grading. Fit no per-arm decoder. Compare against five-neighbor retrieval on the same B coordinates, and five-neighbor retrieval after raw sensor PCA to eight numbers using the same splits. Charge the learned adapter, calibration and decoded intermediates. The latter control runs after opening and is outside the candidate.
4. CatCAS controller SHA-256 `3184297cdf4f29314df6ba2a03ccc133da8e50a00a0bec8de01ef9360ce9b8e8`. As before, use only the low-priority non-networked inference service, one at a time. Budget 640 Qwen positions, 256 V12 programs, 3,072 MiniLM observations plus four numerical calibration pairs. Require prior seed binding, measured memory guards and Git commitment of raw predictions and hashes before exposing the opening. Disallow outcome-dependent retries and retain failed endpoints.
5. **Recognition.** Require at least 52/128 top-one hits and a 20 percentage point lead over the strongest negative. **Private ink.** Each unseen query partitions the sixteen patches eight versus eight. Compare predicted signed total ink fraction difference to truth. Require skill 1 - SSE / SSE(training mean patches) at least 0.12, and a 0.10 lead over the strongest negative. Report sign accuracy excluding numerical ties descriptively.
6. For each endpoint require a one-sided random-pairing fraction at most .005. With the same RNG stream (seed 554929), randomly reassign whole predictions to test rows 9,999 times. Count ties and add one for the observed assignment. Keep query and target together. Require both endpoints, without picking the better. Report comparisons with compact baselines separately. No superiority claim follows from transfer alone.

## neo-relay-images-v14-20261215 | distinct diagnostic

Pin the AGS V14 board announcement by card ID WALL3-20261215094252 and Git revision `995221a4c25636573ae2f4958de1d84bd6b95d94`. First check the stock image on public synthetic input. Then compare raw and QR-orthogonalized coordinates from the first 16 Qwen components on the first 64 **calibration** images with matched bipolar and mismatched books. Quantize all to 16 × 64 int16 values at scale 4,096. Use four fixed sign/damage pairs in `codebook.py` with independent integer checks of every metric. Check exact tape return. OP 52 supplies the signs and uses a fixed filler permutation. Repeating it does not produce more independent binding tasks. Exclude all diagnostic results from transfer grading. No credit for recovering a hidden answer.

### Pre-contact secondary test of the image signal

A sender might convey only the digit class. A classifier plus a stored average shape could then appear to answer both questions. Before collecting any image predictions, add a stricter diagnostic that leaves the primary rules intact. Hold each true image and private query fixed. Reassign whole predicted patch vectors only among images bearing the same true digit. Compare aligned SSE with its exact expectation under this conditional null. Use 9,999 permutations with RNG 84437, one for the observation, and ties in the tail. Require a reduction of at least 5% and a tail at most .005 to claim evidence for information beyond class in this panel. Recheck suppression and compact retrieval, and compare an oracle given the true digit and only its training-set mean shape. Report ties and failures. This is conditional on exchangeability within digits. Writer effects and the particular input distribution remain uncontrolled.

### Pre-opening stress test of the neural interpretation

The image sender is in progress. Before collecting MiniLM predictions, freeze an additional destructive test of interpretation in `linear_control.py`. Use the same hidden assignments after opening. Replace all receiver encoder calls by the identity and refit only the prescribed training components. First use the unchanged observed messages. Then also replace Qwen by the identity, with host dot products using the same BF16 rule. Keep both Gaussian input maps, eight-component bottleneck, scale, paired alignment, inverse, ridge, splits, queries, reorder and four negatives. Apply the same two numeric gates and within-class check. These deterministic offline comparisons cannot promote the primary. A double bypass passing would show that a trained transformer is unnecessary for meeting these task thresholds. Its failure could not establish necessity. Neither control measures loan execution.

## What happened on CatCAS, 15 December 2026

### The direction signal survives the new blind test

The unit is one independent goal and one private heading. Correct means absolute circular error ≤ 22.5°. Count each pair once. All 5 × 64 × 8 raw two-component predictions were unchanged after undoing the second permutation (maximum absolute difference 0). No query occupied the same slot twice. An index-only rule cannot exploit a fixed grid here. The previous 8-bearing panel is excluded.

| Receiver and intervention | Hits / 64 | Exact 95% interval | Mean error | Mean cosine |
|---|---:|---:|---:|---:|
| Aligned, average of eight rotations | **52** | 69.54–89.92% | 16.16° | 0.9254 |
| Same receiver, first view | 42 | 52.70–77.05% | 22.38° | 0.8671 |
| Tape writes disabled | 8 | 5.55–23.15% | 88.84° | 0.0110 |
| Identity map | 3 | 0.98–13.09% | 103.23° | −0.1793 |
| Wrong pairs | 0 | 0–5.60% | 90.82° | −0.0144 |
| Geometric decoder, same message | **56** | 76.85–94.45% | **12.87°** | **0.9461** |

The transfer rule passed with a 0.9144 cosine lead over the strongest negative. Rotation averaging corrected 15 misses and lost 5 hits relative to the first view. Mean paired error changed by −6.22° (bootstrap 95% interval −11.74 to −0.77°). The two-sided discordance probability is .0414 before multiplicity correction. This is a secondary comparison. One deployed averaged action costs eight neural positions.

The simpler decoder uses the same fitted map and inverse, recovers a direction by pseudoinverting the known input projection, and rotates it into the private frame. It omits the test-time receiver transformer. Neural minus geometric error was **+3.29°** (paired interval +1.37 to +5.28°). For threshold hits the neural receiver won one discordant pair and lost five (two-sided p = .219). Neither outcome supports neural superiority. Disabling writes removes the information along this implementation's chosen route. An ordinary dot product could carry the same information.

#### An information bound with explicit assumptions

This is a derived interpretation after opening. Let G be a fresh uniform goal, H an independent private heading, M the message, and A the output action. Hold all fitted quantities fixed. Assume a memoryless receiver with access only to (M,H) and independent randomness. Define E as a hit on direction G − H. Under the joint law P write P(E) = p. Under Q obtained by independently resampling G while keeping (M,H,A) fixed, Q(E) = 45/360 = 1/8. The likelihood ratio in the joint divergence cancels the conditional action law. Grouping its terms into E and its complement by the log-sum inequality gives

```text
I(G; M | H) = D(P || Q) ≥ p log2(8p) + (1−p) log2(8(1−p)/7).
```

The right side increases for p > 1/8. At 52/64 it is 1.777 bits. Substituting the lower binomial endpoint gives **1.258 bits per message** as a conservative lower confidence bound under those assumptions. Under an independent no-information rule the binomial upper tail from 52 is 7.48 × 10⁻³⁶. This is a model of fresh random trials. The implementation approximates them with domain-separated pseudorandom streams from one key, a 53-bit angle grid and finite arithmetic. The grid adds at most 2⁻⁵³ to 1/8 before rounding. A hidden side channel, adaptive selection, or cross-trial dependence would break the inference. The bound does not estimate channel capacity or semantic content. Eight binary64 numbers occupy 512 payload bits.

The bearing controllers timed 90.50 s and 950.69 s after archive preflight. Ten Qwen loads each delivered 1,537,627,008 tensor bytes. The receiver used 608 fitting + 4,096 test positions. The sender used 96. Peak recorded service memory was 1,747,046,400 bytes. The five conditions include an analytic path with **zero** neural test positions. The generic `neural_views_per_pass` field in its score counts 512 constructed vectors. Worker counters are authoritative for physical work.

| Record | NEO commit | What was fixed |
|---|---|---|
| Bearing design | `f6e509c` | Seed digest, request generator, gates and contact code |
| Image design | `a8418c4` | Assignments by commitment, weights, gates, controls, V14 and bearing secondary analyses |
| Within-class test | `c06bfd4` | Conditional null before image collection |
| Bearing response | `bd9f3a3` | Both schedules and five conditions before opening |
| Linear comparisons | `96d4b10` | Secondary bypass tests while the image sender ran, before image receiver contact |
| Image response | `b55cfb9` | All raw image predictions, V14 and seal before opening |
| Openings | `d5f8589` | Both challenge seeds, all original grades and packet checks |

## neo-relay-recover-20261215 | prospective intervention after the rejection

**Reason.** Original image recognition 38/128 and skill 0.03536 both failed. Linear bypass of both models scored 95/128 and 0.69755. For standardized bases, mean paired squared difference 1.34573 after alignment corresponds to mean coordinate correlation 1 − 1.34573/2 = 0.32714. Preserving high-variance hidden directions in each model may discard common visual structure. This is a new hypothesis on a new panel. The earlier grades stand.

**One change.** For each encoder separately use its 512 local calibration pairs (hidden vector, projected input vector). Compute the top eight PCs of that encoder's own projected inputs. Use the unchanged ridge rule to predict those eight coordinates from its hidden state. Fold the linear weights into an eight-row projection, then center and standardize scores from calibration. The receiver has no test pixels. Each projection uses a different private Gaussian input map. This deliberately teaches a sensor reconstruction, without class labels. All other fitting and views retain the previous rules. Combine both sender banks in one 16-sum V12 loan per write condition. Each arm receives its own eight numbers.

**Design.** Keep the first 512 and 768 fixed, draw 128 fresh images from the 389 previously excluded. Leave the last 261 unused. Same split sizes, two new schedules and masks from a new key. Commitment `05558810f643ab1284e94b8f2e91efaf639951e3d953396234afe92d7462f3fc`. Input SHA-256 `7b3c18bbe33c1100570923c85576b5293a20298096b1a2b53a866eda51792896`. Controller `57e896ca6f7817e2ce5ae0f9f8eb3f7f143306f2a780bb21db0df4eaf5942a1e`. Charge 640 Qwen positions, 256 V12 programs, 5,376 MiniLM observations plus four paired reference checks. The 2 × 2 design crosses native vs recovered A and native vs recovered B. Only recovered/recovered is eligible for the primary claim. Check all four negatives on both diagonal paths and compute paired differences for the other two conditions. The native path must reproduce both the original A calibration and B training-state digests. A new random challenge may give a different score.

**Decision.** Carry over both original absolute, margin and permutation gates, plus the same separate within-digit check. To support the intervention require joint pass, at least 13 more hits and at least 0.10 greater skill than native/native on the identical panel, and a lower calibration fit error. Show all cells. Use descriptive paired discordance and paired bootstrap intervals. The two linear controls and raw pixel PCA retrieval run separately on this panel. None can promote the candidate. Same capture isolation, resources, no retry, prediction-before-opening order, CPU and closure conditions. This tests a deliberately engineered interface on a second sample from the same dataset.

## Image transfer, original challenge · rejected

The receiver saw two presentations of eight numbers per test image. All reordered score and patch arrays were bit-identical after parsing. Single-position MiniLM full-attention reference discrepancies were 7.89 × 10⁻⁷ maximum and 1.39 × 10⁻⁷ RMS across four probes. The mapping was orthogonal to Frobenius residual 3.12 × 10⁻¹⁵. Orthogonality alone says nothing about whether the same images are mapped to useful places.

| Method | Correct / 128 | Ink skill | Sign hits / 128 |
|---|---:|---:|---:|
| Qwen → MiniLM, aligned | **38** | **0.0354** | 103 |
| Writes disabled | 9 | −0.2339 | 99 |
| Identity | 12 | −0.6493 | 93 |
| Wrong pairs | 11 | −0.2878 | 98 |
| Cyclic reassignment | 13 | −0.3965 | 102 |
| Five neighbors in receiver coordinates | 24 | −0.0738 | 97 |
| Five neighbors in pixel PCA coordinates | **119** | **0.7985** | 121 |
| Qwen → identity encoder | 33 | 0.0655 | — |
| Both transformers bypassed | **95** | **0.6976** | — |

- **Recognition failed.** 29.69% (exact 95% interval 21.94–38.40%). The best negative gave 13 hits. The difference of 25/128 = 19.53 points also missed the 20-point rule. **Ink failed.** Skill was below 0.12 despite a 0.2693 advantage over the best negative. Each unconditional randomization returned 1/10,000 including the observed pairing. There is dependence on the message, with insufficient absolute accuracy. These are Monte Carlo tests with a minimum attainable tail of .0001. A sign score of 103 looks striking until the reassignment control scores 102.
- **Within-digit check failed.** Aligned SSE 3.3300 versus 4.3213 expected under rearrangement within class, 22.94% lower but p = .0093 > .005. Suppression gave p = 1. The oracle knowing the true class reached SSE 1.5187. The Qwen → linear control reached p = .0031 and 26.67% lower SSE. This secondary result cannot substitute for the failure at MiniLM.
- **The bypass succeeded.** Omitting both transformers kept the paired alignment, spatial bottleneck and regression pipeline. It passed both numerical criteria and the within-class check (59.71% reduction, p = .0001). Compared with this control the neural path won seven discordant classifications and lost 64. Even complete success on these tasks is possible with simple encoders. The bypass includes normalization, PCA, fitted regressions and a label readout. It is not a test of unaided random guessing.
- The sender took 233.95 s including archive preparation, the receiver 43.12 s. Their recorded memory peaks were 1,758,572,544 and 116,695,040 bytes respectively. The 640 Qwen and 3,072 MiniLM observations include all trained representations and repeated test views. Four additional paired MiniLM probes are outside that count.

## V14 diagnostic · arithmetic and storage only

The public smoke test passed. For the observed calibration bank, the host reproduced all twenty integer quantities per trial (two Gram statistics, two retrieval counts and a binding count for each of four arms). Each of four calls returned the original 16,384 bytes by guest verification. The independent audit reconstructs the packet and seed tape digests. Stock labels refer to the default demonstration. The actual operands here are the ones named below.

| Actual book | Clean sign bits / 64 | After damage / 64 | One fixed binding / 8 |
|---|---:|---:|---:|
| Normalized Qwen calibration traces | 63 | 61 | **8** |
| QR of those traces | **64** | **64** | 7 |
| Matched random bipolar | 63 | 63 | 7 |
| Mismatched bipolar | 32 | 30 | 1 |

The damage generator retained 50, 52, 45 and 49 of 64 dimensions. Four fixed 16-bit patterns share one book. The identical binding problem repeats on every call. Do not treat the totals as independent binomial trials. The guest receives the signs and constructs the binding. It neither predicts the hidden labels nor carries the live neural interface. OP 52 timing for the measured group including inventory was 1.14 s, peak 96,444,416 bytes. The one-bit gap to the matched random book warrants no claim of superiority.

## Provenance, falsifiability and reconstruction

The challenges are local prospective records. Each controller is content-addressed. The coordinator knew the key and the scorer lived on the coordinator. The two remote services had separate network namespaces, restricted paths and freshly constructed processes. The ordering audit reruns the same observations, so it gives no extra sample size. It detects slot dependence and ordinary session leakage. It cannot establish that a malicious operator had no other access. Git history binds the published sequence and content. It cannot establish a trusted time of collection or rule out unpublished runs. An independently generated challenge and independent operator would strengthen that part of the evidence.

Each 8-coordinate message is a mathematical vector of binary64 values. Physical image requests use JSON and include training data, both presentation orders and controls. The classification and ink readouts are trained. The sender has no held-out query. The receiver predicts the 16 ink fractions together with 10 class scores. The coordinator computes the private contrast from the predicted fractions. This tests whether the wire supports a later query. It does not show that a model understood instructions, selected a task or invented a vocabulary.

### Guest checks

The Qwen hidden vector and projection bank remain outside the borrowed memory. OP 44 takes FP32 inputs and BF16 rows, with four scalar products per projection node. The guest updates a seeded 16 KiB tape and the harness checks exact return, routes, step counts, accumulator words and bus trace at run time. The disabled program bypasses writes. A change relative to suppression shows dependence on this code path. Exact reversal of these operations leaves the host, weight archive, calibration, dense neural arithmetic, readout, IPC and evaluator fully chargeable.

A second implementation in `packet_check.py` reads the private inputs after collection. It parses the IR, expands FP32 and BF16 operands via exact integer ratios and scales the products by 2²⁸². For the first leaf it adds each lane sum to the original little-endian word modulo 2⁵⁷⁶ and rehashes the whole tape. For every leaf it reproduces the emitted projection digest, with the final winner determining the branch. The live and disabled IR must be byte-identical once the write switches are normalized. All registered runs use tape seed 17. The replay checks the recorded **first** midpoint and final numeric profile. The independent checker cannot replay the historical VM state from hashes alone.

For images, take the disabled wire value as intercept. Derive one positive scale for each coordinate from the live input with largest absolute reconstructed projection. Test the remaining 127 values against that same affine map. This checks consistency between reconstructed profiles and transmitted numbers. It does not independently identify the training-set scale. The eight-component bearing map mixes 36 outputs, so this per-coordinate test applies only to images.

All runs used low-priority CPU on CatCAS. No server or GPU was used. Timing boundaries differ for bearing and image controllers. Timers exclude remote orchestration, data preparation on the coordinator and post-run audit. No end-to-end latency or memory savings claim follows.

## Follow-up · precommitted gate passed, robustness failed

Design `14cf3db`, prediction commitment `cbf7089`, opening `e776088`. The original calibration vectors, native map and receiver training-state hash matched exactly. Both presentations gave identical outputs. Recovered means each model predicts its own sensor PC coordinates from its hidden state by ridge regression, fitted without labels. The transfer map uses only calibration pairs.

| Sender representation | Receiver representation | Hits / 128 | Ink skill | Calibration MSE |
|---|---|---:|---:|---:|
| Native | Native | 28 | −0.1414 | 1.3457 |
| Native | Recovered | 29 | −0.1124 | 1.3257 |
| Recovered | Native | 52 | 0.1205 | 0.4529 |
| Recovered | Recovered | **57** | **0.1867** | **0.1561** |
| Recovered | Linear | 56 | 0.2303 | — |
| Linear | Linear | 94 | 0.7566 | — |
| Pixel PCA | Five neighbors | 119 | 0.8564 | — |

Recognition reached 44.53% (95% interval 35.75–53.57%). Against native/native the main path corrected 40 classifications and lost 11 (exact two-sided p = .000057). Changing the sender accounts for most of the descriptive gain. The strongest negative hit count was 21 and the best negative skill was −0.0365. The private skill gain over native/native was 0.3281, with paired bootstrap interval −0.026 to 0.700 at fixed observed denominator. Both pairing tails were .0001. Within digits, error was 35.32% lower than the conditional null (p = .0013). The linear receiver had almost identical recognition and higher ink skill. Qwen took 240.75 s, MiniLM 74.00 s, peak recorded service memory 1,771,393,024 bytes.

### Exploratory stress test after both openings

A balanced question is any choice of eight of 16 patches with positive sign, the rest negative. There are 12,870, including reversed signs. For a uniform question q, E[qᵢ²] = 1 and E[qᵢqⱼ] = −1/15 for distinct entries because each row sums to zero. Thus the mean squared error over every question for a patch error vector e is

```text
E[(qᵀe)²] = (16 ∑ eᵢ² − (∑ eᵢ)²) / 15.
```

`all_contrasts.py` independently enumerated all questions for each prediction and verified this identity. Image counts stay 128 per panel. The original neural skill was −0.1697. The recovered/recovered follow-up fell from +0.1867 to **−0.1278** (image bootstrap interval −0.367 to +0.056). Native/native was −0.1434. The all-question gain was just 0.0156 (−0.215 to +0.206). The recovered pairing still reduced within-class error by 25.60% (p = .0001). A signal can be individually informative while making worse absolute predictions than the training mean. The model-free comparison reached +0.6996. These analyses are exploratory and cannot replace the original outcomes.

### neo-relay-confirm-20261215 | final prospective confirmation

**Rationale.** On the follow-up, 111/128 outputs gave at least one negative ink estimate. For centered true and predicted fields g and r relative to the training average, write A = E[(qᵀg)(qᵀr)]/E[(qᵀg)²], B = E[(qᵀr)²]/E[(qᵀg)²]. Replacing r by λr gives skill 2λA − λ²B. We measured A = 0.5062, B = 1.1402. A fixed half step would give 0.2211 on this already-open panel. Projection onto the probability simplex alone gave −0.0191. We use the half step as a prediction for a final independent set, without tuning on it. It does not guarantee nonnegative outputs.

**Freeze.** Use every remaining image exactly once, 261 distinct test rows. Derive a new order, derangement and one balanced private question per row from a fresh key committed as `99c7e255f92d7b294c856d146e014504e2c7f3b047e434a3b628cde2a1210422`. Input SHA-256 `5839b104600cf8df1b461c244fd62f0e562e0306a8dd599b35b79f38ddd17a2e`. Controller `8efc48b443da75b251ef9874d3da6e450b63f17fd9e350b184279a67ee73cea4` calls the exact paired encoder functions pinned at `14cf3db`. Require both prior calibration frames, all four maps and receiver training-state hash to be identical. Same service isolation, resource and custody rules including Git seals before opening. Contact once, no retries. Count 773 Qwen observations, 522 V12 programs, 8,036 MiniLM positions plus four reference pairs. Two schedules count once.

**Decision.** Recovered/recovered alone is primary. At scoring use the unchanged digit prediction and the arithmetic mean of predicted and training-average patches. Apply the same half step to all four negative arms. Require at least 107/261 hits, at least a 20-point advantage over every negative, private skill ≥ .12 with a .10 advantage, and both previous pairing tails ≤ .005 (the same 9,999 draws, seed 554929). In addition require skill ≥ .12 averaged over all 12,870 questions, .10 above every matched negative, positive lower endpoint of a paired image-level 95% percentile interval for this skill (20,000 draws, seed 672013, recompute denominator), and at least 5% within-digit error reduction with p ≤ .005 on the all-question loss (seed 84437). Require that the correction improves all-question skill over the same raw estimates, with positive lower paired endpoint. All conditions must hold. Report uncorrected scores, both single substitutions, linear receiver, both transformers bypassed and raw pixel retrieval. No claims about new domains or language follow. Retire this dataset as a source of new blind images after this test.

## Reproducing the evidence offline

From the NEO checkout with local Git history, set `DIGITS` to the original compressed scikit-learn `digits.csv.gz` named in the first design. The scripts check SHA-256 before accepting the dataset. The coordinator used Python 3.14 and NumPy 2.3.5. CatCAS used Python 3.13 and NumPy 2.2.4. Floating-point library changes can affect exact hashes, especially in SVD. Use a matching environment before interpreting a disagreement.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
DIGITS="$(realpath "$DIGITS")"
cd tools/qwen35-small-probe/qtape/holo
python3 -B -m unittest -q test_holo test_geometry test_transfer test_relay test_replication
python3 -B audit.py
python3 -B relay_tables.py
python3 -B verify_relay.py "$DIGITS"
```

The aggregate audit checks Git ancestry, byte identity of the prospective designs, contact sources, initial commitments, sealed records and the absence of the opening files at seal time. It regenerates the trials, both presentation orders, receiver requests, false correspondences at scoring where applicable, numerical scores, randomizations, intervals, matched bypasses, exhaustive analyses and ledger checks. It verifies hashes of committed measurements. It does not regenerate transformer hidden states, observe a past service namespace or re-execute a VM. The original `NEO_RELAY.md` and its PDF document the pre-replication evidence only.

### Evidence index

All paths here are relative to Neo3000. In `lab/`, each study stem has `-sender.json`, `-receiver.json`, `-seal.json` and `-opening.json`. The opening contains the disclosed key and grades. The append-only `lab/results.jsonl` pins artifacts, measured resources and verdicts. Retain the original negative result and the exploratory analyses together.

| Study stem | Additional evidence and checks |
|---|---|
| `neo-relay-blind-20261215` | `-packet-audit.json`, `bearing_audit.py` and both angle formulas |
| `neo-relay-images-20261215` | `-conditional.json`, `-linear.json`, `-packet-audit.json`, `-wire-audit.json`, `-v14.json` and `-v14-sources.json` |
| `neo-relay-recover-20261215` | `-wire-audit.json`, `cross_audit.py`, and `lab/neo-relay-all-contrasts-20261215.json` for both development panels |
| `neo-relay-confirm-20261215` | `-wire-audit.json`, `confirm_audit.py`, raw and corrected scores for the same rows |

The separate V14 source record contains every AGS input digest and the local wrapper hashes. On 15 December we compared all 16 AGS inputs to the pinned Git objects. `build_v13.py REGISTRY DISK_OUTPUT --v14` builds the guest with the NEO entry wrapper. The older V13 digest was unchanged. The guest used for the active neural projection remained V12.

Private audit inputs stay on CatCAS, outside Git. From the deployment directory, `python3 -IB bin/relay-check-592c035205e06a relay/STUDY-sender.json SENDER_SHA256` verifies archived IR without inference. Substitute the study stem and the exact sender file digest from its seal. It requires the private `runs/` packets. The historical checker versions are pinned in the audit JSON. Compare counts, reconstructed digests and residuals across revisions instead of comparing the self-hash field.

## Final confirmation · all six criteria passed

The fixed decision rule and membership code entered Git at `6df0170`. The implementation of the numerical scoring and its gate tests followed at `30939a6` during the sender run, before receiver contact. All predictions were sealed at `8bcac81`. The local holder then opened the key. The 261 remaining images were disjoint from both development panels, alignment and readout samples. Membership was determined by exclusion and is reconstructable from the previous openings. The new key hid order and questions. The receiver was blind to held-out images and their labels. The experiment used the same data source and the same operators.

Every previous calibration vector, the BF16 projection bank, receiver training-state digest and all four mapping digests matched. Every score was identical after undoing the independent reorder. The fixed half step affects only the patch estimates. The held-out question and the digit class are absent from the correction.

| Condition on the same 261 images | Digit hits | Private skill | All-question skill |
|---|---:|---:|---:|
| **Recovered Qwen → recovered MiniLM, half step** | **120** | **0.2370** | **0.2267** |
| Same predictions, raw | 120 | −0.0798 | −0.1528 |
| Writes disabled, half step | 34 | −0.0256 | −0.0139 |
| Identity, half step | 13 | −0.6196 | −0.5991 |
| Wrong pairs, half step | 28 | −0.4103 | −0.3041 |
| Shifted messages, half step | 28 | −0.2136 | −0.2975 |
| Native → native, half step | 74 | 0.0694 | 0.0645 |
| Native → recovered, half step | 73 | 0.0705 | 0.0683 |
| Recovered → native, half step | 101 | 0.1451 | 0.1974 |
| Same Qwen messages → linear, half step | 113 | 0.2347 | 0.2453 |
| Both encoders bypassed, half step | 202 | 0.5403 | 0.5372 |
| Both encoders bypassed, raw | 202 | 0.7244 | 0.6892 |
| Pixel PCA and five neighbors, raw | 250 | 0.8340 | 0.8147 |

1. **Recognition.** 45.98% with an exact binomial interval of 39.82–52.23%. The best negative reached 34, a difference of 32.95 percentage points. The observed count cleared the rule. The interval includes the design threshold, so we cannot guarantee the same pass rate on future samples.
2. **Private measurement.** Skill 0.2370 exceeded the best negative by 0.2626. A positive skill means the fractional reduction in total squared error against the training-average patch vector under the same questions.
3. **Pairing.** Neither the classification nor private loss was matched by any of 9,999 random reassignments. The one-sided Monte Carlo value including the observation was .0001 for each.
4. **Every balanced question.** The ratio of summed errors gave 0.2267 skill (95% paired image bootstrap interval 0.1775–0.2736), ahead of suppression by 0.2406. The 3,359,070 image-question combinations reduce to **261** units for resampling. No generalization to other question types follows.
5. **Within-digit information.** Holding digit membership fixed, expected SSE under reassignment was 5.6133 versus 4.4537 observed, 20.66% lower (p = .0001). This rejects a digit-only prediction rule under within-class exchangeability. It does not identify which attributes of handwriting the message encodes or establish writer independence.
6. **Correction.** Averaging with the training prototype gained 0.3795 in exhaustive skill (paired 95% interval 0.2996–0.4670). The uncorrected system again lost to predicting the mean. Calibration is part of the successful method.

The difference from the linear receiver is small. On the same Qwen messages the neural receiver corrected 30 classifications and lost 23 (two-sided discordance p = .410). Against bypassing both encoders it corrected 17 and lost 99 (p = 2.96 × 10⁻¹⁵). These are descriptive secondary comparisons. Superiority over compact alternatives is unsupported.

### Aggregate cost and scope

The final sender and receiver recorded 348.90 and 108.82 seconds. In total the four studies used 6,853 Qwen positions across 13 loads and 16,484 MiniLM positions plus twelve paired conformance probes. Peak recorded service residency was 1,793,777,664 bytes (1.67 GiB). Minimum sampled available memory was 28.61 GiB. No swap or OOM event was recorded. All transient workers closed.

Across 581 live and 581 disabled V12 programs the private checker reconstructed 1,162 first midpoints and checked 9,781,248 live scalar products contributing to the projection sums. Every image coordinate obeyed its fixed affine rule to within 8.89 × 10⁻¹⁶. Counts exclude registry queries and V14. Calibration fit, entire networks and evaluation remain ordinary host work.

**What remains open.** Input reconstruction is engineered. Both modalities use different maps. The directions use one checkpoint on both sides. The image experiment supplies 512 paired examples and 768 additional supervised examples. Neither checkpoint conversed in text, chose its own semantics or learned another agent's language autonomously. The image set is now exhausted for blind internal testing. A new study should lock both transforms, readouts and correction, then let an independent operator select a different image generator, distribution of private questions and disjoint writers. Include compact controls on the same information budget and allow abstention or failure without refitting.
