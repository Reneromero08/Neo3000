# Frozen receiver transfer · neo-jdonor-20261215

## Hypothesis and lock

A different pretrained encoder can use a similarity transform estimated
from paired continuous observations to send useful messages to the frozen
Qwen-trained J receiver. This tests portability of a supervised decoder
under a new donor and camera. It does not test natural language.

Start at e9ea2a39d30b905d349d2512d60618e89c0b3a3f. Pin the full
receiver package, including intercepts, whitening, residual scales,
skip, all four nonlinear paths, original linear readout and inference
code. Verify its per-array hashes before and after prediction. Do not
fit a receiver, tune thresholds, change checkpoints or adapt to hidden
statistics. The fixed public capture from the previous trial is excluded
from alignment. No model server, tokenizer, token identifiers, vocabulary
projection, or GPU. Use the existing capped CPU services on CatCAS.
Run no alternate donor if this one performs poorly.

* Parameter receipt SHA-256 `dc932b303ced226eab00365faada8a7932bbff413764f1f6cbbbf4199f03ada5`
* Package SHA-256 `158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1`
* Decoder SHA-256 `308b23f8f72c5b5afb229f2567cb61df5a2196d131979521418d059b24816ebd`
* MPNet SHA-256 `78c0197b6159d92658e319bc1d72e4c73a9a03dd03815e70e555c5ef05615658`

## Public alignment role

Use all-mpnet-base-v2. It was absent from the original Qwen and two
MiniLM centroid views. It appeared later as a receiver in a prior test.
Use its original independent 16 to 768 camera and block-four singleton
state, with FP32 inputs and weights and FP64 arithmetic. Check against a
separate BLAS expression on eight rows and the existing float32 network.
Require maxima below 1e-9 and 0.001 respectively. The one-position
attention weight equals one. No opposite-query subtraction is involved.

Generate 2,048 new public unit vectors using the original development
distribution and seed 744119. Pair MPNet states with messages emitted
by the original Qwen HOLO block-four prefix and Q26 host projection.
Require 16 public reference states and two late sentinels bitwise.
Use no previous task labels, questions or decoder outputs. Mask the
receiver package and old training data. From centered MPNet states
take the leading 32 principal axes with deterministic signs. Match
the centered J RMS radius with a single scalar, and solve orthogonal
Procrustes by SVD. Add the public target mean after projection. Require
orthogonality, scale and optimal trace checks. Freeze this one alignment
without inspecting blind data. Fit the wrong-pair rotation with a
fixed derangement and the camera-only rotation on the 16D raw camera
subspace. These maps use only paired states. The supervised direct
control is the unique ordinary least squares solution from the same
32 scores to the 16 known public vector components. Compute the
raw-camera inverse analytically. Keep all controls outside the primary
message and never load them in the primary receiver.

## Prospective test

Lock the complete study implementation and fresh SHA-256 commitments
before drawing hidden rows. Use 512 objects each from Shift and Replica
with separate HMAC streams for object, permutation and questions.
Retain the original 24 balanced signal questions and eight full-space
questions per row, half credit for exact zero and rejection of truth
ties. Commit all donor and receiver predictions before generating
questions. Include frozen Qwen predictions on the same new rows for a
paired reference. Require no exact object overlap with calibration or
either prior opened experiment. The key custodian remains local to this
laboratory. No key, question, answer or label goes to the receiver.

OP57 projects the centered MPNet states with the PCA bank and scaled
rotation in eight-row groups. Verify a second seed, disabled patch,
host integer arithmetic, exact restoration and maximum coordinate
deviation below 2e-5 from dense. Add back the target mean on the host.
Give the isolated receiver just the shuffled J payload. Use OP55 with
exact FP64 transport, zero clean rollbacks and one repaired single-bit
fault per row. Verify all private packets and both frozen decoder
implementations independently. Require zero sign changes from dense for
all 32 questions under the primary receiver. Also report linear parity.

For transfer require on **each** panel primary accuracy at least 70%,
lower 95% group bootstrap bound above 60%, and at least ten percentage
points gain over each of the unrotated PCA, wrong-pair alignment,
rotated coordinates, zero message and wrong-subject controls. Require a
positive lower 95% paired bound and Holm-adjusted one-sided p below
0.05 for all ten comparisons together. Require lower 16D MSE relative
to each of those controls. Use the registered group method from
score.py with 30,000 bootstrap draws and exact exchange of signed
eight-object sums under the symmetry null. Hold each object and its
questions together, reversing the message permutation first.

Separate secondary tests keep success claims distinct. For Qwen
retention require both paired 95% lower limits above -3 percentage
points. For additional utility over frozen linear, direct supervised
PCA, raw camera aligned to J and analytical camera inverse, report
each comparison. For each such baseline require both panels above
+1 point, positive paired lower bounds, and Holm p below 0.05 across
all eight secondary comparisons. Never fold these results into the
primary conclusion. All subfamilies and continuous errors are reported.
Negative or mixed outcomes stand without retraining.

### Binding before the blind draw

* Shift key commitment `cc063431067ab68a8a15d45176764ac682aa87c5d715115a6734d4c55903fea4`
* Replica key commitment `d9b15e5202a13e7e79dfa8fe48974e8473c8f3c0d1277e78e012049e27075c87`
* Public alignment receipt `b99071e557b1edcc1da76c5b20f08642449e310ecb1a1db352804e61cd0fc8e4`

Derive independent panel subkeys using the new study identifier.
Use the same frozen object and question generators as before with the new
keys. Jointly permute the two panels before transport to the receiver.
The 2,048 public pairings are additional to 11,072 historical rows.
Use 64 original groups per panel and bootstrap seeds 123760 and 123761.
Use the previous seven-coordinate shift and eight-object wrong-subject
controls. Use the original frozen residual receiver for the raw aligned,
wrong pairing, unaligned and Qwen conditions. All projections for
comparators use the validated host Q26 calculation. The direct supervised
and analytical controls operate on native data. Only the MPNet primary
travels through OP57 and OP55. Verify its full packet history.

Lock MPNet and Qwen sender records before relaying any message. After
committing the isolated receiver, recover its exact permutation from the
messages for the independent witness. Commit all control and dense
vectors before opening either stream. Raw scores by question family,
Qwen retention and all additional utility tests remain secondary.
