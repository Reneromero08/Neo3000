# OP164 proof of value recovery and exact return

## Claim and scope

The theorem is about an arbitrary incoming array of bits, a fixed set
of enrolled keys, a single writer and an uninterrupted sequence of valid
arithmetic operations. The measured operations include a cooperative
cancellation. A crash during an update or a fault before the tape
commitment falls outside the theorem. The C code uses unsigned XOR for
storage. The signed interpretation is applied at the two Q24 boundaries.

### Selection and storage are separate operations

For each enrolled continuous 32D J key, normalize and round to signed
Q13. Select a query's closest enrolled key by integer squared Euclidean
distance. Choose the first minimum. Valid keys have integer squared norm
between 67,000,000 and 67,200,000. Each coordinate has magnitude at most
8,192. Each squared difference fits in signed 32 bits. The total is
bounded by four times 67,200,000, so the unsigned sum cannot wrap.

Form a binary row of length 64 from bit planes 0 and 1 of each fixed
key's integer coordinates. Call the matrix of rows K. This is a storage
code. Similarity is computed on the full signed key. No closeness between
the binary rows is required. No slot number or temporal index is appended.
The natural cues come from Qwen. The nearest-neighbor rule, enrollment
and binary encoding are explicit engineering choices.

The guest computes a right inverse U satisfying $KU=I_m$ by eliminating
rows over GF(2), then checks every entry of the product. Here m is the
number of addresses. A deficient rank, including a collision in these
two bit planes, refuses the enrollment before the first tape write.
The measured ranks say nothing about success on every possible key set.
The rank increase from OP163 uses a new 64-column representation and a
larger loan. It does not overcome the rank bound on the old linear map.

## Invariant

Work one bit at a time in parallel across 32 words per vector.
Write $D$ for the 64-row original owner region, $T$ for the physical
loan, and $X$ for the m current logical values. Each row is 1,024 bits.
The guest retains the clean matrix $A=U^T D$ and maintains

$$T=D\oplus K^T X.$$

Initially X is zero and T equals D. A projected read gives

$$U^T T\oplus A = U^T D\oplus (KU)^T X\oplus A=X.$$

For a write of v to i, compute $\delta=X_i\oplus v$ directly from
the current tape read. XOR the delta into every column selected by
row i of K. Thus the new physical state equals
$D\oplus K^T(X\oplus e_i\delta)$, where $e_i$ is the unit column at i.
The write replaces one row of X and preserves every other row. Induction
covers any finite number of valid writes at fixed m. Neither the proof nor
the guest needs a log of prior keys or values.

XORing the same $X_i\oplus X_j$ at addresses i and j exchanges the two
rows. A second exchange restores the original state. For return, read one
current row, XOR its contribution away, then repeat with the next row.
Reads of unprocessed rows remain valid. After m clear operations, $X=0$
and $T=D$. All other bytes are outside the write range. The guest checks
all zero logical rows and hashes all 16,384 bytes of the tape before the
owner adapter receives the outer fixture mask again. The host sanitizer
test additionally compares every physical byte and both outer guards.

The map $(D,X)\mapsto(T,A)$ is invertible for known K and U. It is a
change of representation with an exact owner inverse. Replacing an old
logical message discards that message. The history of overwrites has no
lossless inverse here. This distinction rules out a claim of fully
reversible inference or of arbitrary-history storage.

## Clean-state cost

Fix the dictionary and suppose a one-pass decoder must recover both an
arbitrary D and m arbitrary 1,024-bit current messages, with no replay,
external copy or side channel. If D has L bits, the decoder must
distinguish at least $2^{L+1024m}$ input pairs. The loan can carry L
bits. Its other accessible state must carry at least $1024m$ bits.
For the unrestricted word domain the saved projections meet this
payload bound exactly. At 32 addresses they still cost 4,096 bytes,
the size of the clean message table, before key and routing costs.

This counting argument is conditional. The measured external J writes
use a restricted Q24 range, images come from a smaller source family,
and the host keeps input and audit records. No lower bound on the
entropy of this particular image distribution or on all possible
recomputing systems follows. A cheaper successor has to exploit structure
or relax an assumption and account for the new cost.

## Cross-checks and limits

[Symbolic checks](diagnose.py) construct a second right inverse by
descending-column elimination for every enrolled matrix. A Python
integer denotes the coefficients of independent GF(2) indeterminates.
At width 32, one lane represents 64 owner bits, 32 arbitrary current
bits and one new bit. Exact coefficient equality proves the linear
identities for all assignments of those bits. The check covers all
192 enrollments and 2,880 replacement positions, then swaps and returns
in reverse order. This checks the algebra. The compiled C implementation
has separate runtime tests, not a formal compiler or machine-code proof.

[The host endurance test](soak.c) also flips one valid logical bit before
a commitment by injecting its corresponding codeword. The observed
value changes, yet the inverse still returns the owner intact. A clean
tape alone cannot certify the computation. An independent value oracle
and a commitment before every query are essential in this study.
