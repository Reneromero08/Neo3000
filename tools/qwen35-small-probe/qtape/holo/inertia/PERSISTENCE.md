# Q38 follow-up on unseen frames

Prospective successor neo-q38-cross-20261215. The original four registered
claims missed their gates. After opening, 23/24 and 22/24 frames had
higher transverse than tangential angular retention. The post-pulse
trajectory followed the pre-pulse tangent in both cases. All those
observations are spent. Fix one question for a new sample.

Draw 24 independent frames (x,u,v) in 16D as before. Fix the pulse axis
to u and use both signs at 0.12 rad. The incoming axis independently
crosses the outgoing axis, 2 by 2. Before step four follow a 0.20 rad
great circle along u or v ending at x. After step four use u or v at
the same spacing starting from x. Within each triplet keep both past
and future identical. No retraining, readout, selection by outcome,
tokenization or generated observations. Use the same HOLO graph and
state tap on CatCAS. Randomize delivery, keep labels local until
sealed, require exact prefixes and equal final convolution. Match the
full through-pulse raw state hashes across the two different futures.

For each history let R be mean angular displacement across both signs
at position eight divided by that at four, relative to contemporaneous
clean. Use the first recurrent state. Positive log contrasts mean more
retention transverse to the pulse. Predeclare

* straight = log R(v,v) minus log R(u,u)
* past = mean over futures of log R(v,f) minus log R(u,f)
* future = mean over pasts of log R(p,v) minus log R(p,u)

Straight equals past plus future. All three are tested separately
against zero in the positive direction. Require both exact one-sided
sign p below 0.05/3 and paired percentile bootstrap lower limit above
zero (98 1/3% two-sided, 60,000 frame draws, seed 382687). Require
the same decision for unnormalized Euclidean differences. Report all
four cells, interaction and opposite effects descriptively. No failed
direction may be replaced. Check nonzero contrasts at positions four
and eight, exact old-frame exclusion, exact two-future equality through
position four and independent distance reconstruction. No extrapolation
to natural language, no attribution of a future effect to past inertia.

### Independent engineering diagnostic

Nine histories showed a pre-pulse difference after integer J projection,
despite exact equality of native prefixes. Reproduce the original digital
wire from sealed Qwen hidden states. Identify all changes of block
exponent, then replace only the input scale group with one row at a time.
Check prefix bytes, dense residual and directional effect change with
the unchanged readout. This diagnostic on spent data cannot replace any
original result or alter the fresh follow-up.
