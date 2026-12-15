# Frozen transfer through a 32-dimensional common frame

Study `neo-guarded-j-20261215`. Prospective. This is a continuous vector
experiment on CatCAS. All inputs enter at the embedding boundary. No tokens,
vocabulary projection, language targets or answer-bearing payloads enter
the model. This is a distinct trial from the layer-zero neural chain. The
sender uses the established block-four tap and the guarded mixed guest.
This design does not assume a successful chain result.

## Questions and decision criteria

1. Can the exact V15 coordinate system remain fixed? Use all 512 original
   calibration objects and the frozen block-four Qwen PCA basis, scale and
   three orthogonal maps. Require the three previous SHA-256 values.
   Neither evaluation set enters this step. The source is the lossless
   Qwen3.5-0.8B BF16 archive and the V15 capture worker.
2. Can an additional architecture receive the same bytes? Keep B and C
   (all-MiniLM-L6-v2 and multi-qa-MiniLM-L6-cos-v1). D is
   sentence-transformers/all-mpnet-base-v2 revision
   `e8c3b32edf5434bc2275fc9bab85f82640a19130`, F32 weights SHA-256
   `78c0197b6159d92658e319bc1d72e4c73a9a03dd03815e70e555c5ef05615658`.
   Its 12 layers, 768 coordinates, learned relative position biases and
   64-wide attention heads differ from MiniLM. These are still related
   encoders. Align its calibration-only coordinates to the old centroid
   with an orthogonal Procrustes fit. Never update the centroid using D.
   Use a separate camera and check the two-position MPNet forward against
   an independently expressed FP64 implementation (max absolute error
   below 0.0005). MiniLM uses the original 0.0003 check.
3. Does a shared scoring rule work? Each frozen receiver has exactly one
   calibrated direction. Present opposite physical questions paired with
   the same object and take half the difference of the final **query slot**
   vectors. Score it by one dot product. No question identity, per-axis
   direction, question-conditioned centering or candidate set enters this
   readout. Fit one vector per encoder to continuous signed projections of
   the 512 calibration objects using a balanced permutation of eight
   single-axis questions, seed 330670. Zero intercept, regularization
   0.01 times total squared feature energy divided by the smaller feature
   dimension. This is supervised calibration, not zero-shot understanding.
4. Does it transfer across distributions and compositions? On each of two
   new panels ask one signed coordinate and one normalized signed sum or
   difference of two other coordinates per object. Both signs count.
   The shift panel has independently signed magnitudes from 0.1 to 1.9
   with Gaussian nuisances of standard deviation 0.5. The independent
   replication has Gaussian attributes with scales from 0.7 to 1.4 and
   uniform nuisances in ±0.75. Normalize every subject to unit norm.
   These are linear combinations, not a test of general logical reasoning.
5. Does tape reconstruction preserve the unrounded decision? Use the
   same rank-16 affine reconstruction protocol and zero-word-distance
   guard on two distinct tape seeds. Induce one low-bit change in each
   repeated row and require recovery of all 128 rows for each model.
   Require zero false rollbacks. Consume the independently guarded clean
   result. Compare every live sign with the full dense affine map. Report
   the numerical error even if all signs agree. The receiver uses two
   projections as redundant checkpoints and separate OP55 calls. N571 is
   the separate native recurrence test. No claim of autonomous correction
   or single-boot end-to-end communication follows.
6. Could an easier mechanism suffice? Include a null message, randomly
   rotated coordinates at preserved norm, a different object with the
   same two questions, swapped question scores and a severed attention
   edge for all blocks. A depth-four arm permits object-to-query flow only
   after layer four with the same inputs, reconstruction and readout.
   Include calibrated donor-only ridge and a direct raw-camera ridge.
   A neural benefit would require separate evidence against those controls.
7. Can the entire result be replicated blind? Run both panels under the
   same calibration seal. Do not inspect answers or score either panel
   until all four sender and receiver files are committed. Publish the
   committed keys only then. Keep negative outcomes and every arm.

## Custody, precision and statistics

The two secret seeds were generated independently and stored outside the
worktree. Their SHA-256 commitments are
`53c1185cff768895404c5061934aecd18546369725cc50526057364db034eccb`
and `60941e1c6ed35590dcef99f3d9492ebc66a2c1d140bc83e3f0dc3ebd7ad5c186`.
The local coordinator derives separate HMAC streams for objects, questions
and order. Issue only source inputs before each sender seal. The sender
never receives questions. Permute the 128 emitted messages. The receiver
gets exactly 32 binary64 coordinates per row and the physical queries.
Mask the model archive, both source payloads, the sender JSON and trace
files and the ordinary run store in its private systemd namespace. Bind an
empty receiver-only store at runs. No private key goes to CatCAS. Confirm
inaccessibility from inside the role. Each role creates a single-use ticket.

The 128 subjects form 64 disjoint pairs, each sharing both questions.
Within-pair swaps preserve the exact queries, encoder and schedule.
Compute half-credit for exact zero. Use all pairs. Report 20,000 paired
bootstrap 95% intervals. Use exact one-sided paired sign exchange under
the cluster-symmetry assumption, including ties, and Holm correction over
42 primary comparisons. Each panel and model has separate tests against
chance on simple and compound questions and five paired tests against
controls on the whole panel. Each comparison requires adjusted p ≤ 0.05
and at least eight percentage points improvement. Require all 42 for a
transfer pass. Dense sign agreement and exact byte recovery are independent
precision gates. No optional stopping. A failed primary endpoint is reported
as such even if a narrower subgroup performs well.

The code and source identities precede model contact. The final calibration
receipt must be committed before generating either hidden input panel.
Freeze both sender records before delivery. Commit both receiver records
before opening. Retain the private, content-addressed inputs and replay
traces on CatCAS. Check continuous row and model hashes, score the fixed
panels and archive results without changing any scientific condition.

## Operational sequence

The custodian operates from the Neo3000 root. Keep `KEYS` in the retained
private allocation and `OUTPUT` in a separate, disposable managed payload.
The commands below name phases, not a request to start any experiment.
The pinned CatCAS service appends the controller's SHA-256 as the **last**
argument for every role. It uses a fresh, single-use unit per role under
the same CPU and memory policy as the port. Verify new binary hashes on
CatCAS before running. Stop on incomplete tickets or failed receipts.

1. Run `study.py calibration CONTROLLER` on CatCAS, retrieve the immutable
   calibration receipt, check B/C/D conformance and commit it in Neo3000.
   Keep its parameter archive private. CAL denotes its JSON SHA-256.
2. For each NAME in shift and replica, locally run
   `python3 -B "$G/panels.py" source "$KEYS" NAME "$OUTPUT"`. Deliver
   only the source file, bound as g-j_source by SHA-256. Run
   `study.py NAME-sender CAL SOURCE CONTROLLER`. Expect two registry
   calls and 48 programs of eight rows per panel. Commit both sender files.
3. Locally run `python3 -B "$G/panels.py" deliver "$KEYS" NAME "$OUTPUT"`.
   Deliver the channel and query bytes as g-j_channel and g-j_queries.
   Bind an empty, dedicated directory named
   `relay/neo-guarded-j-20261215-NAME-receiver-store` over runs. Mask models
   and the six relative paths in DENY using absolute InaccessiblePaths in
   the service namespace. DENY consists of both g-j_source files in bin
   and both pairs of `relay/neo-guarded-j-20261215-NAME-sender.json` and
   `.trace` files. Run
   `study.py NAME-receiver CAL WIRE QUERY DENY... CONTROLLER`. Expect two
   registry calls and 240 programs with 2,304 rows per panel. Verify
   and commit both receiver files. Store the manifest hashes with the results.
4. After all five records are committed, locally run
   `python3 -B "$G/panels.py" reveal "$KEYS"` and
   `python3 -B "$G/score_study.py"`. Archive both outcomes and their
   failed predicates. Never regenerate keys to alter an outcome.

## Supplemental packet audit before opening

Added after committing the protocol and before calibration. The scientific
model code, hidden commitments, sample sizes, query generation, readout,
contrasts and decision thresholds remain frozen at `775038d`. The audit
is a separate test of the evidence for the transport layer.

After both complete receiver receipts have been committed, run
`j_witness.py CAL SHIFT_SENDER REPLICA_SENDER SHIFT_RECEIVER REPLICA_RECEIVER CONTROLLER`
under the capped CatCAS CPU service. Each argument is the SHA-256 of
the corresponding committed JSON or the witness implementation. It
needs the original role records, the pinned V15 witness and the private
packet stores. It runs no model or VM. Preserve any failure, publish
the separate witness receipt if complete and retain the original scores.
Opening and statistical adjudication do not depend on a favorable replay.

The witness checks both transport and logical opcodes, every returned
word in the integer projection and checkpoint packets, row closure and
the initial and final 16 KiB tape digests. The frozen matrices must match
the packet bytes. The 48 sender programs per panel must reproduce the
declared common messages under both tape seeds and the disabled control.
The receiver audit derives each affine projection's quantization from
the physical wire, the calibration parameters and the registered rotation.
It checks the precise low-bit intervention for every subject, both OP55
selections, and the actual byte digests submitted to the six distinct
encoder paths per model. It also recomputes the direct donor control.
A complete positive verification requires both panels, 576 original
programs, 5,376 rows and the same five role hashes. Report the logical
packet traffic and serialized trace size separately from peak residency.

The public fixture uses the original Python wire with simulated guest
replies and a deterministic arithmetic readout. It does not measure model
transfer. Private replay starts from the sender's recorded integer inputs.
It recovers the sender's binary scales from the emitted messages. It does
not independently recover the original pre-quantization Qwen hidden states,
rerun the three encoders or verify neural behavior from hashes alone.

## Pre-panel instrumentation amendment · 15 December 2026

The original six-step IEEE diagnostic exposed an ambiguity in the
tokenizer-free CPU input path. For IMRoPE the embedding route consumes
four positions per observation whereas the automatic position builder
initializes only one. The independent J-space capture clears state before
each observation. Make all four singleton coordinates zero explicitly.

Before generating hidden inputs, run `position_sender.py positions CONTROLLER`.
Require exact bit equality on all 2,949,120 FP32 words from the 576 historical
calibration and validation inputs at blocks 1, 4, 8, 12 and 18. Keep the
original reset probes, archive, CPU settings and static libraries. Record
every discrepancy. If conformance fails, stop before creating either source.
If it passes, commit this proof and the original calibration separately
from both hidden predictions. Run each sender with
`position_sender.py NAME-sender CAL POSITIONS SOURCE CONTROLLER`, where
POSITIONS is the SHA-256 of that proof. It calls the original sender with
the explicitly positioned capture and records both controller identities.

This supersedes the sender entry point in step 2 above. The frozen study
implementation, established maps, receiver entry points, key commitments,
sample sizes, controls, statistics and thresholds remain unchanged. The
proof is an additional prerequisite for accepting sender evidence.
