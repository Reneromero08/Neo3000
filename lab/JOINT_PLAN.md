# Four simultaneous sensor edits · 16 December 2026

Zero qualifying passes. One diagnostic, no optimization. The prior
one-direction secant is closed. This tests a different hypothesis about
interactions across independently toggleable groups of input channels.

## Mathematical preflight

For a four-switch state b, let Y(b) be all 32,768 output bits of one
isolated continuous Qwen3.5-0.8B observation after 24 blocks. Imagine a
consumer already analyzing individual and joint sensor failures. Give the
predictor every configuration except one, including the three-way cases.
Each can be an arbitrary nonlinear function of its own channels. The
strongest possible degree-at-most-three Boolean response is unique on
this history. Every monomial omitting a switch occurs an even number of
times over the cube. Its prediction for the missing configuration is XOR
of all fifteen prior vectors. The remaining bitwise XOR across *all*
corners is precisely the missing four-way term.

Implement the AGS Compass CW-06 three-call dirty-register construction
vectorized over 32,768 output bits. Its output gates require access to
function values. Never supply the true held-out row. Substitute the
proper-subset prediction when requested and seal the result before the
target runs. Compare an ordinary streamed XOR into the same output.
The conventional path can duplicate the forecast without an owner, so
there can be no catalytic credit for this circuit alone. The independent
question worth testing is whether the expensive missing term vanishes
in Qwen, including in real arithmetic where bit representation cannot by
itself explain a failure. For each coordinate bound the alternating sum
in exact dyadic units with one FP32 ULP per output. Any strict miss
excludes every sum of arbitrary real functions each ignoring one or
more switches, with a single final rounding, on this cube.

## One falsification budget

One CatCAS CPU service. Precommitted script, fresh seed, four independent
1024-dimensional dyadic scenes with disjoint groups of 256 entries.
Each switch adds a random signed 1/256 in its group. Hold out a random
corner per scene. Before revealing any withheld output, seal the four
forecasts from 60 paid states. Four full isolated references for scoring,
six known fixtures plus one reset, 71 total. No tokens, text, guest,
timings or training. Hard 5 GiB service cap, no swap, 8 GiB reserve and
300 seconds. Only this child process's helpers may be pinned within the
existing six assigned CPUs. Public diagnostic with no independent custody.

Require all output words exact. Invalid forecast bits fail, never decode
or average them. Test all 16 dirty starts, clean return, direct replacement,
missing answer, shuffled correction, deletion and rescue. Show complete
table lookup only after scoring as a circular positive control. Price
all 15 prior evaluations, also grant them for free as an optimistic
case. No quality, model-size, timing or probability claim. Stop on an
external tie, failed control or miss. No retries, sweeps or new draw.
