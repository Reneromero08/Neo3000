# Why static OP165 chains have a finite-state control

This argument concerns **one lane on a fixed admitted table**, with
unchanging Qwen weights and projection, deterministic arithmetic and
a fresh model state at each call. It assumes the only post-initial
inputs are the returned camera vectors. It applies to the action family
in this study. The C leaf validates any pixel permutation, a larger
family. The code stops after three reads.

## Exact observations and return

The [OP164 inverse](../natural/PROOF.md) applies word for word to
OP165. The 32 payload words now include a camera and an action. Once
the guest has checked full rank, its dual still obeys KU = I. At every
row read the two owner projections cancel. The new logical check starts
at 32 zero bytes. For each index i in physical order update the digest
by SHA-256 of the concatenation of the prior digest and the SHA-256 of
the 128 bytes read at i. The writer computes its commitment independently
from the intended rows. The guest must match it before releasing a
query. This catches the chosen precommit logical fault even though the
fault has a valid tape inverse. A malicious writer who supplies the
wrong data and its corresponding digest can pass. There is no signature
or adversarial provenance claim.

At any point after enrollment the guest can clear each projected row,
then check for zero logical payloads. This uses the same dual during
clearing. Unwritten rows have zero logical value. The induction includes
partial installation, an early query refusal and a cooperative stop.
After enrollment failure the guest has made no physical edits. A reset
or corruption of the dual itself has no such guarantee. SHA comparisons
on CatCAS are supplemented by full owner and guard comparisons when the
identical C operations run in the host sanitizer. No claim of bitwise
reversibility of every CPU instruction or process follows.

## Control construction

Write K(x) for the nearest enrolled key after applying the frozen
camera, four Qwen blocks, a fixed projection, normalization and Q13
rounding to x. Select the first minimum. Write v(i) for the row image
and a(i) for its pixel pullback. The next query takes v(i) unchanged
until the terminal read. Therefore the row transition is the function

~~~text
f(i) = K(v(i)).
~~~

The guest never needs to expose i, f or a to the model. The conventional
control can compute f with at most 32 model calls per fixed table,
followed by 32 five-bit indices. It also needs the initial K(x), the
terminal image bank, the actions, the terminal encoder and receiver.
This can be more expensive than a short walk.

An action g maps output position j to source position g(j). Start each
walk with the identity. Updating the orientation by g[a(i)] implements
the next pullback. Applying a rotation and then reflecting can therefore
yield a different image from reflecting and then rotating along the same
rows. The actions used here lie in the symmetry group of the square.
[The exhaustive check](bounds.py) enumerates all eight pullbacks, all
64 products and 512 associativity identities. It checks the action of
every populated row against that group.

For any positive number of reads h, start with i = K(x) and identity g.
At each nonterminal step update the pair to (f(i), g[a(i)]). At the
last step emit v(i) indexed by g[a(i)]. Induction on h gives exactly
the original camera vector at that boundary. There are at most 32 × 8
states. On an unchanged continuation a state must recur by the 257th
state visit. From that point determinism forces a cycle. This is an
upper bound on the logical path state of one lane under those assumptions.
It is neither a memory bound on Qwen itself nor a bound on an evolving
world with new observations.

The finite check reconstructs a **partial** f from the transitions
already observed, separately for each loan. It detects any inconsistent
repeated edge, starts from the recorded first route and compares the
terminal coordinates with the live transcript. This is a retrospective
consistency check. The independent raw table operates directly on
initial cues. Neither control treats a cache hit as new useful work.
