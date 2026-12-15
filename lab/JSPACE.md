# One continuous message, two neural receivers

**Neo3000 · CatCAS · 15 December 2026 · `neo-jspace-20261215` and `neo-jspace-20261215-entry`**

A 32-coordinate message derived from Qwen3.5-0.8B supported private sign queries in two frozen MiniLM checkpoints on a new panel of 128 objects. Both checkpoints used **the same J vector per object**. A receiver-specific linear inverse reconstructed an estimated continuous input before attention. B answered **196/256** correctly, C **211/256**. Both met all five prespecified comparisons, including a change of physical question at fixed scoring direction. The earlier direct hidden-state transplant failed, and it failed again on the new panel.

The bounded finding is that a common coordinate system can preserve object identity and support query-dependent responses **with calibrated reconstruction** in this numerical world. A simple supervised decoder read **245/256** from the donor message. The camera bypass scored **256/256**. The results establish neither a neural performance advantage nor a universal language, a memory-saving inference engine, general-purpose latent communication, or retrieval of linguistic facts.

## Fresh comparison after the first failure

The first study recovered identity in J yet lost useful responses inside the receivers. Even transplanting the correct receiver's own full single-position state failed to reproduce native behavior. That motivated a separate preregistration, key, independent draw and prediction commit. All models, sensors, public examples, 32D shared frame and depth-four alignment remained fixed. The test data were new. Both studies used the same population law, eight signed attributes and eight nuisance dimensions. This is a new sample from a known distribution.

For each head, fit a linear inverse from its 512 public depth-four codes to **its own original continuous embeddings**. At test time the frozen J map predicts the receiver code from the donor. Feed the reconstructed embedding before the first block, next to the private question. No recipient sees a true test object in this follow-up. Native scoring uses the question slot after six blocks, relative to the midpoint of positive and negative prototypes. The late comparison uses the earlier block-four replacement and its earlier readout. This intervention changes position of entry, representation and reference signal together. It cannot isolate which change explains the gain.

| Fresh panel, 256 decisions | B · all-MiniLM | C · multi-qa-MiniLM |
|---|---:|---:|
| **J before attention** | **196 · 76.6%** | **211 · 82.4%** |
| 95% subject-bootstrap interval | 71.1–81.6% | 77.7–86.7% |
| Same J at block four | 128 · 50.0% | 129 · 50.4% |
| Next subject, norm matched | 118 · 46.1% | 133 · 52.0% |
| Disabled tape writes | 122 · 47.7% | 135 · 52.7% |
| Other physical question, same requested axis | 175 · 68.4% | 182 · 71.1% |
| Fixed read direction | 172 · 67.2% | 189 · 73.8% |
| Linear readout on mapped receiver code | 224 · 87.5% | 218 · 85.2% |

The 256 decisions came from 128 two-question clusters, with 131 positives. Both receivers were correct together on 170 decisions, and on both questions of 58 objects. The early readout can exploit message content even with the wrong physical question because the scorer knows the requested axis. This is why we required an additional gain when the receiver got the correct question.

| Early minus control | B gap, 95% interval in points | Holm p | C gap, 95% interval in points | Holm p |
|---|---:|---:|---:|---:|
| Half | +26.56 [21.09, 31.64] | 2.26e-14 | +32.42 [27.73, 36.72] | 1.90e-21 |
| Late transplant | +26.56 [17.97, 35.16] | 6.81e-8 | +32.03 [24.22, 39.84] | 1.14e-11 |
| Next subject | +30.47 [21.48, 39.45] | 6.01e-9 | +30.47 [22.66, 38.28] | 1.59e-11 |
| Disabled writes | +28.91 [21.88, 35.94] | 7.57e-12 | +29.69 [22.66, 36.72] | 1.02e-12 |
| Other question | **+8.20 [1.17, 15.23]** | **.01656** | **+11.33 [5.47, 17.19]** | **.000576** |

The gate used at least 60% correct, a point-estimate gain of at least 8 points over the four non-chance controls and adjusted one-sided p ≤ .05. B cleared the question margin by only 0.20 points. Both confidence intervals extend below 8 points. The tests address zero gain. They do not establish a population effect above the engineering threshold. Among 67 subjects with opposite signs, intended versus crossed scores were 103 versus 90 of 134 for B and 111 versus 94 for C.

### Post-opening sensitivity analysis

Use one normalized mean read direction across the eight axes. Exchange its two outputs per subject. Correct totals fall from 172 to 136 in B and 189 to 141 in C. Paired sign-exchange p-values after Holm for these two additional tests are .000715 and .0000193. The fixed direction still uses a question-specific centering vector. Within-axis positive-versus-negative AUC removes the effect of constant offsets. Macro AUC was .772 for B and .781 for C. The following are descriptive small subsets.

| Axis (one-based) | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Decisions | 35 | 41 | 37 | 25 | 25 | 28 | 39 | 26 |
| B correct, main readout | 33 | 33 | 25 | 20 | 18 | 24 | 29 | 14 |
| C correct, main readout | 32 | 37 | 36 | 19 | 19 | 23 | 29 | 16 |
| B fixed-direction AUC | .928 | .913 | .681 | .813 | .679 | .885 | .834 | .442 |
| C fixed-direction AUC | .856 | .881 | .950 | .708 | .865 | .792 | .679 | .515 |

The eighth axis has the smallest designed amplitude and weak discrimination. Causation by amplitude is untested. In 20,000 whole-subject reassignments, none matched either main score. Raw permutation p with the observed arrangement included was 1/20,001 per head. These checks were added after opening and do not revise the registered decisions.

## The original block-four result

The primary panel had 128 independent subjects and 256 decisions, including 134 positive signs. Random guessing earns 128 in expectation. Each interval resamples whole subjects, keeping both questions together (20,000 draws). The original nine one-sided hypotheses used exact paired sign exchange with Holm correction. **No one-sided gate passed**. The eight-eligible-subject comparisons take p = 1 by design.

| B, late transplant | Correct / 256 | Accuracy | 95% interval |
|---|---:|---:|---:|
| Paired Procrustes, 32 | 120 | 46.9% | 40.2–53.5% |
| Same message, other physical question | 144 | 56.3% | 50.0–62.5% |
| One read direction for all questions | 113 | 44.1% | 37.9–50.4% |
| Next subject, matched norm | 136 | 53.1% | 46.9–59.4% |
| Incorrect calibration pairs | 116 | 45.3% | 39.5–50.8% |
| Identity map | 139 | 54.3% | 48.0–60.5% |
| Random orthogonal map | 135 | 52.7% | 46.9–58.6% |
| Unpatched decoy | 121 | 47.3% | 41.0–53.9% |
| Own true singleton, full state | 137 | 53.5% | 47.3–59.8% |
| Own true singleton, 32 | 134 | 52.3% | 46.5–58.6% |
| Native object and question together | 238 | 93.0% | 89.8–95.7% |
| Ridge reading A32 directly | 249 | 97.3% | 95.3–99.2% |
| Ridge reading mapped B32 | 222 | 86.7% | 82.4–91.0% |
| Supervised raw camera, 16D span | 256 | 100% | 100–100% |

Disabled writes caused 256 exact zero margins, scored as 128 points. Same-slot reinsertion reproduced the full unmodified computation exactly in both networks. Cutting all upper attention edges from the question to the object as a source made the question output identical for active and null replacements. A computed effect reaches the query through attention. Its sign was unreliable.

The primary change versus matched shift was −6.25 percentage points (95% interval −15.63 to +3.13). Against the other physical question it was −9.38 points (−16.02 to −2.73). On the 70 subjects with opposite correct signs, the intended questions scored 63/140 versus 82/140 crossed. Among self-transplants with full state, the crossed control scored 165 versus 137 intended. C had the same practical problem with 127/256 using its own full singleton and 236/256 native. These are large failures of the intervention even before any foreign map is involved.

| Coordinates | 8 | 16 | 32 | 64 | 128 | 256 |
|---|---:|---:|---:|---:|---:|---:|
| B correct | 141 | 129 | 120 | 127 | 130 | 120 |
| Accuracy | 55.1% | 50.4% | 46.9% | 49.6% | 50.8% | 46.9% |

The largest descriptive count, 141/256, has a 48.8–61.3% interval. Width increases did not resolve the deficit. Unordered common-cloud alignment scored 137/256, disjoint clouds 134/256. Marginal residuals were ≤9.1 × 10⁻¹² and reordering either training set had zero numerical effect. A converged coupling does not imply useful registration.

**Inaccessible-attribute proxy.** B missed 18 native questions. Eight became correct under a half-strength cue and were readable by the A ridge. The transplant recovered 4/8 versus 3/8 shifted and 2/8 under wrong pairing. These came from eight subjects, below the minimum of 20. Across all items there were 9 improvements and 127 regressions relative to B native. A retrieval claim about stored facts would need an entirely different task.

## Shared J, identification and use

SHA-256 of the exact shared 128 × 32 array was `30d8b2582ac91855477b19581bd9ac8cfc5e45f04a05b528801a572c88ca00b8` at both heads. A common orthogonal rotation changed reconstructions by at most 8.89 × 10⁻¹⁶. Effective variance ranks were 16.39 in A, 6.00 in B and 6.11 in C. No assumption of 32 independent dimensions is warranted.

| Representation | Top 1 / 128 | Top 5 / 128 | Median rank | Mean reciprocal rank | Signs / 256 |
|---|---:|---:|---:|---:|---:|
| J → B | **77** | 122 | 1 | .751 | 118 |
| J → C | **80** | 121 | 1 | .764 | 132 |
| Direct B | 79 | 122 | 1 | .761 | 120 |
| Direct C | 80 | 121 | 1 | .768 | 138 |
| AB · BC | 78 | 121 | 1 | .751 | 116 |
| AB · BC disjoint edges | **68** | 120 | 1 | .709 | 126 |
| Ordered 512-anchor profile in B | 51 | 114 | 2 | .609 | — |
| Ordered 512-anchor profile in C | 48 | 114 | 2 | .578 | — |
| Mean of top five similarities in B | 0 | 8 | 55 | .045 | — |
| Mean of top five similarities in C | 1 | 7 | 54.5 | .051 | — |

Both J heads ranked the right object first on **66 of the same 128 subjects**, and in their top five on 119. Mean matched versus shifted cosines were .596 versus .015 for B and .585 versus −.002 for C. The direct maps perform comparably. The common coordinate system supports identity matching here without evidence of a performance gain over pairwise fits. The ordered profile retains substantially more identity than the earlier scalar J diagnostic, which averaged .773 in A and .877 and .874 in B and C.

**Independent identity check.** Under a uniform random bijection of the 128 identities, a fixed predicted top-one assignment expects one correct. For any k designated rows, the probability all k match is at most (128−k)!/128!, and zero for conflicting assignments. A union bound over row subsets and two heads gives min(1, 2/k!). This remains valid for dependent nearest-neighbor assignments under that null. Bounds are 1.38 × 10⁻¹¹³ and 2.80 × 10⁻¹¹⁹ for the two counts, conditional on fixed predictions and exchangeable labels. This secondary calculation concerns identity alone. It says nothing about reasoning, general language, independence of architectures or advantage over a linear baseline.

The shifted J sign controls scored 137 and 131. The disjoint bridge shift scored 132. Corresponding live-minus-shift gaps were −7.42, +0.39 and −2.34 points. The whole-subject permutation check (19,999 permutations plus observed) gave unadjusted p = .9553 for B J, .34255 for C J and .66405 for the disjoint bridge. That closes the original functional claim as a failure even with clear identity structure.

## What crossed the boundary

A, B and C are Qwen3.5-0.8B BF16 in its lossless HOLO archive, all-MiniLM-L6-v2 and multi-qa-MiniLM-L6-cos-v1. The two receivers share the MiniLM architecture. Each has six blocks and twelve attention heads. Each network sees a different fixed random linear camera. An object has eight signed continuous properties plus eight nuisance coordinates. The generator randomizes sign, scale and nuisance, then normalizes. The key selects two distinct axes per subject. Each answer is the sign of one coordinate. The sender gets no axis. The recipients get their questions and an unrelated decoy. They have no access to the original test objects during prediction.

The experiment used continuous vectors from end to end. Qwen accepted a continuous embedding, retained five intermediate block exits, reached the final hidden layer for conformance and stopped before vocabulary projection. MiniLM used position and segment embeddings, bypassing the word lookup table. There were no token IDs, candidate words, prompts, decoded outputs or model server. This is a test of continuous attribute transfer. The fixed cameras, paired calibration, signed prototype design and common synthetic world all supply structure.

With 512 public single-object observations in each view we estimated a center, principal axes and a single RMS radius per width. An additional 64 independent objects chose the depth by downstream performance. Only that stage could use validation signs. The fifteen validation scores below are counts out of 128 and have selection bias.

| Qwen exit | B after 1 | B after 2 | B after 4 |
|---|---:|---:|---:|
| 1 | 67 | 71 | 62 |
| 4 | 64 | 65 | **79** |
| 8 | 53 | 69 | 69 |
| 12 | 58 | 65 | 61 |
| 18 | 58 | 67 | 63 |

Geometric error favored 1→1 (0.4433) over 4→4 (0.8639). The study used the preregistered functional choice of 4→4 everywhere. There is no test-set claim that this cut was best.

For each new subject, V12 takes the centered 1,024-component FP32 donor state and BF16 rows of its fixed PCA matrix. Eight programs produce 32 coordinates each. Every arm uses a prefix of that live vector. A ninth program disables the first bank. The selected message contains 32 binary64 numbers (256 bytes). The full research packet includes the other widths and disabled control, 2,304 bytes per object. This is a bandwidth sweep. It makes no memory or speed claim.

The receiver starts with two positions, the decoy and the private question. It runs four blocks, transplants the mapped state into position zero, then executes both remaining blocks with full attention. The lower question slot stays byte-identical and may retain decoy information. The score uses position one's output change relative to inserting the calibration center, projected onto a direction defined by positive and negative synthetic exemplars. The exact-zero control receives half credit. The crossed control switches the **physical** question response while holding the axis used by the scorer fixed. A separate diagnostic uses one average direction for every axis.

## Why shared J has its own test

The rows of the three normalized calibration matrices are X_A, X_B, X_C. Generalized orthogonal Procrustes alternates the polar factors of XᵢᵀM with a centroid M equal to the average of XᵢUᵢ for twelve steps. We form z_J = z_A U_A once. B takes z_J U_Bᵀ and C takes z_J U_Cᵀ. The heads then use their own training scale, PCA basis and center. Rotating every factor on the right by the same orthogonal matrix preserves this composition. The check catches orientation errors. It cannot establish semantic alignment. The paired J fit uses all three views, so it has access to direct A–C correspondences.

The stricter bridge restricts its A→B alignment to the first 256 calibration subjects and its B→C alignment to the second 256. Public PCA marginals still use all 512. B supplies the coordinate system at inference. There is no additional B forward pass between A and C in this composition. A held-out identity ranking compares the transmitted state to every true singleton activation from the receiving model after the prediction seal. Only this diagnostic has a 128-candidate gallery.

The unordered transport estimator independently sorts the two clouds, initializes a transport plan from pairwise distance profiles, and alternates entropic Sinkhorn transport with a polar update. Its two versions use the same unordered public population or disjoint halves. Neither estimator gets row IDs. Both inherit a depth selected using paired validation. This is an approximate local method and carries no optimality guarantee.

## Execution, custody and limits

The first eight 32-coordinate banks and their 128 matched first-bank controls ran in V12 on CatCAS. Its CPU-only TCG guest performed the projection arithmetic and data-dependent routing. Qwen and the two MiniLM networks ran outside the guest on the same machine. The follow-up used the first bank alone plus matched disabled writes. No model ran on the workstation. No server was started.

| Quantity | Original | Fresh ingress |
|---|---:|---:|
| Qwen observations including checks | 726 | 136 |
| Recorded V12 programs | 1,152 | 256 |
| Additional registry boots | 1 | 1 |
| Live integer products | 33,554,432 | 4,194,304 |
| Independently reconstructed first tape updates | 1,152 | 256 |
| Maximum absolute difference vs floating-point projection | 2.22 × 10⁻¹⁶ | 2.22 × 10⁻¹⁶ |

The live harness required exact equality of guest dyadic accumulators to an integer oracle, correct trace, branch and bus data, and exact return of the seeded 16 KiB tape at each program exit. A separate packet reader reconstructed arithmetic and first physical updates from saved bytes on CatCAS. Original live routes split 557/467 between consumers 43 and 45. All 128 disabled originals took 43. No power failure, physical RAM fault or hostile-monitor resistance is implied. Evidence retained on the host includes classical activations, programs, control metadata and messages. This is bounded arithmetic on borrowed memory. It does not establish any catalytic memory advantage or full-model execution inside the tape.

The unmodified strict Qwen worker and instrumented graph agreed on six final probe vectors, including the historical digest. Four two-position MiniLM probes per checkpoint agreed with separate FP64 evaluation within 2.74 × 10⁻⁶. These are probe checks. They cannot prove numerical equivalence for all inputs. All trials required finite results. The system recorded no swap or OOM events in the measured cgroups. Weights were read-only. CPU workers, private model state, heap and guest processes exited. No shared KV or CUDA state was used. Retained classical records remain available. A complete physical rollback of the host is outside the claim.

The local coordinator committed SHA-256 digests of the keys before test inference and kept the keys off CatCAS. The sender received no private questions. Original subjects and receiver order differed. The receiver service was denied direct access to the source packet, guest run directory, donor archive and sender receipt. It received the reordered numerical wire, query and decoys. The original native-reference service gained access to the reordered true objects after the prediction commit. The follow-up had no native reference stage. These controls address accidental leakage. The coordinator and CatCAS admin remain trusted.

### Evidence trail

All paths below are relative to the Neo3000 checkout. The parallel lab copy is for reading. To verify, use the Neo checkout with Git history, Python 3.14 and NumPy 2.3.5. The remote environment used Python 3.13 and NumPy 2.2.4. The audit verifies raw margins, custody, grouped statistics and pinned receipts. A full physical reproduction requires the private model archives and CatCAS packet store. Do not run an already consumed acquisition ID.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
H=tools/qwen35-small-probe/qtape/holo
J="$H/jspace"
python3 -B -m unittest discover -s "$J"
python3 -B -m unittest discover -s "$H" -p 'test_*.py'
python3 -B "$J/audit.py"
python3 -B "$J/crosscheck.py"
python3 -B "$J/entry_audit.py"
python3 -B "$J/entry_crosscheck.py"
```

Use `STUDY.md` and `ENTRY.md` under that directory for the protocol. Receipts under `lab/neo-jspace-20261215-*` include the complete validation grid, per-item margins, held-out ranks, commitment openings, intervals, all adjusted tests and the independent packet checks. The original nine and follow-up ten tests form separate families. A second accountant independently regenerates the signs and query order and convolves grouped binomials using exact integer counts. It checks all 19 comparisons. Bootstrap intervals are pointwise, conditional on calibration and models. Sign-exchange p-values rely on within-subject exchangeability. Cyclic controls reuse messages across subjects. The additional whole-subject permutation diagnostic has a different null.

The state intervention and self-swap were motivated by [Plato's Key](https://hazyresearch.stanford.edu/blog/2026-11-25-platos-key). The model inputs, synthetic population, cameras and statistical targets are specific to these experiments.

### Commit order and resource accounting

| Event | Neo3000 commit |
|---|---|
| Capture design and engineering | `f42939c` |
| Original preregistration and public calibration | `a8231e5` |
| Frozen validation selection | `6929916` |
| First scoring and receiver lock | `5e36ed5` |
| Primary predictions sealed | `e7e8be6` |
| Native references sealed | `b4466f9` |
| Primary opening and new preregistration | `e08fba4` |
| Fresh receiver and analysis lock | `65b14d9` |
| Fresh predictions sealed | `1886084` |

The second shared-array SHA-256 was `459c9fcdbf1abe8844cdc587d702eeaa32e52c7e76eea8ee8eb315e0bcff8c6a` at both heads. Maximum gauge discrepancy was 6.67 × 10⁻¹⁶. The two report digests are `b7e257c022b069ab0e885af41e96d5a70d37a6959d6b8dee214b85f3e908306e` and `9d05b282759a1cc878d1a991422125e6f88ec78e7c87609b0158971cf4891d96`. Recompute the post-opening checks using `python3 -B "$J/sensitivity.py"` and compare to `lab/neo-jspace-20261215-entry-sensitivity.json`.

Recorded stage timers sum to 987.42 and 250.87 seconds. They exclude some setup, deployment, preflight and external verification. Peak measured cgroup memory was 1,682,841,600 and 1,682,669,568 bytes respectively. Smallest sampled available memory exceeded 28 GiB. Timing and memory apply to CatCAS CPU runs. No GPU performance measurement or equivalent-compute saving follows.

The next falsification should freeze the whole adapter, move to a different receiver family and input distribution, and remove even the axis-specific score centering. Separate entry depth from reconstruction by testing both under the same readout. Preserve the weakest-axis results and the linear baselines. A fresh inaccessible-attribute study also needs a sample sized for the rare eligible subset.

**Reproduction incident.** First-time scoring wrote the registered opening and original report correctly. Later read-only verification initially passed the metadata fields `id` and `records` twice. The corrected reader takes only the four opening inputs and independently reconstructs both metadata fields. The guard pins the original and repaired SHA-256 values, reverses the three reader edits in memory for the historical Git comparison and rejects any scoring change. Both original result digests reproduce. No new inference or substitute measurement was needed.
