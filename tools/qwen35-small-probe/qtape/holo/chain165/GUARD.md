# OP165 diagnostic · when can we refuse an unsafe address?

**15 December 2026 MST · retrospective host test.** The
[sealed study](../../../../../lab/CHAIN165.md) rejected the chain.
This [prototype](guard.h) is an additional classical input check.
It did not run inside that guest and cannot change the recorded result.

## Admissibility theorem

Let x be a true unit camera key and y = (x + n) / ||x + n||, where
||n|| ≤ 0.1. Since x + n has positive inner product with x, the
angle θ between x and y is acute or zero. The shortest distance from
x to the ray through y is sin θ and is at most ||n||. Therefore

$$\|x-y\| \le \sqrt{2-2\sqrt{1-0.1^2}} < 0.100126.$$

The vectors have 16 components. The camera rounds to Q24 and then to
Q14. Rounding one vector twice moves it by at most
2(2⁻²⁴ + 2⁻¹⁴) in Euclidean norm. The observed distance of both
rounded vectors is less than 0.100371. The threshold 1655 / 16384
exceeds that value. Thus the true row is always inside the closed
ball under the stated model, with margin for the numerical operations
used here. The guard accepts a proposed row only if it is the unique
row inside. If it accepts, it must be the intended row. A row pair
separated by more than 3310 Q14 units cannot simultaneously qualify,
by the triangle inequality. No such separation is assumed.

Every coordinate is checked in [−16384,16384]. A difference fits in
signed 32 bits and its square is at most 2³⁰. A full squared sum can
reach 2³⁴, so the implementation uses a 64-bit accumulator. The check
does not know the layer, slot history, source ID, answer, or intended
destination. It evaluates the route proposed by J or by the sign
projection. It never substitutes another row.

For a chain starting with an admissible query, every admitted prefix
selects the intended route if each successive stored view satisfies
the same bound for its intended key. The induction stops at the first
refusal. This gives a conditional safety guarantee. The data must
supply the noise bound. If a different source can emit the exact
observation of another enrolled key, both worlds give identical inputs
to the guard. The explicit aliasing control accepts the wrong source
in that case. No unconditional attribution claim follows.

## Measured tradeoff

[Replay data](../../../../../lab/neo-infinity-165-20261215-guard.json)
cover 4,559 reached candidate reads over the six worlds, stopping
each lane at its first refusal, plus ten synthetic checks. Python and
the sanitized C implementation agree on all status bytes. In the base
world 750 reads were admitted, nine rejected on disagreement. Three
refusals occurred at each successive depth. The premature read in
scene 11 lane 0 was refused at the first hop. None of the admitted
reads on a valid prefix selected a wrong row. Complete paths remain
247/256, counting every refusal against coverage. With the alternative
projection they remain 254/256.

The guard costs 32 extra bytes per enrolled camera view, or 1,024 bytes
per table, plus 32 bytes per query and 512 coordinate comparisons per
check. All original J routing work remains. At this scale the compact
camera solver costs less and succeeds more often. New blind data with
deliberately ambiguous neighbors are essential before in-guest use
could support a new positive claim.

From Neo3000 with a new managed disk TMPDIR, run the following offline.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
J=tools/qwen35-small-probe/qtape/holo/chain165
gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie -fno-omit-frame-pointer \
    -fsanitize=address,undefined -fno-sanitize-recover=all \
    "$J/guard_host.c" -o "$TMPDIR/guard"
python3 -B "$J/guard.py" "$TMPDIR/guard"
~~~
