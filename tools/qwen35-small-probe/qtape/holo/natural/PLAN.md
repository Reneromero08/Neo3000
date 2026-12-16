# NEO ∞ first contact with V16 and continuous cues

15 December 2026 MST. ID neo-infinity-164-20261215. This plan precedes
challenge model and tape contact. One key, no score-based selection,
no tuning or retraining. Verify AGS V16.0 standard, digest cb3d6448…
for the release and 1a457de5… for the ELF. Keep its snapshot protection
and charge the resident memory. Add one standalone OP164 to a separate
instrumented image. No server, tokenization, language modelling or GPU.
CatCAS isolated CPU services use at most six low-priority cores, 8 GiB
each with 6 GiB high and no swap. Use the existing private TCG harness.

## Scientific question

Will the current message survive under **addressing by a continuous
Qwen observation**, even after 8,192 writes to four through 32 live
bindings, with a distinct arbitrary owner state returned exactly?
Does the answer change when a fresh perturbed cue replaces the original?
Hold the value, readout and state fixed. Test memory fidelity, cue
generalization and end-task decisions separately. No claim of learned
routing, full Qwen in the guest or unbounded advantage follows.

## Independent units and custody

48 independently sampled scenes. For each, use 32 independent continuous
two-stroke images as cues. A second camera input is the centered unit cue
plus independent centered unit noise of magnitude 0.10, renormalized.
Values come from separate new images, with one polarity pair and one
different-image pair per four addresses. Randomize the orientation of
each pair. Use the two alternatives only during local scoring. All 4,608
continuous inputs go through the same frozen 4-block HOLO Qwen3.5-0.8B
and 32D J projection. Confirm four public references at both ends.
The encoder gets only shuffled observations. The tape worker gets their
order and numeric J bank, with model, raw images and receiver inaccessible.
Send only anonymized unlabelled J rows to the frozen 43,952-entry receiver.
Keep the nonlinear head primary, the linear head descriptive. Check
row-order invariance and the second forward implementation to 1e-11.
Use the prior fit exactly. Keep all outputs and the scoring source in
Git before opening the key. Procedural single-custodian blinding.
A worker that handles operands can infer correlations. No cryptographic
claim of secrecy against privileged access.

## Memory and controls

Use nested widths 4, 8, 16 and 32 per scene. Enroll normalized 32D keys
rounded to signed Q13. Route by nearest squared distance, first tie.
Use a reversible binary spread of each 32-word J vector over 64 columns
derived from the two low bit planes of its key. Require full row rank
over GF(2) at every width. No retry for dependent keys. Invert once per
enrollment. Save only the initial projections along the computed dual
directions. No original tape copy inside the leaf, write-index tag,
growing key log or inverse history. A clean array of projections costs
exactly as much as a table of current values. Include the key dictionary,
masks, stack, I/O, full V16 snapshot and host evidence in accounting.

Use the same sequence with two different incoming tapes. The tape owner
supplies independent unstructured bytes before lending. Borrow 8 KiB of
16 KiB. Verify the full owner digest on return before any outer fixture
cleanup. For each stream first write distractors, overwrite half the
addresses with target messages early, never touch them again, churn
the others with synthetic 32-word distractors, then overwrite the other
half with target messages before each checkpoint. Check after 512 and
8,192 total writes. No reset between checkpoints. The operation sees
keys and values, no query before commitment. Query every address in
shuffled order, once with the original key and once with the second
observation. Exchange adjacent bindings on live tape, repeat the exact
queries and undo. Require swapped vectors and restored state hashes.
Undo all bindings, check zero logical reads and exact owner restoration.
Test bad inputs, interruption and corruption separately on synthetic
data. No continuation from an unverified return.

## Frozen gates

* Mechanical. Both origins must yield identical readouts. All exact
  reads match Q24 rounded J bit for bit, maximum coordinate error below
  3.1e-8 versus J and no changed primary choices versus isolated J.
  Replay every checkpoint against a four-to-32-entry table and the
  closed form for the dirty state. Require correct inverses, exchanges,
  disabled reads, and the original tape after every accepted loan.
* Natural cues. At 32 addresses after 8,192 writes require at least
  90% exact address selections with the perturbed cue. For each panel
  require at least 75% correct two-way decisions and at most five
  percentage points loss versus isolated decoding. Include a wrong-key
  control via the swapped state, the exact compact J table with identical
  routing, a raw input table, and a zero vector control.
* For each panel compare the perturbed arm with 50% using the 48 scene
  means, one-sided sign test ignoring tied scenes and a paired scene
  bootstrap (50,000 resamples, NumPy seed 164016). Require p < .025
  and a positive 2.5th percentile advantage for both. Give two-sided
  95% percentile intervals for accuracies, address hit and paired loss.
  Target-minus-foil inner product above 1e-10 earns 1, below -1e-10
  earns zero, otherwise half. Earlier widths, delay and linear comparisons
  are descriptive. No repeat, checkpoint or second origin adds a scene.
* Report the mechanical and natural-cue verdicts separately. A failed
  natural gate remains a negative result. Evaluate peak memory against
  the exact table even on success. No resource win is presumed.
