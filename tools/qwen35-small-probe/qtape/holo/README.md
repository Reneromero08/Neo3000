# Lossless HOLO and V12 continuous observations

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
