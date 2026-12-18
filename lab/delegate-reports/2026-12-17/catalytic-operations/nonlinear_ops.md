# catalytic-operations / nonlinear_ops

worker_ref `0b3570fabadf9635d504` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `1453cd7e2e6036bd45d31f0be8cb5f60a76c7734373dff2b954da63c89037fa9` · input_sha256 `83d89a61c55f5a11e3368fb83b98baa3c2c555ee8ef8e83ad09ede8cb0ae51a3`

---

Text-only analysis of the supplied snippets; no execution claims.

## Bottom line

1. **None of the listed nonlinear/rounding operations is end-to-end “catalytic now with V16 primitives.”** The V16 kernel is an invertible linear/affine-additive transformation over `Z/2^32` on borrowed words with a tape-independent route (`v16/REVERSIBLE.md`, kernel section). IEEE FP add/multiply rounding, comparison, exponent/mantissa extraction, shifting/masking, table lookup and reciprocal/transcendental functions are outside that primitive. `TRANSFER` can apply a known additive correction with a transient word; it cannot derive the correction from the data. Only linear/additive scaffolding—route/control permutation, additive accumulation once a correction is known, fixed shears on modular-integer state—is V16-now.

2. **The supplied guest is not a no-clean-backup catalytic implementation.** `loop/model.h` uses clean static `Weights`, `backing`, `parked`, `store`, `histories`, `x`, `mix`, `y`, `z`, `hidden`, `decay`, `rate`, etc. `gdn_write_cell` is `loan[i] = backing[i] ^ a`, so its correctness already assumes `backing`/the booking protocol can restore what was overwritten. Also, V16 itself keeps saved original words and registers/stack/spills (`v16/REVERSIBLE.md`: “Why keep the two original words”; “Wire and space”). The guest is evidence for exact numerical semantics under a clean-memory implementation, not for catalytic execution.

3. **Format discrepancy in the supplied code.** `loop/attention.h`’s `half`/`single` implement a binary16/FP16-like layout—5 exponent bits, 10 fraction bits, exponent bias 15—not BF16’s 8-bit exponent/7-bit fraction. For example, `single` extracts `e=(b>>10)&31`, adjusts with `e+112`, and shifts the 10-bit fraction by 13; `half` uses `d=13` and exponent shift `(e+14)<<10`. `single` also has no FP16 exponent-31 special case; `half` rejects overflow with `invalid()` and flushes underflow below about `e<-25` to signed zero. If the target is true BF16, these routines are not bit-exact BF16 conversion. The 16-bit table-size arithmetic is the same for any 16-bit format, but the rounding function is not.

4. **The tempting 128 KiB table route applies mainly to 16-bit-input functions, not to most listed nonlinear ops as written.** In the supplied code, `silu32`, `exponential`, `quotient32`, `norm`/rsqrt and the FP projections consume FP32 `F` values, so their domain is 32 bits, not 16. A full 16-bit-input table is 128 KiB only for 16→16 output; 16→32 is 256 KiB; 32→16 is 8 GiB; 32→32 is 16 GiB.

5. **A persistent known table cannot “live in occupied memory” for free.** An occupied word has arbitrary unknown content. Overwriting it with a known constant destroys 32 bits that must be recoverable. By reversibility/entropy accounting, at any instant holding `k` known 32-bit table words requires exporting `32k` bits of displaced original data to clean/program state. For a 128 KiB resident table that is 128 KiB of clean displacement capacity. An unknown-masked table entry `d_i ⊕ T_i` or `d_i + T_i` is not `T_i`; cancelling `d_i` requires storing it elsewhere. One can stream table entries from immutable program ROM one at a time through one borrowed word using a clean transient save word, but then the table really lives in ROM/program, and one clean word is still needed; it is not stored resident in occupied memory.

---

## Per-operation classification

Here “clean-required” means: under the model of only borrowed arbitrary-content words plus clean ancillas, when the operation must expose its full exact output as a standalone value for a subsequent bit-exact operation. It is not an unconditional claim for every possible global fusion or for dirty-additive use; those exceptions follow the table.

| Operation / source site | Exact task and input width | V16-now? | Route and status | Clean-space verdict |
|---|---|---|---|---|
| **FP32→16-bit rounding**: `half(F)` in `loop/attention.h`; `bf(...)` in `loop/model.h` (definition not supplied) | FP32 bits → B16, tie-to-even, shifts, exponent re-bias, subnormal/overflow handling | **No** | **Needs new math.** Reversible exponent/significand extraction, comparison, conditional increment, saturation/error; or ROM table over 32-bit domain (8 GiB for B16 output). `sig32` in `half` is integer significand extraction, not sigmoid. | Not unconditionally clean-required for 16-bit output if residual packing is possible: output field plus `ceil(log2 max fiber)` residual bits. For the supplied FP16-like `half`, the signed-zero fiber includes all FP32 values below roughly `e<-25` and can exceed `2^16`, so 16 residual bits do not suffice on the full FP32 domain; more clean/residual capacity or a restricted domain is needed. Storing B16 in a separate exact B register costs 16 clean bits per live value. |
| **B16→FP32 exact widening**: `single(B)` in `loop/attention.h` | 16-bit B → 32-bit FP32 bit insertion | **No** | **Needs new math.** Reversible bit-field packing; full 16→32 table is 256 KiB. | **Clean-required for a full 32-bit exact output**: the function is injective on 16 bits, so an exact 32-bit output word has only 16 bits of entropy; it cannot be an additional independent occupied word while preserving all other full words. Needs a 32-bit clean target, or dirty-additive use. |
| **FP32 add/multiply rounding**: `plus32`, `times32` throughout `attention.h` and `model.h` | two FP32 operands → FP32 with RNE | **No** | **Needs new math.** Reversible lift of the integer emulation: unpack, align exponents or integer-multiply significands, normalize, round, renormalize. 64-bit input domain, so no compact table. V16 modular `x += k*y` is not IEEE multiply/add and does not implement variable×variable FP multiplication. | **Clean-required for exact full 32-bit result used as a value.** Generic non-injective 32→32 function; full output word has lower entropy than the input state. Lower bound is `ceil(log2(max fiber size))` clean residual bits for exact reconstruction; physical word-granular implementation needs at least the residual storage. |
| **FP32 division/reciprocal**: `quotient32` in `attention.h` and `model.h` | two FP32 operands → FP32 quotient, or 1/x | **No** | **Needs new math.** Reversible integer division/reciprocal with exact rounding. Used directly for sigmoid gates, two-way softmax normalization, and `inv` in attention. | **Clean-required for exact F32 result** under sequential exact-value dataflow; non-injective/saturating due to FP rounding and overflow/underflow. |
| **Exponential / softplus**: `exponential(...)` in `attention.h` and `model.h`; `softplus(...)` in `layer` decay gate | FP32 → FP32 transcendentals | **No** | **Needs new math.** Reversible exact implementation matching the unspecified integer emulation (range reduction, table/polynomial, exact rounding). Full 32→32 table is 16 GiB; not a practical occupied-memory table. | **Clean-required for exact F32 output**: saturating/many-to-one at extremes (underflow to zero, overflow), so the full FP32 result cannot be an independent borrowed word. |
| **Sigmoid gates**: `sigmoid=quotient32(ONE, plus32(ONE, exponential(gate^SIGN)))` in `attention`; `rate=quotient32(ONE, plus32(ONE, exponential(project_n(u,w->beta[h],WIDTH)^SIGN)))` in `layer` | FP32 → FP32 | **No** | **Needs new math.** Composition of new exponential, FP add and quotient circuits; each must preserve exact intermediate rounding order. | **Clean-required for exact F32 gate value** feeding the next multiplication/rounding step; saturation at both extremes gives large fibers. |
| **SiLU**: `silu32` in `finish` (`hidden[i]=bf(times32(silu32(...), ...))`), in `layer` conv (`mix[i]=silu32(acc)`), and in the DeltaNet output gate (`g=silu32(project_n(...))`) | FP32 → FP32, then often BF16/B16 rounding | **No** | **Needs new math.** New exact sigmoid + FP multiply + FP rounding composition; full 32→32 table is 16 GiB. The final `bf` may reduce storage width, but bit-exactness requires the exact F32 `silu32` result before the following `times32`. | **Clean-required for the F32 intermediate**: SiLU is non-injective and collapses the negative tail to small/zero values under FP rounding; exact F32 output cannot be an independent occupied word. If the whole composition to B16 were fused, residual capacity would have to account for the full input fiber; not a per-op implementation. |
| **Softmax / two-position attention**: `change`, `past`, `present`, `inv` in `attention.h` | FP32 scores → `past/present=exp(...)`, `inv=1/(past+present)`, weighted value, sigmoid, `bf` | **No** | **Needs new math.** Exp, FP add, quotient, FP mul and rounding in the exact code order. Bit-exactness forbids algebraic fusion of `times32(acc,inv)` into direct division unless rounding equivalence is separately proved; it is not generally equal. | **Clean-required for exact `past`, `present`, `inv` F32 intermediates**; they are non-injective FP outputs feeding further nonlinear/rounding steps. The code is only a two-position specialization, not a general-length softmax. |
| **RMSNorm rsqrt**: `normalize(...)` (`scale=norm(x,WIDTH,1)`), `rotate` (`scale=norm(qvec,HEAD,1)`), `layer` (`norm(y+i,H,1)`) | sum of squares in FP32 → reciprocal square root scale FP32, then per-element `times32` | **No** | **Needs new math.** Reversible FP sum-of-squares with the exact accumulation order/rounding, then exact rsqrt. Full scale function is 32-bit-domain, not a 128 KiB table. `norm` definition is not supplied, so lane order/precision require the missing file. | **Clean-required for exact F32 scale.** Reduction and rsqrt are many-to-one under FP rounding; exact scale cannot be an independent borrowed word. Also intermediate squares/sums are FP32 non-injective values. |
| **L2 normalization in DeltaNet**: `scale=norm(mix+i,H,0)` in `layer`, then `mix[j]=times32(mix[j],scale)` | vector of FP32 values → reciprocal L2 norm scale FP32 | **No** | **Needs new math.** Same as RMSNorm but with L2 reduction. | **Clean-required for exact F32 scale** for the same entropy/non-injectivity reason. |
| **Causal conv activation**: `acc=plus32(acc,times32(j==3?value:past[j],w->conv[i][j]))`, `past[0]=past[1]; past[1]=past[2]; past[2]=value`, `mix[i]=silu32(acc)` in `layer` | 4-tap depthwise FP convolution, then SiLU | **No end-to-end** | **Needs new math.** The FIR is algebraically linear, but each `times32`/`plus32` rounds; it is not a V16 modular linear convolution. SiLU is the same new-math row as above. | **Clean-required for exact SiLU F32 output and exact FP32 conv accumulators/history** under sequential dataflow. Additionally, the history shift overwrites `past[0]`; a no-clean-backup implementation needs a reversible rolling buffer plus retained/checkpointed displaced values, or whole-pass uncomputation. The supplied guest simply uses clean `histories`. |

**V16-now summary:** the only parts of these code paths that can be performed with the stated V16 kernel alone are fixed modular shears/additive updates, control/route arithmetic, and additive application of an already known correction or contribution. All rounding, comparisons, table indexing, reciprocals, exponentials, rsqrt/SiLU/sigmoid and FP add/multiply are **needs-new-math**; most exact full-width F32 results are additionally **clean-required when their exact value is needed as a standalone intermediate**.

---

## Finite-field / table lookup numbers

### 16-bit-input functions

For a function `f: {0,1}^16 → {0,1}^16`:

- Full table: `2^16 × 2 B = 131,072 B = 128 KiB`.
- Over `GF(2^16)`: unique reduced polynomial representation degree `≤ 65,535`, with `65,536` field coefficients of 16 bits each: also `128 KiB`. Generic coefficients are dense; this is not a compression of an arbitrary function.
- Over `Z/p` with `p=65,537` (the Fermat prime `2^16+1`): same degree bound `≤ 65,535`; coefficients need 17 bits, so at least `65,536 × 17 = 1,114,112 bits = 139,264 B ≈ 136 KiB` packed, or `256 KiB` if each coefficient occupies a 32-bit word. Arithmetic is mod `65,537`, not GF(2^16) arithmetic.

For `f: {0,1}^16 → {0,1}^32`, the full table is `65,536 × 4 B = 256 KiB`; this is the relevant size for a full table of `single`, for example.

For a 32-bit-input function, the corresponding counts are `2^32` entries: 8 GiB for 16-bit output, 16 GiB for 32-bit output. That rules out a practical full table for `silu32`, `exponential`, `quotient32`, FP add/multiply and norm scale.

### Evaluation costs and clean registers

Straight Horner evaluation of the degree-65,535 polynomial:

- at most `65,535` field multiplications and `65,535` additions;
- `65,536` coefficient fetches;
- if coefficients are in program/ROM, coefficient tape reads are zero in the catalytic accounting; only the input word is read. If coefficients are stored on borrowed tape, it is the same unknown-content table problem, not a usable known table;
- at least a field accumulator and input/working registers. A dirty accumulator is not transparent here: Horner’s `acc ← acc·x + a_j` multiplies an unknown offset `τ` by `x`, producing `τ·x` contamination. An exact clean accumulator (16 bits for GF(2^16), 17+ bits for `Z/65537`) plus multiplication scratch is required unless one replaces Horner with a data-dependent direct toggle/add from a full truth table.

A Cook–Mertz/block-evaluation schedule may change the read-versus-live-register schedule, but it cannot avoid the reduced degree, the coefficient information content, field arithmetic, and the need for clean working registers or a direct lookup primitive. I cannot verify exact schedule constants from the supplied evidence; the invariant facts above are degree, coefficient count, and the `128 KiB` information floor for an arbitrary 16→16 function. The actual polynomial degree of a structured function such as rounding or exp lookup could be lower, but computing it requires the full function table and is not possible from the snippets alone.

---

## Dirty-register transparency, Bennett, and the clean-space proof

### `τ + f(x)` transparency

Given an exact accessible input `x` and a borrowed/dirty target word `y` initially `τ` (unknown), the reversible operation

`y ← y + f(x)` (or XOR-add)

does not need to know `τ`, is its own inverse, and needs no clean output word. This is valid for **additive/linear use** of `f(x)`—for example, accumulating a contribution into an output accumulator, or applying a table/ANF toggle to a dirty target. It is exactly the reversible lookup/add shape.

It does **not** generally give a usable exact value for chaining:

- `y = τ + f(x)` cannot be treated as `f(x)`; `g(y) = g(τ + f(x))` depends on `τ`;
- branching on `y` does not branch on `f(x)`;
- duplicating `y` to obtain a copy of `τ` for cancellation is not reversibly possible from independent arbitrary words by the entropy argument below;
- a dirty target can be used safely only when the downstream operation is affine in the dirty value and the unknown term is eliminated globally, or when the whole downstream composition is fused into a new function of the original exact input. For a multilayer nonlinear FP chain, that fusion changes the computation and requires a full exact composite function/table; it is not a per-op implementation.

### Bennett uncomputation

For a circuit `C` computing `f(x)` into a clean output word, Bennett’s method computes `f(x)`, uses/copies it into the next state, then reruns `C`/`C†` to uncompute the output and scratch. This avoids a full clean backup of borrowed words if `x` remains in the borrowed words and is only read, but it does require:

- a clean output register of the full width of `f(x)` while it is live;
- clean scratch sufficient for the reversible arithmetic circuit;
- retained history/checkpoints for nonlinear chains: after `f(x)` is consumed by a non-injective next operation, the original information must still be recoverable to run the inverse or recompute. Bennett trades time for space; it does not eliminate the clean live-output requirement.

### Entropy/injectivity argument

Let the borrowed state be `N` independent 32-bit words, uniformly distributed over `{0,1}^{32N}`, and let the full algorithm be reversible on borrowed plus clean state. Clean ancillas may start known, but any information copied into them consumes their capacity.

If an implementation without clean data storage makes one whole occupied 32-bit word equal an exact function `F(X)` of an input 32-bit field while preserving the other `N-1` independent words, the joint entropy after that step is at most

`H(F(X)) + 32(N-1)`.

If `F` is not entropy-full (`H(F(X)) < 32`), this is strictly less than `32N`, contradicting reversibility. Therefore:

- a non-injective 32→32 function (`plus32`, `times32`, `quotient32`, `exponential`, sigmoid, `silu32`, norm scale, softmax inverse, etc.) cannot be exposed as a full exact word in borrowed storage without clean/side capacity; the clean lower bound in bits is at least `ceil(log2 max_x |F^{-1}(F(x))|)` for worst-case fixed-length recovery;
- `single` is injective but 16→32: an exact 32-bit output word has only 16 bits of entropy, so it still needs 16 bits of clean capacity/extra width if it is to be an additional full occupied word;
- a 16-bit output can avoid a clean output word only if the residual identifying the input fiber fits in the remaining bits of the same 32-bit word (or is spread over other state). This must be checked per function; for the supplied FP16-like `half`, the underflow-to-zero fiber is too large for 16 residual bits on the full FP32 domain;
- the entropy argument does **not** forbid `τ + f(x)` because `τ` makes the word entropy-full; it only says `f(x)` is not extractable as a clean value.

If the only requirement were additive dirty-target application of a univariate function, a giant program/ROM performing reversible toggles `a += f(x)` could avoid clean data words (at enormous program/time cost). That is why “clean-required” above is explicitly scoped to exposing exact full-width values for the sequential bit-exact dataflow, not an absolute impossibility for every possible fused computation.

### Why the table cannot reside resident in occupied memory

Replacing `k` borrowed 32-bit words by known table constants removes `32k` bits of entropy from the borrowed state. Those `32k` original bits must be held in clean/program state or another capacity. For a 128 KiB table (`32,768` 32-bit words), resident overwrite needs `128 KiB` of clean displacement capacity. Streaming one table entry at a time needs only one clean transient save word, but then the constants are fetched from program/ROM and not stored persistently in occupied memory. A table stored as `d_i ⊕ T_i` in borrowed cells has the unknown `d_i` mask and does not expose `T_i`.

---

## Missing evidence / unresolved checks for the coordinator

- Definitions of `plus32`, `times32`, `exp32`, `sig32`, `pack32`, `bf`, `norm`, `exponential`, `quotient32`, `silu32`, `softplus`, `project_n`, `invalid` are not in the supplied snippets. Exact tie behavior, special values, accumulation order and clean-register counts cannot be verified from the text.
- Confirm whether `B` is intended to be BF16 or the FP16-like format actually implemented by `half`/`single`; this changes every BF16 rounding/table claim and bit-exactness against BF16 llama.cpp.
- Confirm whether `bf` is the same conversion as `half` or a different F32→B16 operation.
- `single`’s missing exponent-31 handling and `half`’s `invalid()`/underflow branches should be checked against the intended finite-domain/model-weight assumptions.
- The supplied `loop/model.h` uses clean static activation/history arrays; a genuinely catalytic OP189 must specify where those live and prove restoration rather than relying on `gdn_write_cell`’s `backing` XOR.
