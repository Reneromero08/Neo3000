# Untagged overwrite on four overlapping addresses

This proof concerns a programmed value memory. The host supplies explicit
write and query operations. The chosen first-block Qwen head has write gain
1/2 and its neutral decay rounds to one in binary32. The guest isolates
the occupied coordinates of that recurrence. It uses integer arithmetic
to test the same map at fixed precision. The first-block native parity
test is separate. It measures the discrepancy introduced by actual graph
operations, including normalization and rounding.

## What replaces the write index?

A key $k_i$ has 16 coordinates. Three common entries have magnitude
$1/2$. Four private entries have magnitude $1/4$. The remaining entries
are zero. The private signs are rows of the matrix of ones minus twice
the identity of order four. Permuting rows, coordinates and signs as in
the draw preserves all inner products. Thus

$$ k_i^\top k_j=3/4+\mathbf{1}_{i=j}/4. $$

Given only one key k, set $u(k)_a=4 k_a$ on coordinates of magnitude
$1/4$, and zero elsewhere. This rule does not consult the history.
The four private rows are orthogonal, so $k_i^\top u(k_j)=\mathbf{1}_{i=j}$.
The pairwise overlap lives in the common part and disappears under the
dual query. The structured key family is a real source of information.
This experiment does not establish the same result for arbitrary keys.

## Last-value invariant

Write $x_i$ for the current 32-vector at address i, zero until written.
The neutral gated delta recurrence is

$$ S' = S + \tfrac12(v-Sk_i)k_i^\top. $$

Ordinary writes set $v=x$. Feedback supplies
$v=Sk_i+2(x-Su(k_i))$. The two matrix-vector products depend only on
the pre-write memory and the current key. Substitute to obtain

$$ S'=S+(x-Su(k_i))k_i^\top. $$

For an initially empty memory, $S=\sum_j x_j k_j^\top$ holds by induction.
Indeed $Su(k_i)=x_i$ and the update replaces just the i-th summand.
A read of $u(k_j)$ gives the most recently written $x_j$ independently of
the elapsed steps. A scalar write clock, one-hot temporal channels, saved
keys, stored tags, past cues or an inverse sized by the history play no
role. A second query is unnecessary. The native worker uses $u/2$ as the
unit query and multiplies the native pre-gating output by $2\sqrt{128}$
to undo the query and head scales. No value is injected on a READ.

The argument permits any finite number of overwrites of **four** live
addresses. The actual implementation bounds each trial at 8,192 writes.
Overwritten information is discarded. This gives no recovery guarantee for
a superseded value, growing address vocabulary, arbitrary histories or
unassisted neural generation.

## Integer equality and range

Let $X=\operatorname{round}(2^{24}x)$, $K=4k$ and let M denote S in
units of $2^{-26}$. For the feedback arm,

$$ M=\sum_j X_j K_j^\top,\quad M u(k_i)=4X_i,\quad
   M'=M+(X-X_i)K_i^\top. $$

No rounding occurs after input conversion. The guest checks divisibility
by four. Each coordinate of a stored input has magnitude below $2^{25}$.
Hence each state entry has magnitude below $2^{28}$, each dual read below
$2^{27}$ and each raw projection below $2^{28}\times 6.5 < 2^{31}$.
The absolute input quantization error is at most $2^{-25}$ per coordinate.
The ordinary control instead rounds the delta away from zero at half steps
in state units. Its intermediates use signed 64-bit accumulators with
explicit narrowing checks. For that control the guest rejects overflow.
The exact overwrite proof applies to the feedback arm alone.

## What depends on the tape?

For each of two 512-word matrices, the initial bytes B are saved once.
While live, the only stored matrix is $T=B\oplus M$ in volatile guest
memory. A matrix access recovers one signed word by XOR against the
corresponding saved word. There is no clean matrix accumulator outside
the loan in the guest. The restore copy B occupies as many bytes as
the masked region. The source values and input generator exist on the
host. A matched classical implementation can certainly compute the same
result. These costs preclude a net memory-saving claim.

At each checkpoint the guest hashes all 16,384 bytes **before** taking
the two query keys. For private patterns a and b, flip the sign of every
corrected column on which their signs differ. This multiplies by a
diagonal involution D satisfying $D u(a)=u(b)$ and $D u(b)=u(a)$.
The same queries must therefore yield exchanged answers. Applying D
again must return the original bytes. The queue of eight incoming records
is cleared before accepting a query. The guest also checks an injected
bit flip against the committed state during commissioning. This is a
bounded fault test, not continuous authentication of arbitrary corruptions.

Restoring the saved original words sends M to zero. Re-reading then
must return zero, and all 4,096 tape words must hash to the initial
digest before the next loan on the same guest. The host oracle rebuilds
the clean starting tape from the seed, the ordinary matrix by recurrence,
and the corrected matrix from the four last bindings. It independently
reconstructs the serial transcript, state hashes, rotated hashes,
restoration hashes and all five sets of returned words. The separate
sanitized host leaf also compares every byte, including guard words,
against arbitrary starting patterns.

## Memory accounting

| Object | Bytes | Role |
|---|---:|---|
| Entire guest dirty tape | 16,384 | Existing guest region |
| Active portion of the tape | 4,096 | Two separate 32×16 int32 matrices |
| Original bytes saved | 4,096 | Restoration and masking |
| Eight input records | 1,152 | Cleared after the block |
| Five projections at two queries | 1,280 | Output assembly |
| Query pair and count | 36 | Control state |
| Leaf BSS including alignment | 6,592 | Includes all clean items above, no separate matrix |

The leaf uses no heap allocation. Compiler stack accounting, shared
kernel functions, a 128 MiB emulated machine, the preexisting runtime,
firmware, model inference, supervision and growing evidence traffic
remain additional costs. The bounded claim concerns streaming working
state. The host deliberately retains source material and audit outputs.
A classical four-entry table needs 512 bytes for four Q24 J vectors,
plus routing. A 16×16 raw-value FP64 comparator uses 2,048 bytes.
