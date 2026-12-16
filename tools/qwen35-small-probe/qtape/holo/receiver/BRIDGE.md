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

## Recorded public intervention

All ten precommitted engineering checks passed on CatCAS. The
[receipt](../../../../../lab/neo-infinity-bridge-20261215.json)
records the entire 4 by 4 grid. Each row changes the original public
Qwen message and each column changes the observation supplied to MPNet.
Values are signed responses in the units of the original frozen
functional. Their size has no direct probability interpretation.

| Message | Probe 100 | Probe 101 | Probe 102 | Probe 103 |
|---|---:|---:|---:|---:|
| 0 | 18716.58 | −15849.41 | 5193.22 | −12017.30 |
| 1 | 18690.76 | −15716.08 | 5233.95 | −12041.33 |
| 2 | 18562.29 | −15709.75 | 5081.23 | −12030.10 |
| 3 | 18415.17 | −15691.68 | 5188.79 | −12045.38 |
| Edge cut, every message | −11488.92 | −72.62 | −16364.23 | −13251.92 |

The largest mixed difference was 459.14358. With the edge cut,
every query vector stayed identical across messages. Reversing batch
order and zeroing the object just before readout changed no score.
The alignment returned its input to within 1.10×10⁻¹⁵. Against
independent FP64 calculations the largest absolute differences were
4.45×10⁻¹⁵ in prefixes, 2.11×10⁻¹⁵ in terminal states and 6.01×10⁻¹¹
in final scores (upper bounds). The service took 35.44 s elapsed,
peaked at 490,528,768 cgroup bytes and recorded zero swap, memory
pressure or OOM. The weights were read only. The process, heap and
hidden states closed on exit. Only the measurements and hashes remain
from this operation. No borrowed cells, new QEMU boots or GPU state.

**Post-check warning.** No column changed sign under any message
substitution. Subtracting each column mean leaves RMS 73.48 against
13,831.32 for the full grid. The residual sum of squares is 0.00284%
of the total centered sum of squares. Four public rows cannot estimate
a population rate. There are no targets on this grid.

For the blind successor keep the absolute signs visible and also
contrast two worlds at the same new observation. A term depending
only on that observation cancels exactly when the two scores are
subtracted. Correctly ordering the two worlds would establish a
narrower claim than predicting both signs. Require an independent
sign assessment on the subset where the two ground truths differ.
Do not infer success on one from the other.

## Recheck

The original code and checks were committed as `733db92` before the
public service. Run these commands from Neo3000 for six synthetic
checks and a replay of the recorded score criteria and input pins.
The second command checks the archived numerical error reports. It
does not load the pretrained model or reexecute its forward pass.

~~~sh
D=tools/qwen35-small-probe/qtape/holo/receiver
OPENBLAS_NUM_THREADS=1 python3 -B "$D/test_continuation.py" -v
python3 -B "$D/bridge_public.py"
~~~
