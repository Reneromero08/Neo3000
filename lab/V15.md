# A real Qwen projection and a shared J channel on V15 dirty tape

**Neo3000 · CatCAS · 15 December 2026 · neo-v15-j-20261215**

**One Qwen matrix product survived a real substitution.** The V15 guest computed the integer partial products for the entire first recurrent block's beta gate. After exact host recombination, all 512 pre-sigmoid FP32 values matched the native CPU implementation. With the native multiplication absent from that block, all 32 final hidden vectors matched byte for byte. With the input writes disabled, every final vector changed.

**One shared message served two different receivers.** A Qwen observation became a single 32-coordinate vector in a calibrated common frame. V15 reconstructed two separate neural inputs. The recipients answered 197 and 202 of 256 private sign questions correctly. Both passed the registered comparisons. A supervised linear reader answered 247 and a raw sensor reader answered all 256.

These were **two separate experiments**. The projection substitution was tested on its own panel. The communication trial used native Qwen up to the sender tap. No single run combined all five mechanisms. All inputs were continuous, with no tokenization, token IDs, language generation, vocabulary projection, server or GPU.

| Requested mechanism | Measured boundary | Outcome |
|---|---|---|
| OP57 numerical output | Signed full vectors read back from disturbed cells and consumed downstream | Passed |
| Shared J reconstruction | Same J bytes for both receivers, with recipient-specific inverse maps | Passed all eight comparisons in this population |
| OP55 real-state rollback | Native checkpoint plus proposed gate or final hidden state, zero ULP tolerance | Exact return for every selection |
| OP58 three-way vote | Donor readout and two neural responses | 166 correct, one error, 89 abstentions |
| Factor a real Qwen projection | Whole 1024 × 16 BF16 beta matrix | Exact decomposition passed. Smaller tested SVD failed precision. |

## 1. Scope of the implementation

The opt-in source is in `tools/qwen35-small-probe/qtape/holo/v15/` in Neo3000. `guest.json` pins the AGS V15 source snapshot `46d75a34f2552c53f7ed4d8327ac8edf92df995a`, overlay and ELF. The kernel has 20 modular source entries. The running registry returned 56 registered modules, including opcodes 55, 57 and 58. The largest opcode and the module count measure different things.

The private build admits registry inspection and the three standalone leaves. A tagged NE15 extension supplies numerical OP57, a new ordered-FP32 policy at OP55 and numerical claims routed through the stock three-node function at OP58. AGS source, the ordinary runtime and the serving graph are unchanged. The guest ran under headless x86 QEMU TCG with 128 MiB RAM, a single virtual CPU and no network. The surrounding CPU services used cores 0–5 on CatCAS, priority +12, idle I/O and a private network namespace.

### What the tape did

The guest starts with 4,096 occupied 32-bit words produced by a seeded linear congruential generator. Let the initial word be $d_i$. The live word encodes $v_i$ by addition modulo $2^{32}$. Reading subtracts $d_i$ from the occupied cell. Projection 1 reads those differences, writes its output into a new region, and projection 2 reads that region before writing its own. Serial output is extracted from the final region. The guest subtracts the recorded increments in reverse order. SHA-256 covers **all 16,384 bytes** after the input, intermediate and output stages of OP57, after each row closes and at return. Changing the seed from 17 to 3735928559 left the numerical projections unchanged.

Each integer component is bounded by $2^{26}$. For at most 1,024 products, the absolute sum is at most $2^{62}$. The guest computes a complete signed dot bank before selecting the smallest common binary shift that fits. It rounds ties away from zero at this step. The host handles power-of-two units. A disabled OP57 input leaves the encoded input zero while retaining the same projection factors. This is distinct from sending a zero J vector through an affine inverse, which preserves the intercept.

The guest also retains a **12,288-byte baseline snapshot** for the maximum active span, arithmetic buffers, header and coefficient storage. The host retains classical inputs, emitted vectors, references, weights and the evidence archive. The same tape locations are written and restored across rows within each program. Programs boot fresh guests. Neither a persistent physical tape across boots nor an exclusive store of unresolved inference state was established. The host still performs the surrounding neural computation.

## 2. Shared J with blinded private questions

### Protocol and custody

The reference study used a direct hidden-state replacement that failed functional tests, followed by a successful pre-attention reconstruction. This trial keeps that second interface and changes where its numerical maps execute. Qwen3.5-0.8B BF16 was streamed from the verified lossless HOLO archive. The receivers were all-MiniLM-L6-v2 (B) and multi-qa-MiniLM-L6-cos-v1 (C), separate frozen checkpoints from one architecture family.

The sensor observes a normalized 16-vector with eight independently signed attributes and eight nuisance coordinates. Independent fixed dense cameras map it into 1,024 or 384 embedding dimensions. Archive and checkpoint digests are in the sender and receiver receipts. The 512 training objects, block-four cuts, projection banks and alignments were held fixed. The three map digests matched the previous trial. Generalized orthogonal Procrustes alternates a polar fit to the current reference with a mean of the three aligned views for 12 iterations. The orientation is arbitrary. Paired calibration defines the common frame.

* `6d963eb` committed the plan, HMAC key digest, input digest, numerical ABI, guest and sender. Independent domains select 128 fresh objects, two different private axes each and a permutation.
* `b146e4c` froze the receiver and primary scoring before delivery. The sender saw no questions. Both receivers got the same ordered live and disabled 32-wide vectors plus the private question indices. An isolated receiver packet store and filesystem exclusions kept the actual test objects, donor archive, sender receipt and sender trace out of the receiver process.
* `dfe1431` sealed predictions, margins and votes. `a5e3090` released the key and scores. All 1,216 subject rows across the two earlier panels, their decoys, calibration, validation and this trial were unique. This protects against exact reuse. It does not test distribution shift or provide an independent third-party timestamp.

### Linear interface and readout

OP57 computes the centered 1,024-wide sender state times the 32-column BF16-rounded basis, then the normalized rotation into J. The live sender emitted 128 distinct rows. The two seeds agreed exactly and disabling writes emitted zeros. Maximum absolute discrepancy from the corresponding floating computation was $3.687 \times 10^{-8}$.

Each recipient uses its own map out of J and a ridge regression from that checkpoint's public 32D coordinates to its **own original continuous embedding**. Public coordinates are standardized. With standardized design $Z$, the regularizer is $0.002\lVert Z\rVert_F^2/512$. Evaluate the composed affine map on zero and the 32 coordinate vectors. Include its intercept as the 33rd input. The first 16 singular directions give a 33 × 16 and a 16 × 384 product. The discarded relative Frobenius norms were $1.65\times10^{-8}$ and $1.70\times10^{-8}$. This small tail reflects the low-dimensional sensor design. It says little about the compressibility of an arbitrary neural matrix.

Each reconstructed object is cast to FP32 and paired with a private question embedding before the first attention layer. Both positions traverse six blocks. The answer is the signed projection of the question position relative to the center of positive and negative axis-specific prototypes. The crossed control exchanges the two physical question results **while keeping the scoring axis fixed**. A scorer that knows the axis can recover some information even from the wrong question.

| On the 128 new objects | B | C |
|---|---:|---:|
| Correct on tape | **197/256 (76.95%)** | **202/256 (78.91%)** |
| 95% subject-bootstrap interval | 71.88–82.03% | 74.22–83.59% |
| Both questions correct | 75/128 | 78/128 |
| Dense ridge reference on the same J | 197 | 202 |
| Agreement with dense signs | 256/256 | 256/256 |
| Max absolute reconstructed input error | 1.7435e−8 | 1.7242e−8 |
| Relative Frobenius input error | 7.9167e−8 | 7.8034e−8 |
| Max absolute margin error | 4.6374e−6 | 4.7512e−6 |
| Smallest absolute live margin | 0.002079 | 0.001090 |
| Next subject with matched norm | 112 | 123 |
| Disabled J plus intercept | 122 | 124 |
| Crossed question | 160 | 171 |
| Supervised linear decoder of mapped coordinates | 227 | 228 |

The dense comparison isolates reconstruction error given the emitted J. The donor projection has its own separate floating reference. There were 133 positive answers. Two questions share each object. The prespecified unit is the object, with ties worth half. Each one-sided paired test enumerates the exact sign-exchange distribution of 128 whole-object differences using dynamic programming. Holm correction spans eight tests. The tests condition on exchangeability of subject-level signs under the null. The cyclic shift control reuses neighbors, so shifted comparisons are especially dependent on this assumption. Intervals are percentile bootstraps over 20,000 whole-object resamples, conditional on the fitted maps.

| Live minus control | B gain (percentage points) | Holm p | C gain (percentage points) | Holm p |
|---|---:|---:|---:|---:|
| Half | 26.95 | 1.02e−15 | 28.91 | 3.05e−18 |
| Next subject | 33.20 | 5.37e−13 | 30.86 | 1.14e−13 |
| Disabled | 29.30 | 3.52e−12 | 30.47 | 9.44e−12 |
| Crossed | 14.45 | 0.000103 | 12.11 | 0.000327 |

All eight comparisons passed the registered point-estimate and significance gates. The 95% difference intervals for the two crossed comparisons are 7.81–21.09 and 5.47–18.75 points. Both lower endpoints fall below the eight-point target. The tests address zero effect. They do not establish eight points as a lower confidence bound. As an exploratory check, among the 67 subjects with opposite answers, live and crossed scores were 106 versus 80 in B and 109 versus 93 in C out of 134.

## 3. OP58 communication and its failure modes

The three signed claims came from a calibrated linear readout of Qwen's message, B and C. The guest recovered each margin from dirty words, checked three distinct valid identities with the expected epoch, then required unanimous nonzero signs. IDs were local test fields with no authentication guarantee. The networks share inputs and calibration. The votes are correlated.

| Vote condition | Issued / 256 | Correct among issued | Errors | Abstained |
|---|---:|---:|---:|---:|
| Strict unanimity | 167 | **166 (99.40%)** | 1 | 89 |
| Negate C | 27 | 25 | 2 | 229 |
| Deliver a different subject to both recipients | 86 | 79 | 7 | 170 |
| Duplicate ID, stale epoch or invalid flag, each | 0 | 0 | 0 | 256 |

The clean vote covered 65.23% of questions. Its unconditional correct yield was 64.84%. Each formerly accepted vote abstained after C was negated, though 27 other cases became unanimous. A shared error survived the clean vote. Simple majority got 225/256. The linear donor got 247/256. The raw sensor ridge got 256/256.

**Exploratory coverage check.** Taking the 167 largest absolute donor margins alone got 167/167. That comparison matches the number of answers, with different selected cases. Of the 89 questions on which the guest abstained, the donor already got 81 correct. The 20,000 subject resamples gave a conditional precision interval of 98.13–100% and a coverage interval of 59.77–70.70%. With one shared error, bootstrap resamples frequently have zero errors. These intervals describe this panel. There is no evidence here for a superior ensemble policy.

## 4. The complete beta matrix inside Qwen

This is a second experiment, registered in `BETA.md` at `30b1d80`. Input seed 151557 generated 32 separate continuous observations. The target is the complete `blk.0.ssm_beta.weight` of Qwen3.5-0.8B, with 16,384 BF16 values. The GGUF descriptor is at byte 10,943,168. Data begin at 10,961,696 + 508,694,656. SHA-256 of all 32,768 weight bytes is `02bab6a0eb77ad51435f77665d173876993d725ca3cd953f90c2b0754735db5e`.

The first worker records the true normalized 1,024-wide input, the native 16-wide output before the sigmoid and the 1,024-wide final hidden vector. A second graph specializes **only block 0**, omitting the native beta multiplication and consuming the supplied words in a custom operator. The operator must run once per forward. The controller checks the same normalized input bytes in both graphs and the supplied bytes at the gate. The recurrent update and all subsequent blocks run normally. Each observation starts with cleared model memory. Six historical fixtures reproduced the pinned final-state digest before and after the interventions.

The native CPU kernel rounds the normalized operand to BF16. A float64 reference using the unrounded activation differed from the native output by 1.997e−3 in relative Frobenius norm. Applying the BF16 conversion reduced that discrepancy to 2.405e−8 before rounding the reference to FP32. A mathematically more precise input can change the target function. Here the precision criterion is fidelity to this exact CPU implementation and checkpoint.

### Exact arithmetic and its cost

Write the rounded input and weight as $X=2^{-23}\sum_i 128^i X_i$ and $W=2^{-30}\sum_j 128^j W_j$. Each operand required four signed limbs, each digit of magnitude at most 127. Let $H$ be block diagonal with eight two-by-two sum/difference matrices, each with rows $(1,1)$ and $(1,-1)$. Then $HH=2I$. The factors for one OP57 evaluation are $W_j H$ and $H/2$.

$$
(X_i(W_j H))(H/2)=X_i W_j, \qquad
XW=2^{-53}\sum_{i,j}128^{i+j} X_i W_j .
$$

Each transformed intermediate is bounded by $2\cdot1024\cdot127^2=33{,}032{,}192<2^{25}$. Each output is an integer of magnitude at most 16,516,096. With these operands, the power-of-two normalizations and shifts discard no significant bits. The guest computes every partial vector. The host adds and shifts arbitrary-precision integers, then rounds once to nearest FP32 with ties to even. A second checker used rational distances to the nearest representable neighbors. The unsplit integer reference is a verifier only.

This is a full-rank factorization with exact arithmetic. It expands work. The 16 digit pairs require 32 programs per seed with two batches of 16. Each seed sends 4,230,144 framed bytes. The guest performs 8,519,680 coefficient products per seed, excluding protocol overhead, versus 524,288 native products for the 32 inputs. Host verification, repeated seeds, graph reruns, archive reads and merging are additional costs.

### Unprotected interventions

Relative error means $\lVert y-y_0\rVert_F / \lVert y_0\rVert_F$ over all 32 objects. Exact comparisons are bytewise on the FP32 values. The number of factor bytes counts only the two signed 32-bit coefficient arrays for one SVD operator. The native BF16 tensor is 32,768 bytes.

| Candidate | Factor bytes | Discarded squared singular mass | Gate relative error | Gate words changed / 512 | Final relative error | Exact final rows / 32 |
|---|---:|---:|---:|---:|---:|---:|
| Exact limb route | Multiple packets | 0 | **0** | **0** | **0** | **32** |
| SVD rank 16 | 66,560 | 0 | 8.308e−8 | 379 | 0 | 32 |
| SVD rank 12 | 49,920 | 2.929% | 0.22068 | 512 | 0.32632 | 0 |
| SVD rank 6 | 24,960 | 13.654% | 0.43483 | 512 | 0.48165 | 0 |
| Disabled rank-16 input | Same factors | — | 1 | 512 | 0.65434 | 0 |

The full-rank SVD met the numerical tolerance at both locations and the terminal hidden bytes happened to match. Its gate changed on all 32 rows, by up to 2.3842e−7 or 718 ordered FP32 steps. It failed the stronger gate. Only rank 6 fit the size criterion, and it failed both numerical tolerances. **No tested compact candidate qualified.**

**Causal scope.** When the gate input was suppressed, all 32,768 final hidden words changed. The external path used that emitted zero vector at the same graph location. This shows that the substituted input mattered to the neural trajectory. Zeroing the gate does not by itself identify the necessity of every limb or show that ordinary RAM could not perform the same arithmetic. The trial did not measure language quality, long-context behavior or generation.

### OP55 state policy

Map negative FP32 encodings to their bitwise complements and nonnegative encodings to the sign-bit-flipped value. Compare maximum unsigned ordered distance across the vector. On any difference the guest reverses the draft increment, emits the accepted prefix and then closes the prefix. A match emits the draft. The rule also distinguishes signed zeros. Nonfinite inputs are rejected.

* The unchanged control passed 32/32. One-ULP corruptions in lanes 0, 8 and 15 were detected and reversed on all 96 trials.
* Across five gate proposals, OP55 accepted 32 exact candidates and reversed 128. The selected states reproduced 160/160 native final vectors in the second graph. **The exact arm matched without correction.**
* At the full hidden-state boundary OP55 accepted 64 and reversed 96. These checks compared the final vectors from unguarded interventions to the native checkpoint. The second guard did not feed a later model step.

This is a checkpoint-assisted policy. It needs native bytes and draft bytes. It cannot autonomously tell that a new prediction is correct. The unprotected paths are the evidence for arithmetic fidelity.

## 5. Evidence, accounting and independent checks

| Stage | Vector or vote programs | Rows | Timed seconds | Peak cgroup bytes |
|---|---:|---:|---:|---:|
| Hardware controls | 11 | 35 | 2.90 | 90,173,440 |
| Sender | 48 | 384 | 111.82 | 1,692,340,224 |
| Receivers and votes | 135 | 2,816 | 105.70 | 157,085,696 |
| Qwen layer trial | 106 | 1,696 | 183.22 | 1,668,255,744 |
| **Total** | **300** | **4,931** | | |

There were 260 OP57, 29 OP55 and 11 OP58 programs, plus four OP42 registry boots outside those counts. Two malformed OP57 fixtures stopped without rows. All reported closures matched. The 300 framed inputs totaled 23,239,888 bytes before duplicate elimination, and the private serialized traces totaled 6,367,102 bytes. The old packet store uses a historical `v12-` filename prefix. The pinned kernel hash identifies the actual V15 build.

The sender used 136 Qwen forwards including probes. The beta trial used 44 native and 332 injected forwards, including resets and controls. Each full model stream required 23,464 reads totaling 1,537,627,008 bytes. There was a separate engineering preflight of six native and twelve injected forwards. Minimum reported available memory was 30,945,677,312 bytes. Reported peak swap and OOM counts were zero. Timers exclude setup, offline analysis, compilation and engineering checks. Service peaks include charged cache and are separate measurements. Model weights stayed read-only. Guest memory closed at process exit, host allocations exited with the isolated services, and no cross-model KV cache or CUDA state was used. Private packet, trace and checkpoint evidence remains on disk.

The original live checks compared every vector against an independent fixed-width integer implementation. A subsequent CatCAS replay at `3048d4c` reopened every retained input and receipt, recomputed arbitrary-precision dot products, all emitted words, midpoint hashes, rollback choices and votes, then checked receiver FP32 input fingerprints. For the J paths, absolute scale is outside the integer packet. The replay recovers compatible powers of two against the original output digests. This consistency check is weaker than reconstructing those scales solely from independent source operands.

For the exact beta path, a separate checker at `60387c2` read the verified HOLO archive and parsed the RMS and beta descriptors. Using only the seed, sensor and source weights, it reconstructed the normalized operands, **all 64 packet hashes and exponents**, and an unsplit nearest-even reference before reading the result receipt. All matched. An initial launch of this checker stopped at the service-name validation because of an underscore. A compliant service name fixed that preflight error without contacting a model or repeating a scientific trial.

| Fingerprint | SHA-256 |
|---|---|
| V15 guest | `1f24ab6ffe26352cc0502ae14eafbee388ebfb0376c08cdb30c438ae626082a4` |
| Qwen intervention worker | `bcfd5775670f16a9237087f2dba9c2a891cd7ee1f8e544a88ede39ec241dee8c` |
| Exact 32 × 16 gate, native and external | `83e2b3fb749f57bbfc7c3bfa903dbd6f61a38147f1e91fb754bbddf52106e09c` |
| Exact 32 × 1024 final hidden state, native and external | `55ed3f5c51956295f0ce34deb969801864ff5cc44f9df788afc267319c6a9f75` |
| Independent private-packet replay receipt | `45c6cb1acd2c1903773868a7d46a4c309a03a60ca9f21eee27fc7589cba145a2` |

Both executables reproduced byte for byte in a second local build using the pinned sources and recorded CPU static libraries. The private model and raw guest packets are absent from Git. Public checks reproduce the scores, key commitments, chronology, hashes and gate decisions. They do not rerun private inference. Independent implementations within one lab provide a consistency check. Independent replication would require a separate operator and fresh preregistered inputs.

### Offline verification from the Neo3000 root

Use a full Git history including the freeze and seal commits. NumPy and Python 3.10 or later are required. No network, GPU, server or model file is needed.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
H=tools/qwen35-small-probe/qtape/holo
python3 -B "$H/v15/verify_all.py"
python3 -B "$H/v15/secondary.py"
python3 -B -m unittest discover -s "$H/v15"
python3 -B -m unittest discover -s "$H/jspace"
python3 -B -m unittest discover -s "$H"
```

The three suites passed 18, 16 and 36 tests. See `PLAN.md`, `BETA.md` and the two build manifests under the V15 source directory. The durable records in `lab/neo-v15-j-20261215-*.json` contain commitments, numerical margins, public reports, private-trace digests and the checker receipts. The source and outcome commits are pinned in the checkers. No consumed trial needs to run again to score it.

## 6. The next discriminating experiments

For shared J, freeze the channel and decision rule before an independent change of population. Use a receiver from a third architecture family, compositional questions, a common readout without axis-specific centering and a donor-margin baseline at matched coverage. Test the same message at more than one entry depth. A failure under those changes would narrow the present claim to calibrated sensor recovery.

For Qwen, generate normalized operands directly from the sensor and archive, omit the reference checkpoint until after the external forward is sealed, and carry the same restored workspace through multiple causal steps. Require exact unguarded results, a limb-specific corruption, measured memory including host arithmetic, and a strong classical streaming baseline. The present evidence establishes a bounded numerical substitution and calibrated transfer. General-purpose latent communication, a fully on-tape neural model, a net memory advantage and unbounded catalytic inference remain open.
