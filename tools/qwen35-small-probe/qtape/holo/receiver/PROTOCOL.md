# Tokenizer-free J-space receiver experiments

## MPNet discrepancy localization · neo-jtrace-20261215

This is a retrospective diagnosis with new interventions. Preserve the
original result at eb2d212 and all 16 changed signs. Do not reissue a
prior trial. No tuning or accuracy selection on either exposed panel.
Run on CatCAS CPU only under the existing isolated 8 GiB limit with 6 GiB
high watermark, no swap, no network or server. Use the same weights,
camera, linear direction, projections and opposite continuous queries.

Start with the first 16 public calibration objects, one axis per row
cycling through eight axes. Then include every sign disagreement between
dense and guarded MPNet scores from both published panels. For each case
choose the unused same-panel nonflip with the same query type nearest
in absolute dense margin, breaking ties by row number. These controls
are descriptive. Do not infer new rates from this selected sample.

Recompute the five affine paths in order with the original eight-row
scale groups. Compare the dense map, rank-16 floating factors, rounded
integer operands without intermediate rounding, first collapse rounded
and both collapses rounded. Require full live and dense input digests to
match the previously witnessed bytes. Require dense and live FP32
forward scores within 1e-8 of the sealed scores with identical signs.
Count every intermediate sign change, including cancellations. Record
per-block object and query differences, opposite-query feature sizes,
the frozen slope norm and actual score changes. No conclusion that one
rounding step uniquely caused an observed disagreement follows from a
sequential decomposition.

Keep the same FP32 object and query bytes and recompute both endpoints
with FP64 throughout the network. Check the double implementation against
the existing head-by-head reference on both orientations of the first
row of each group (maximum hidden error below 1e-8). Also round only the
last double hidden vectors back to FP32 before the original double
readout. For all historical flips keep the original FP32 computation
through block 4, 8 or 11 and complete the suffix in double precision.
Reference equality of signs after changing precision tests whether the
small input perturbation is sufficient under the higher precision
implementation. Record how many differences survive each intervention.
Do not substitute any new prediction for the historical outcomes.
The proposed numerical mechanism is cancellation of almost identical
query features amplified by a large learned readout. Report the scale
even if this hypothesis fails. No guest or Qwen forward in this audit.
