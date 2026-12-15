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
