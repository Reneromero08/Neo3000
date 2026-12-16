# Lossless HOLO and V12 continuous observations

## Q38 on CatCAS

[NEO ∞ on V16](../../../../lab/NATURAL.md) tests natural address selection
at 4–32 bindings and exact return of occupied bytes. See the
[binary storage proof](natural/PROOF.md), [blind plan](natural/PLAN.md)
and [offline replay](../../../../lab/NATURAL.md#offline-replay).

[Tag-free streaming on dirty tape](../../../../lab/UNTAGGED.md) covers
the OP163 experiment, real CPU head checks and compact controls.
See the [four-address proof](untagged/PROOF.md) and
[offline replay](untagged/REPLAY.md).

[Explicit writes and conditioned reads](../../../../lab/ADDRESS.md)
compares the measured first-block output, three fixed clocks and two
signed 16×16 controls. See the [single-query derivation](address/DERIVATION.md)
and [offline verification](../../../../lab/ADDRESS.md#offline-verification).

[Blind delayed retrieval](../../../../lab/RETRIEVAL.md) compares the
frozen receiver with two small memory rules and isolates a single
recurrent matrix on an unrelated history. The [offline checks](../../../../lab/RETRIEVAL.md#offline-verification)
use the same pinned digits file as the Lab relay study.

[Direction-dependent persistence](../../../../lab/INERTIA.md) covers
the observed Qwen state, the fresh factorial experiment, frozen J
readout, reversible OP162 and the small directional memory control.
Use its [offline replay commands](../../../../lab/INERTIA.md#replay).

## Blinded experiments

Read the [replication record](../../../../lab/RELAY.md). From this directory
run `OPENBLAS_NUM_THREADS=1 python3 -B verify_relay.py "$DIGITS"` on a full
Git history. Use the pinned compressed digits file. No weight file, server,
GPU, guest or network is needed for this audit. The one-use CatCAS contact
programs produced the archived records. Never rerun a consumed identity.

## NEO Relay manuscript and replication

Read the [technical report](../../../../NEO_RELAY.md) before generalizing
the action counts. For an offline release from this directory, set
`PAPER` to a fresh PDF path in the assigned deliverable. The renderer
requires ReportLab, NumPy, libzstd and DejaVu TrueType fonts. Supply a
font directory with `--fonts` if necessary.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B relay_pdf.py "$PAPER"
```

The command runs offline tests and the original audit, recalculates the
four numbered tables and checks archive sizes and five digests. It refuses
a stale table or an existing destination. For machine-readable diagnostics
alone, run `python3 -B relay_analysis.py`. This recomputes scores from
archived vectors without importing the original scorer. The geometry,
permutation and retrieval diagnostics are retrospective.

### Next study, unexecuted

Use `blind.py` for new isolated requests. Preserve the original controllers
and sealed names. The example in `test_relay.py` uses trigonometric features
and in-memory projections. Never use its seed or scores for a study.

1. Before neural contact, record a fresh study ID, code and model hashes,
   fit policy, decision rules, cost ceiling and `commit(secret)` with an
   independent witness. Use a secret 32-byte random value. Keep it and
   every join private until the prediction commitment is public.
2. In the coordinator call `directions(secret, b"goal")` and supply only
   the goals to `sender` with the usual A map, isolated worker and V12 rig.
   Keep the live and suppressed codes. Transmit the calibration frame to
   the fitting stage. The B calibration worker for `fit_receivers` sees only
   training data. Retain fit digests and freeze all settings before testing.
3. `collect_arms` supplies 80-byte requests. The factory from `fit_receivers`
   needs an `open_run` context manager for a fresh worker each neural pass.
   Eight such lifetimes each cover 512 positions. Close the calibration
   workers first. For a real blind replication, run prediction separately
   from the private coordinator. Expose only the fixed-size packets over
   that boundary. Python callables alone give no process isolation.
4. Preserve returned records and codes before revealing the key. Record
   `seal(records)` with the same witness. Give the verifier the unchanged
   records, published seal, revealed seed, prior seed commitment, and both
   code matrices. Call `grade_arms` with these six arguments in order.
   Report the primary transfer test separately from improvement by averaging
   and error against the geometric decoder. Missing or invalid arms invalidate
   the study. The code cannot attest independent custody or publication time.

## Archived V12 study

See [the archive report](../../../../HOLO.md). This opt-in probe leaves the
production runtime and AGS sources unchanged. It uses a private six-thread
CPU worker on CatCAS and a single TCG vCPU per V12 guest. No server.

## Weight gate · neo-holo-v12-weights-20261215

Starting point `d5bbfa8`. The pilot and its exact bitstream are pinned in
`holo.py` and `tape.py`. First compare the complete unpacked stream with
the independent GGUF SHA-256. The additional per-block digests must agree
again before any later random read. No low-rank substitution or rounding
of stored weights is permitted.

The public OP 44 graph now emits all four signed 576-bit accumulators from
each projection leaf. Eight profile groups and one weight group fit in a
single 11-node program, including the two alternative final consumers.
Read a four-row group at offset 519689120 (the first four mixed QKV rows).
Use its fourth BF16 row widened to F32 as input, and repeat the group nine
times as a wiring control. This is deliberately a self-dot calibration.
Each enabled result must equal an independent dyadic dot. Require the
same values from two initial dirty tapes, a changed mid-loan hash, return
of the complete 16 KiB tape including the eight bus words, the recomputed
IR trace, and a change in OP 43/45 destination with all writes suppressed.
No model forward or semantic claim in this gate.

The projection temporarily uses 4,608 bytes of seeded dirty guest storage.
The weights are read-only operands. Seeded bytes, the physical frame
of the VM, the archive block cache and the dense tensors materialized
during model loading are different things. Only the loan and bus are
restored. Duplicated operands and direct post-execution checks count as
ordinary classical evidence. Boot packets remain in private CatCAS runs.

## Embedding gate · neo-holo-embeddings-20261215

Require the sealed weight gate. Compare the same graph ending at the
final normalized hidden state on six independent 1,024-dimensional
Gaussian observations (seed 120815, standard deviation 0.02). Each
observation has position zero and no token IDs. Clear recurrent and KV
state first. Replay observation zero after all six and require exact
equality. Use separate dense and HOLO workers in that order. Compare
every float by digest, require finite and distinct responses. Only
the control opens the original. The archive path must supply over 1 GiB
via checked reads and consume less than three file lengths. Both paths
materialize normal CPU tensors. This isolates the loader and state reset.

## Transfer · neo-holo-bearing-20261215

Require the sealed embedding gate. Keep the graph and checkpoint fixed.
Use one explicit six-CPU threadpool per worker to avoid scheduling six
spinning threads on just two cores. A and B are fresh sequential processes.
Each reads the indexed archive, clears state between observations and runs
the 24 layers with neither a tokenizer call nor an output head. The
supervising test harness knows the inputs, creates the private observations
and scores after both close. The separation is an experimental information
boundary within trusted code, not cryptographic isolation.

**Task.** A sees a bearing. B alone sees a heading. Return the continuous
two-component action in B's local frame. Sample three independent fixed
2 × 1024 Gaussian sensory maps (seed 131215, sigma .02) for A, B and
private heading. No words, vocabulary vectors, answer choices or shared KV.
The goal is grounded directional transfer. A learned sensor and learned
action head are part of this test.

1. Fit each frame on 32 equally spaced bearings at zero phase. Normalize
   centered hidden vectors. Its 36 measurements comprise similarities to
   the 32 BF16 anchor directions and dots with four BF16 QKV rows.
   For training only, ordinary direct products calibrate each frame. Center,
   scale and project onto eight independent principal axes per frame.
   Fit an orthogonal Procrustes map between paired anchors, and learn
   the inverse sensory adapter on B only. J is a nearest-five diagnostic.
2. On the 8 fresh bearings at phase .37 of one step, obtain those
   measurements inside V12 under two matched conditions, with loan writes
   enabled and suppressed. Require the sealed projection checks. Each
   packet carries all signed values. The downstream graph reads the
   eight coordinates derived from them. Branch selection is a diagnostic.
   Neither the winner nor a candidate text is an input to B.
3. Train a linear ridge readout of B's frozen nonlinear features on the
   24 × 24 zero-phase training grid. Combine the received B embedding
   with the independent heading embedding by addition divided by √2.
   All fits use training statistics alone and fixed ridge 0.002 times
   mean squared standardized row norm. Test all eight private headings
   at phase .73 of a step for each held-out bearing. No angle overlaps
   the anchors or the supervised grid.
4. Require mean cosine ≥ 0.8, ≥ 48/64 within 22.5°, and a ≥ 0.4 cosine
   lead over each of disabled writes, shifted messages, shifted private
   headings, wrong training pairs and linear input-only ridge. Require
   p < 0.01 against all 8! sender permutations, preserving heading blocks.
   Report identity alignment, masked weight coordinates and an analytic
   compact solver on the recovered message separately. Only claim a map
   benefit if the aligned route improves over identity. No superiority
   over geometry is predicted. This is a bounded first transfer test.

## Compass readout · neo-holo-compass-20261215

The first panel missed both main accuracy gates despite a strong message.
Its analytic control averaged 11.01° error, versus 33.05° for the raw
network. Retrospective diagnosis on that panel gave 56/64 when averaging
eight receiver views. This diagnostic informed the new hypothesis and
cannot count as confirmation.

Freeze the same model, anchor pairing, training rows, ridge, seeds,
interventions, scoring gates and permutation test. Require the first
receipt without using its observations in training. Use fresh bearing
and heading phases .619 and .293, disjoint from the previous panel,
anchors and training grid. One change to the computation is allowed.
For a given fixed received message, ask B about the eight rotations of
its private heading in 45° increments. Rotate each predicted action back
into the requested frame and average. The complete orbit is already in
the 8 by 8 panel, so evaluate each unique observation once. This costs
eight views per independent request outside a shared orbit. Never average
across different messages. Apply the same aggregation to neural controls
and linear ridge. Keep the analytic comparison independent. Store all raw
views for a paired single-view comparison and require improvement on
the new panel. The number of independent messages stays eight.

## Post-score V13 bridge · neo-holo-steer-20261215

Use AGS `8ee223d56aae04ed17cf8090ffe8e970945a7e2b` and its own registry,
OP 46 and IR compiler, with no V12 plugin injected. The Lab demo uses
fixed numbers in the mode-1 witness. Here the source is the **first**
panel, preserved regardless of its accuracy. Take the first private
heading for each of its eight messages in order. Project the already
scored forward/left action onto four cardinal axes and scale by 100,000,
rounding only this diagnostic. Reject ties, out-of-range and nonfinite
actions. The witness declares four application rows. The top ID is an
action sector. The 248,320-row vocabulary head never runs.

Require four public sectors, rejection of one changed digest bit,
a confirmed OP 46 witness, both control bits, the corresponding consumer
digest checked against a direct run, and the complete tape return. The
standalone corruption control stops at OP 46. The controller builds its
own packets from a pinned receipt and treats any missing or invalid stage
as a failure. A bare SHA-256 seal detects changes, not the identity of a
producer. Guest mode 1 accepts externally computed scores. This test does
not establish an in-guest forward pass or close the inference feedback loop.

## Recheck and build

From NEO, the tests read no model or network. Use Python with NumPy and
the system libzstd. The archive uses a 56-byte little-endian header
(`<8sIIQ32s`, magic NEOHOLO1, block size, count, exact size, independent
source SHA-256), followed by consecutive 37-byte entries (`<IB32s`,
encoded length, transform ID, uncompressed SHA-256). Compressed frames
follow in order without gaps. The Reader first checks the complete raw
stream. On-demand reads are bounded to 1 MiB, with one decoded block of
cache and at most two input blocks needed for an unaligned request.

```sh
H=tools/qwen35-small-probe/qtape/holo
(cd "$H" && OPENBLAS_NUM_THREADS=1 python3 -B -m unittest test_holo test_geometry test_transfer)
(cd "$H" && OPENBLAS_NUM_THREADS=1 python3 -B audit.py)
```

To rebuild, set `R` to the AGS `knowability_bridge/v11_modular_core`
folder and `T` to an allocated disk-backed Scratch payload. Use NEO's
existing [CatCAS CPU archives](../../CATCAS.md). The published V12 and
V13 builds use different entry paths. Never run the live controllers
locally or reuse sealed observation names.

```sh
python3 -IB "$H/../v11/native/link.py" "$R" "$T/v12" --v12 --profile
python3 -IB "$H/../v11/decode/worker.py" build/catcas-cpu "$T/latent" --latent
"$T/latent/worker" --check
python3 -IB "$H/build_v13.py" "$R" "$T/v13"
```

The CatCAS service runs under the inference account, in the existing
private deployment, nice 12, idle I/O priority, no network, CPUs 0–5,
one worker at a time. Use the model in `models`, private content-addressed
artifacts in `bin` and exclusive receipts in `runs`. The archival command
is `python3 -IB holo.py SOURCE FRESH_DESTINATION`. The input must match
the independent pilot digest. On the measured build libzstd 1.5.7 was
used. Rebuilding with a different library can change the archive digest.

| Stage | Pinned implementation | Input and control |
| --- | --- | --- |
| V12 projection | `f0e34f1` | `tape.py public` precedes `tape.py weights` |
| Stream/embedding parity | `57bb6de` | `forward.py`, dense then indexed. Standard thread scheduling. |
| Single view | `c7c9d5e` | `exchange.py`, explicit CPU pool and two sequential model loads |
| Rotation average | `e2e6ec3` | `exchange.py --compass`, new angles and the same explicit CPU pool |
| V13 replay | `steer.py` | `public` precedes `replay`. No new model call. |

The receipts bind the executable and inputs used at each stage. The six
calibration vectors and pilot hashes are reproducible. The classifier
scores and permutation test can be audited from the committed records.
Model execution is required to reproduce the hidden-state evidence.
