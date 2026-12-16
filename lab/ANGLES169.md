# How much of the change in the world survives in J?

15 December 2026 MST · neo-infinity-cones-169 · CatCAS

**The direct frozen residual decoder retains directional information
from both worlds.** Given the 32 scenes already opened in [Cross-167](CROSS167.md),
its expected accuracy on fresh isotropic directions is 68.62%. Keeping
only one world reduces this to 61.54% or 61.53%. The matched raw solver
achieves 96.87%. This is an analysis of the spent predictions. It
does not alter the rejection of MPNet, which computes a nonlinear
function of a new observation. It creates no independent test scenes.

[Plan](../tools/qwen35-small-probe/qtape/holo/horizon/ANGLES.md)
· [Integer enclosures](neo-infinity-cones-169.json)
· [Supplementary controls](neo-infinity-cones-169-ablate.json)

## Integrating out the question

Take the intended difference d = x − y and the decoded difference
a = x̂ − ŷ. For a random direction w the event of interest is equality
of the signs of d·w and a·w. If u and v are independent uniform unit
vectors in 16 dimensions then w = u − v is rotationally invariant and
nonzero almost surely. In the plane spanned by a and d its projected
angle is uniform. Two sectors of angular width θ give opposite signs,
where θ is the angle between a and d. Thus

~~~text
P(correct | d,a) = 1 − θ/π
θ = atan2(√((d·d)(a·a) − (d·a)²), d·a)
~~~

The same formula applies to an individual sign with d = x, a = x̂.
Collinear cases follow directly. Give a zero prediction half credit and
a refusal zero. The distribution is continuous, before any eligibility
condition on truth margins. A probability integrates over probes,
without guaranteeing correctness for every individual probe. The
correctness event for two required absolute signs is a different event.

## Results on this archive

| Method | Mixed | 95% scene interval | Mixed when both available | Individual signs |
|---|---:|---:|---:|---:|
| Frozen residual | 68.620% | 66.13–70.83% | 70.833% | 70.838% |
| Frozen linear | 64.115% | 61.95–66.03% | 66.183% | 66.305% |
| Next lane residual | 45.641% | 44.09–47.16% | 47.114% | 51.805% |
| Raw, same availability | 96.875% | 94.14–99.22% | 99.999998% | 97.656% |
| Raw, all paths | 99.999998% | 99.9999976–99.9999979% | 99.999998% | 99.999998% |
| Raw, middle disabled in B | 67.467% | 66.78–68.18% | 67.467% | 77.731% |

Scores include all 256 pairs and all 512 endpoints with zero credit
for missing rows. The direct decoders have 248 complete pairs and 500
available individual endpoints. Scene intervals resample whole scenes
50,000 times with seed 169016. The residual gain over linear was 4.50
points [3.78, 5.25]. It beat the next lane by 22.98 points [20.64,
25.30] and trailed matched raw by 28.26 points [26.92, 29.63].
The descriptive retention criteria were chosen with the earlier blind
scores already known. Variation between scenes and numerical uncertainty
are different quantities.

## Does it use both worlds?

[The additional analysis](../tools/qwen35-small-probe/qtape/holo/horizon/ablate.py)
fixed the original availability of both worlds and replaced the
predicted difference with x̂ alone or −ŷ alone. Against these frozen
alternatives, the residual pair gained 7.08 [6.49, 7.63] and 7.09
[6.54, 7.61] percentage points. Even an oracle choosing the better
of the two one-sided probabilities separately for every pair trailed
by 4.01 points [3.44, 4.56]. The oracle does not get to inspect the
fresh probe. A single **raw** endpoint with matched availability already
gets 71.11%. Using both decoded endpoints helps but still loses to that
one-sided camera control.

In 38 of 256 cases the original next lane used the same endpoints
in reverse. Thus a wrong message can actively oppose the truth.
For each target we also tried all six other lanes sharing neither
endpoint index. The 1,536 comparisons contain repeated observations.
Use scenes as sampling units. The residual advantage was 20.18 points
[18.66, 21.65], or 20.92 points [19.56, 22.25] in the 1,440 comparisons
with both pairs available.

There is an exact check on that null. Each disjoint donor is scored
against three other endpoint pairs in both orientations. The two
intended differences are negatives, as verified from every actual
scene. For any fixed donor vector, agreement probabilities sum to one
per reversed pair. Missing donors get zero in both directions. The
overall null is exactly ½ × 248/256 = 48.4375%. This identity does
not apply to the complete-case restriction if one orientation is missing.

## Arithmetic audit

The [local reducer](../tools/qwen35-small-probe/qtape/holo/horizon/directions.py)
lifts stored binary values to exact rationals before differencing.
A common positive power of two makes every product integral. CatCAS
receives the scalar dot product and two squared lengths per valid row.
No scene key, images or identifiers are needed. Six CPU workers each
process 768 cases, twice with different inputs. The two service groups
used 4.201 and 3.639 total CPU seconds, 51.8 MiB peak each. No guest,
model loading, fitting, additional tape or prediction was involved.

The [integer worker](../tools/qwen35-small-probe/qtape/holo/horizon/cones.py)
reduces the slope by reciprocation and the π/4 subtraction identity.
An integer square root gives consecutive dyadic bounds at scale 2¹²⁸.
The derivative of arctangent is at most one. On [0,½], alternate 68
terms, rounding each outward and enclosing the omitted remainder by
the next term. The same method bounds π via 16 atan(1/5) − 4 atan(1/239).
The identity follows by the tangent addition rule with the angle in
the first quadrant before multiplication by four. All individual
probability intervals had width at most 507 / 2¹²⁸. Saved sums are
integers divided by the row count times 2¹²⁸. Displayed means and scene
intervals use floating point. An independent normalized chord calculation
differed by at most 1.67e−16 in the principal analysis. Local replay
matched all twelve worker digests.

For unit u, its first coordinate has density proportional to
(1−t²)^(13/2) on [−1,1], by spherical slicing. Normalization gives a
maximum 4⁷ / (π times 14 choose 7) below two. Convolution with the
density of −v cannot increase that maximum. The expected half-credit
change inside a score tolerance τ is therefore bounded by 2τ / ‖a‖
for a nonzero estimate. With τ = 1e−8 this was below 1.88e−7 per
principal case. This bounds the tolerance effect on exact dot products
of stored estimates. It does not bound upstream model errors.

## Replay from Neo3000

~~~bash
B=tools/qwen35-small-probe/qtape/holo/horizon
python3 -B "$B/test_horizon.py"
python3 -B "$B/directions.py"
python3 -B "$B/ablate.py"
~~~

## Can either endpoint alone still win? · public realignment 171

[Design](../tools/qwen35-small-probe/qtape/holo/horizon/JOINT.md)
· [Full counts](neo-infinity-joint-171.json).
Use two paths with disjoint endpoint indices in each spent scene.
Each path can independently take either of its two possible destinations.
A late probe asks for the sign of the projection at each destination.
Keep the complete two-by-two grid only when both choices of destination
change the respective signs. Give every cell the product of its signs.
For live controls a missing endpoint costs the entire grid. No new
inference occurred. This recombines archived paths and does not claim
that one live graph already supported these independent changes.

Write the two initial signs as a and b. The four answers are

~~~text
              B0    B1
        A0    ab   −ab
        A1   −ab    ab
~~~

Given any fixed row and both probes, either column is equally likely
and the answers are opposites. The same holds with rows and columns
exchanged. Any predictor that cannot see the missing choice has expected
accuracy at most 50% under uniform sampling of the four cells. The
bound holds for an exact image, a randomized predictor, identifiers
constant on the grid and any whole-grid eligibility filter. It assumes
the hidden choice cannot leak through batch context or routing metadata.
A single missing cell can break the symmetry. The checker detected all
192 deliberate one-cell deletions.

Of 12,288 proposed grids, 2,718 passed the sign and margin condition,
including none of the three with unresolved true factors. Missing endpoints
cost 191 more. There were 2,527 fully available grids. The registered
denominator for this public check includes all 2,718 eligible grids.
The direct frozen heads use an ordinary multiplication on the host.

| Control | Correct cells / 10,872 | All four products / 2,718 | All factors / 2,718 |
|---|---:|---:|---:|
| Residual | 5,892 | 626 | 607 |
| Linear | 5,628 | 503 | 481 |
| Raw at matching availability | 10,108 | 2,527 | 2,527 |
| Raw | 10,872 | 2,718 | 2,718 |

Residual 54.19% [49.98, 57.88] includes 50% in the whole-scene
interval. With the same missingness the one-sided ceiling on all cells
is 46.49%. Conditional on both paths being available, the residual got
58.29% against the 50% ceiling. The paired gain over linear was 2.43
points [1.28, 3.64] on the full eligible panel. These are exploratory
measurements on 32 reused scenes. There are only 32 resampling units.
The exact dyadic scorer and an independent vectorized calculation
agreed on all table entries.

Nineteen residual grids and 22 linear grids had all four products
right because both factors were consistently reversed. That is valid
for the product question alone. A claim that both component meanings
survived requires scoring each factor separately. A future blind test
must freeze both criteria, require independent signs from the actual
model, keep choice information off the wire and compare against the
exact camera product and shallow combinations. A host-generated answer
cannot establish neural continuation. This task isolates joint use and
still has a small classical sufficient statistic.

~~~bash
python3 -B tools/qwen35-small-probe/qtape/holo/horizon/joint.py
~~~
