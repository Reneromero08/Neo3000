# When does a single read identify an overwritten payload?

The result below concerns the imposed memory protocol. It assumes real
arithmetic, unit keys, identical signals across heads and zero first-block
residual. All empirical scores use the measured BF16/FP32 graph and the
frozen decoder. The identities below neither require an image distribution
nor predict how accurately the decoder maps an isolated message to an image.

## Impulse response

Use the occupied 35 by 16 submatrix of head $h$ and write $d_h$ for
its decay in the neutral context. The observed write gain is $1/2$. Stack
$J_i$ and the write index vector $e_i$ in $u_i$. With $S_0=0$ and
$P_i=I-k_i k_i^\top/2$, a write acts as

$$ S_{h,i+1}=d_h S_{h,i}P_i+u_i k_i^\top/2. $$

The process scales $S$ by $d_h$ on HOLD and READ. Let $m$ be the
number of writes, $i=0,\ldots,m-1$ and $r=0,1$ the read position after
one HOLD. Only query $q$ is present on that step. Induction gives

$$
Y_{h,:}=\frac{S_{h,m+2+r}q}{\sqrt{128}}
=\sum_{i=0}^{m-1}\frac{d_h^{m+1+r-i}}{2\sqrt{128}}
(k_i^\top P_{i+1}\cdots P_{m-1}q)\,u_i.
$$

Here each right-hand vector is written as a row of the response.
Let $T_{hi}$ be the scalar multiplying $u_i$. The last $m$ active
coordinates expose $T$ because $u_i$ carries $e_i$. Therefore the first
32 coordinates are $Y_J=TJ$, where $J$ stacks all written messages.
The reported runtime audit separately contracts the synchronized native
state. The offline audit reconstructs the displayed formula directly,
without reading the state or recomputing the original recurrence.

## Identifiability

Factor $T$ as a positive diagonal of $d_h^{2+r}$, a reversed Vandermonde
matrix with powers $m-1$ down to 0, and a diagonal of query-dependent
projections including the common scale. Any $m$ pairwise distinct positive
decays make the Vandermonde factor injective. Dropping the columns with
zero projection leaves independent columns. Hence $e_i^\top T^+Y_J=J_i$
for each surviving column, even when unrelated writes are invisible.
The selected last write to an address has projection 1 if last overall.
Otherwise exactly one write to the other key follows, giving projection
$1-\rho^2/2$, at least $23/32$ for the tested overlaps. Thus the requested
column always survives. The superscript + denotes the Moore–Penrose inverse.

The result uses one query at a time. No second cue is necessary. With one
repeated clock, two nonzero columns are collinear and arbitrary messages
cannot in general be isolated by that observation. Three prescribed rates
suffice for these histories. Small singular values still amplify rounding
and measurement noise. The measured residual, inverse row norm, relative
J error and actual decisions test what survives a relative cutoff of
$10^{-5}$. This argument makes no guarantee for longer histories.

## Compact exact control

For a write to unit key $k$ preserving an already bound other key $b$,
put $w=(k-(b^\top k)b)/(1-(b^\top k)^2)$. The update
$K\leftarrow K+(v-Kk)w^\top$ enforces $Kk=v$ and preserves $Kb$
because $w^\top k=1$ and $w^\top b=0$. Initialize the first write with
$w=k$. Thus two noncollinear addresses and their log already suffice with
one 16 by 16 matrix, including an overwrite. This comparator works online
and has no access to a future cue. It uses the same protocol information
and needs no decays or tags. A gain over a particular signed delta rule
does not establish a gain over the representational capacity of that matrix.
