# Prospective test of addressed recall in Qwen3.5-0.8B

15 December 2026 MST · neo-q38-address-20261215 · CatCAS CPU

Can an explicit memory port recover the isolated frozen readout's performance?
Can a cue-aware read of the very same heads rescue corrupted answers? Does
it exceed the previously used signed matrix? A ceiling on clean keys makes
a difficult regime essential. No training, decoder changes, tokenizer,
language head, prompt, generated answer or choice list at the readout.

## Design and custody

Commit a random key hash, input bytes hash, scoring metadata hash, algorithms
and tests below before contact. Public engineering used synthetic vectors
only. Draw 192 independent frames from the pinned UCI digits copy as in
retrieval/design.py, excluding all 288 prior recall and trace source rows.
Use 96 sign frames (X against −X) and 96 image frames (X and Y have
different digit labels). Both have a third stale image Z of a distinct
class. 480 unique records in all. Pool 2×2 pixels, center, L2 normalize.
No source labels, corpus or key in the services. The writer necessarily
sees numerical writes and addresses. The key custodian also authors the
code. This is prospective procedural blinding, not an outside trial.

For each frame randomize physical assignment, cue order and two independent
orthonormal keys A,B. In paired conditions replace B by .75 A + sqrt(7/16) B.
In each geometry execute both histories below, then repeat both with X and
Y exchanged. Clear memory between histories. Prefixes share the final map.

* Two writes give (A,X), (B,Y).
* Rewrite gives (A,Z), (B,Y), (A,X).

One HOLD with no update signal then two consecutive reads in the chosen
order. Same order across within-frame contrasts, also analyze first versus
second read. Score A against B's value and conversely. When A is rewritten,
also ask whether it defeats stale Z. All associations are task-local.
The 1,536 histories and 3,072 read events represent 192 sampling units.

## Locked mechanisms

* Encode each distinct value once through the existing frozen camera A,
  BF16 HOLO four-block prefix and row-independent 32D J projection. Check
  public anchors on entry and exit, every J against an independent integer
  implementation and dense maximum error below 2e-5. Measure direct singleton
  access to isolate address loss. On these same clean pairs also test the
  prior implicit A,X,B,Y,three distractors,cue protocol by exact prefix forks.
  This is a reference. Its schedule differs from the explicit intervention.
* CatCAS's signed 16×16 baseline is the prior K <- .8 K followed by
  K <- K + .5 (v - K k) kᵀ, read K q. Writes only. Also score a stronger
  signed 16×16 matrix with unit correction on the queried key and zero
  correction on the other via dual directions. Charge its key log.
  Run both again on frozen singleton reconstructions to separate
  representation loss from addressing loss. No advantage claim over a
  compact algorithm that already attains the ceiling.
* Program the real first Qwen gated delta block after convolution, zero
  residual input on all steps. On WRITE set Q=0, K=zero-padded k,
  V=32D J plus a three-entry one-hot write index. Repeat across all heads.
  HOLD sets Q,K,V to zero. READ supplies only Q=zero-padded cue with K=V=0.
  Decay continues. No payload supplied at read time. Tap the actual
  pre-gating output and verify against synchronized state contraction
  and a separate FP64 recurrence (max absolute discrepancy <2e-5).
  Compare tag responses to independently generated impulse coefficients.
  Include settled zero-payload and zero-cue physical checks. The extra
  coordinates are public control channels, never image or class labels.
* Direct pooling sums head outputs divided by the sum of all tag responses.
  For the query-conditioned route form T (16 heads by number of writes)
  from this read's tags. Choose the latest matching WRITE index i using only
  the key log and q, and return row i of pinv(T, rcond=1e-5) times the
  16×32 read payload. No other read, state dump, raw value, framewise
  calibration or answer list. Keep all ill-conditioned cases. Measure noise
  gain and compare reconstructed J to written J. The weights depend on
  dynamics and address, not on content. Check wrong cue and constant
  response controls. The pinned nonlinear J receiver is primary and
  frozen linear secondary. Record independent readout parity below 1e-11
  and permutation parity. Hash-seal service results, ordering, all predictions
  and scoring code before revealing the local key. No scored retries.

## Prospective decisions

Credit 1 for positive inner product with target minus alternative, 0 for
negative, 1/2 within ±1e-10. Average both cues and both assignments once
per frame. Report both-cue and all-four success, cosine, relative J error
and stale preference separately. Report every cell and both panels.
Neutral or assignment-invariant predictions must average 1/2. Conditioning
is evaluated on identical taps. The key log and public tags are additional
information relative to the original signed rule.

Four paired primary comparisons per panel, eight in total. Require an
absolute rate of at least 75% and a gain of at least five percentage
points for each positive claim. Require a one-sided exact frame sign
test (discard ties) p < .05/8 and a positive .00625 lower percentile of
50,000 paired frame bootstrap means (seed 38771). Report two-sided 95%
frame bootstrap intervals too. The sign test addresses the direction of
discordant frames. Bootstrap intervals describe the frame mean. This is
a finite, sampled, two-choice task. Pass on both panels for a joint claim.

1. Conditioned clean recall versus implicit clean.
2. Conditioned joint stress (overlap and rewrite) versus chance.
3. Conditioned joint stress versus direct pooling.
4. Conditioned joint stress versus the original signed 16×16 memory.

All other contrasts are diagnostic. Compare against the stronger dual-key
algorithm regardless of outcome. No causal attribution to scale, autonomous
recall, advantage in memory cost, general communication or catalytic
restoration. The first recurrent state alone is 262,144 FP32 entries.
The protocol supplies address boundaries, a write clock and a query.
