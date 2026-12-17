# Size qualification, separate language control

16 December 2026 Arizona. Zero qualifying fresh omissions. Public diagnostic
requested by the user, independent of the closed catalytic families. One pass
per size and mode on CatCAS, no tuning, no blind claim, no ranking or promotion
to forward elimination. Preserve failures. Compare two same-depth Qwen3.5
instruction checkpoints in BF16 (0.8B and 2B, 24 blocks, widths 1024 and
2048). All raw hashes and frozen input identities are in manifest.json and
build.json. One CPU job at a time, 9 GiB cgroup, swap disabled. No server.
A larger checkpoint differs in features and training as well as width.
This is a paired comparison of these checkpoints, never a size law.

## Four tokenizer-free tests

Use the public scikit-learn 8×8 digit sensor. Exclude the prior preemption
rows. Older public image work may overlap. Draw 50 calibration and 30 test
per class from nonoverlapping early and late row ranges with fixed seed.
No claim of independent writers. Center with calibration pixels, normalize,
apply two independent signed permutation stacks per model at RMS 0.01875.
Each stack preserves cosine. No label, text, token IDs, tokenizer, vocabulary
readout or accumulated context in the worker's digit path. Use a single
continuous position with four explicit zero axes and reset per image.
Require exact A/B/A and distinct A/B before each graph. Collect residual
after blocks 6, 12 and 24 and the normalized output before vocabulary.
All fit statistics use the 500 calibration images only. Each map gets
its own calibration. Report the two maps separately. They repeat images.

1. **Class information.** Center on calibration and unit-normalize. Predict
   by maximum cosine to normalized class means. Compare final, midpoint,
   pixels and shuffled calibration labels. Secondary linear readout via
   dual ridge (unit rows, Gram plus 0.1 I). This tests preservation of
   digit identity, not perception in the native multimodal model.
2. **Prediction.** Predict normalized final model output (centered on
   calibration, unit rows) from centered unit block 6 or 12 or raw input
   by that same fixed ridge. Report squared error relative to constant
   training mean, paired cosine and calibration-row shuffle. Separately
   test the raw late increment (24 minus 12) against its calibration
   mean and against copying block 12. Keep high similarity and exact
   equality separate.
3. **Shared geometry.** Compare the two sizes within each numbered view.
   Independently fit rank-16 PCA at final output, fix signs by largest
   loading, row normalize, then fit orthogonal Procrustes on paired
   calibration anchors. Report both directions of exact-image nearest
   retrieval among 300 held-out rows, target class transfer with frozen
   destination centroids, unaligned and shuffled anchor controls and
   linear centered kernel alignment (CKA). Also test raw geometry and
   within-model across-view alignment. Same images can explain a match.
4. **Recoverable computation.** Rebuild the graph separately without
   block 13 or 21's post-attention norm and FFN, retaining the attention
   residual. Evaluate the same 300 images per map. No retraining. Report
   bit-exact output count, relative L2 change, prediction changes and
   accuracy using the full model's frozen final centroids. Call a tested
   removal exact only with every component matching on both views. A
   successful classification alone does not demonstrate exact reuse.

Use stratified paired resampling of held-out images for descriptive 95%
intervals on accuracy and differences. Pair views by image. Keep calibration
fixed, condition retrieval on the fixed gallery, no population significance
claims. No dimension, regularizer, depth, scale or orientation selection.

## Separate text-only process

Four fixed original English passages, fresh context per line. Native
tokenization once per passage without extra or special tokens. Standard
causal teacher forcing with the first token as context, score every
subsequent token from its preceding position at the full vocabulary head.
Store all token IDs and natural-log losses, verify token sequence parity
before direct comparison. Exponentiate total loss divided by scored tokens.
Report per passage and pooled, and bits per predicted UTF-8 byte if initial
token coverage is verified. These are short samples, no benchmark or
training-set exclusion claim. No language score can validate a digit result.
