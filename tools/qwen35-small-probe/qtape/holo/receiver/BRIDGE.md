# Can a Qwen message affect a new MPNet computation?

15 December 2026 MST · neo-infinity-bridge-20261215 · public interface
check only. This is the realignment after [OP166](../../../../../lab/CERTIFIED.md).
The raw camera table already solves that routing task. Testing a
second address cache on the same images cannot settle model use.

## A null result by construction

Use the fixed [public pairing](DONOR.md) between Qwen's 32-dimensional
J and MPNet after four blocks. Let A be MPNet's 768 by 32 orthonormal
basis, c its center, R a 32 by 32 matrix equal to a positive gain g
times an orthogonal rotation and m the J mean. For row vectors define

~~~text
emit(h) = (h − c) A R + m
lift(j) = (j − m) Rᵀ Aᵀ / g² + c
~~~

Since AᵀA = I and RᵀR = g²I, emitting after lifting returns j for
**any** message. Lifting after emitting projects h − c onto the 32
columns of A and adds c. The other 736 dimensions remain unknown.
Every other preimage differs from the lift by a vector orthogonal
to those columns. Pythagoras gives the lift minimum centered norm.
Perfect reconstruction of j alone would therefore prove nothing about
continuation, meaning or agreement with MPNet outside that plane.

## Public intervention before any new blind draw

Use exactly the first four public Qwen messages from the existing
2,048 alignment pairs. Cross them with four different public unit
vectors, indices 100 through 103 of that same deterministic public
generator. No targets or accuracy. Do not fit any parameters or open
the J receiver package. Use the frozen 768-dimensional Dw functional
from the independent earlier MPNet calibration.

For a message j inject its lift into MPNet's object slot after block
four. Prepare the second slot independently with the camera applied
to ±1.5 times the new observation, position embedding 3 and the first
four singleton blocks. Only then enable two-way attention in blocks
five through twelve. Score half the difference of the two final
**query** slots against Dw. No object term enters the score.

With every object-to-query attention edge cut, the query is independent
of the message at entry. It remains independent under self-attention
on its own value, residuals and positionwise normalization and feed
forward at every later layer. Require exactly identical cut query
states when varying the message. Zeroing the final object slot must
leave all scores identical. Scores under reversed batch order must
agree within 1e-10. Check the singleton prefix and complete two-slot
tail with separate FP64 formulas within 1e-9. Require the alignment
round trip within 1e-10.

Require every row and column range to exceed 1e-7 and at least one
absolute mixed difference S(i,j) − S(i,0) − S(0,j) + S(0,0) above
1e-7. The latter rules out an additive message bias plus an independent
probe response on this grid. Neither test implies accuracy, useful
composition or shared semantics. Preserve the outcome whatever it is.
The public test runs CPU only on CatCAS without a guest. No new Qwen
run, new tape loan, private scene, answer or tokenizer is involved.
