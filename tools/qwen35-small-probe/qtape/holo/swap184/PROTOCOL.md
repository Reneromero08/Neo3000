# Study 184 · confirmatory decisions before drawing inputs

Follow PLAN.md. Only public data and spent Study 183 inputs were
available during design. One trusted custodian. Fit and freeze all
heads and chart coefficients before drawing. Commit the draw and
sender packet digests, seal every sender output, draw fresh private
operands, bind both relay packets and run original and crossed on
separate V16 owners before opening the keys or scoring. No adaptive
selection, repetition or replacement. Reuse the 183 generator with
independent seeds. Reject exact overlap with the 182 and 183 panels.
Use 256 originals for relays. The 256 half-swaps are sender-side
witnesses only. Keep 64 subjects each for unit sphere, scaled sphere,
unit strokes and scaled strokes. Q19 input. Both private operands
are independent unit vectors shared by adjacent partners. They are
fresh for each pair and drawn from the same distribution. Original
uses shift in MPNet (D), reverse in MiniLM (B). Crossed uses reverse
in D and shift in B. Switch the private operands with their operations.
Preserve identical decoded inputs across runs. Both model orders
run on the same occupied tape in each eight-subject batch per arm.

**Local test.** Use both first-position captures per model and subject,
one with each private input. Apply both trained readouts to each
captured state. Use as target the correct operation on the message
the model actually received. This avoids charging the initial decoder
error to the recipient. Compute per-coordinate squared loss averaged
over both inputs, both partners and all coordinates as one unit.
For each operation require B to save at least 10% of D mean loss and
paired support, separately for native penalties, both full common
penalties and both equal-feature common penalties. These ten tests
concern the measured pipelines. Cameras and weights are different.

Separately require paired native S/R median loss ratio equivalence
within (.90,1.10) for each model via two one-sided exact sign tests
per model against those bounds. Also require ratio of mean losses
within (.95,1.05). An inconclusive equivalence test does not prove an
operation effect. Component comparisons at the second position are
descriptive because the live incoming bridge changes between arms.

**Relay test.** Use true Q19 x as source in the exact targets. For
each of the four routes require mean loss reduction at least 10%
versus each edge cut, partner substitution on wire, reverse order,
private-only exact solution with x zero, and omission of the second
step. Require paired support and coordinate rankings of at least
60% separately on spheres and strokes. For advantage also require
the same 10% reduction and paired support against exact composition
from the identical decoded J32 message for every route. These are
28 tests. Two further tests compare D then B versus B then D for
each fixed operation order on identical targets. Require D then B
to reduce mean loss by at least 2% with paired support in both orders.

All 44 tests use 128 independent pairs, never 2,048 coordinates.
Use the exact upper binomial tail at .5 on the number of positive
differences under a fair-sign null. Exclude ties within 1e-12 after
normalizing loss differences by the control mean or subtracting
the ratio margin. Require p < .05/44 plus each stated threshold.
Mean effects and sign probabilities are separate conditions.
No change to any primary arm following a failed test. Require prior
qualification, exact packet and receipt bindings, no pressure events,
hash restoration at every return, linear replay within 1e-10, identical
wire payloads and private-cut ties. CPU callbacks, no tokens or server.
