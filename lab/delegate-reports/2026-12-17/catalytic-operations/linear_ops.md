# catalytic-operations / linear_ops

worker_ref `308ae917ab1477eea85f` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `8c95e19c079c0747357769d9a492ab7763ae4d7fba578560557fe4770a212a0d` · input_sha256 `25b5b8dc8385467d0ae38fe83fe861eb6ba642877db60145913f0d6c4d39ed54`

---

## 1. Scope and baseline

**Observations from the supplied material**

- The V16 kernel is a checked linear gate over \(R=\mathbb Z/2^{32}\). Its instruction primitive is a pair shear \(x\mathrel{+}=k y\) or \(y\mathrel{+}=k x\). The compiler accepts determinant-one maps and implements the catalytic protocol
  \[
  d\;\mapsto\;d+Mv,\qquad \text{expose }Mv\text{ using the saved pair},\qquad
  M\bigl(M^{-1}(d+Mv)-v\bigr)=d.
  \]
  It borrows two occupied words at a time, can visit up to 4,000 distinct cells, and retains the two original words (8 B) for subtraction, checking and local recovery. Source: `v16/REVERSIBLE.md`, “What the kernel does” and “Why keep the two original words.”
- TRANSFER keeps a field and the difference between the accumulated messages and the field, samples the word, updates it, and verifies by readback. At the boundary it uses \(S_{\rm new}=S_{\rm old}-H_{\rm start}+H_{\rm end}\); subtracting the final messages reverses the update. One transient word suffices. Source: `v16/TRANSFER.md`, “What changed” and “Verification and recovery.”
- `loop/model.h` explicitly separates multiplication and addition: `plus32(times32(...))`, `dot()` accumulates 32 lanes (`lanes[j%32]`) and then performs a fixed horizontal reduction tree, and `delta()` performs decay multiplication, a dot product, a difference, scaling, and an in-place rank-one update in a specific order. Projection operands visible in the file are `B` (BF16), while state/activations such as the delta tile and `x` are `F` (FP32).
- The shared brief states that the V16 guest already runs both passes using integer emulation of FP operations. Those emulation routines, rather than hardware FP instructions, are the parity target.

**Central inference**

\(R=\mathbb Z/2^{32}\) is a ring; IEEE FP32/BF16 with rounding is not an \(R\)-module. Exponent alignment, variable shifts, multiword carry, normalization and round-to-nearest-even are not supplied by the V16 shear kernel. Therefore V16 shears apply **directly** only to the integer/ring subcomputations. Native FP parity needs a Buhrman–Cleve (BC) reversible-register layer for all Boolean/carry/shift/rounding work, with V16 used inside that layer where a mod-\(2^{32}\) affine step occurs.

Also, a rounded FP update such as `x = plus32(x, delta)` is not injective in `x`. It cannot be performed in place reversibly without retaining garbage somewhere. Since the catalyst must return to its original value, the discarded information must be held temporarily in clean history/checkpoints or recovered by Bennett uncomputation. Catalysis does not make lossy rounding reversible in place.

---

## 2. V16/BC primitives that apply directly

1. **Elementary shear `x += k*y` / `y += k*x` over \(R\).**
   Direct for integer accumulation, subtraction, constant-significand multiplication into a zero destination, and linear combinations modulo \(2^{32}\). Coefficients \(k\) may be compile-time constants or words already in the program.

2. **Det-one 2×2 matrix program.**
   Direct for any 2×2 linear map over \(R\) whose determinant is 1, including an integer-constant rotation \((x,y)\mapsto(cx-sy,sx+cy)\) when \(c^2+s^2\equiv1\pmod{2^{32}}\). If the determinant is not one, embed the computation in a triangular map preserving the inputs and writing a separate clean output, or compose individual shears rather than applying the 2×2 map in place.

3. **Checked catalytic pair protocol \(M(M^{-1}d+v)=d+Mv\).**
   Direct when an isolated pair-linear gate must compute from clean input \(v\) into a clean result while leaving an unknown occupied pair unchanged. It costs about four passes over the matrix program: forward \(M^{-1}\), add \(v\), forward \(M\), subtract saved \(d\), inverse \(M^{-1}\), subtract \(v\), inverse \(M\), plus reads/checks. For an \(m\)-shear program this is approximately \(4m\) shears plus constant word additions/checks versus \(m\) for a direct application.

4. **TRANSFER measured update.**
   Direct for an in-place integer/fixed-point accumulation of the form `field += (new contribution - old contribution)` where the messages are clean or recomputable and the final boundary check can be made. It is not a native FP32 adder: `plus32` is not group addition of FP32 bit patterns. Use TRANSFER inside the integer/Kulisch limb accumulation, or for an integer surrogate of the state update, not for the final rounded FP32 state write.

5. **Route generator and per-pair checker/rollback.**
   The route is independent of tape contents and can address the small scratch bundle or stream through many occupied cells. The saved-pair check provides local detection and rollback for each checked linear call. It does not provide a proof of arbitrary chained Boolean circuits; those rely on exact adjoint execution. The published guest’s diagnostic/full-rollback images are validation machinery, not part of a genuinely backup-free catalytic algorithm.

---

## 3. Exact catalytic construction

Let the active model state—weights, current activation buffers, KV cache and recurrent state—be **clean**, because it is the actual model data. Let the 4,000-word occupied prefix be the **dirty catalyst**. Define a reversible BC circuit \(C_f\) that computes a chosen integer-emulated operation \(f(X)\) from clean inputs \(X\), uses dirty words as unknown ancillas, and writes the result into a clean temporary \(T\). All dirty words must be handled as unknown; they are never assumed to start at zero.

A generic catalytic call is:

1. Set clean \(T=0\).
2. Run \(C_f(X,\text{dirty})\) forward, with the dirty words evolving as ancillas. Use V16 shears for mod-\(2^{32}\) affine subexpressions and BC dirty-ancilla gates for Boolean, carry, shift, multiply and rounding logic.
3. Regard \(T=f(X)\) as a clean result. Update or copy it into the required clean destination \(Y\), preserving whatever old value is needed for reversibility.
4. Run \(C_f^{-1}\) on \(X,\text{dirty},T\). This returns \(T\) to zero and restores every dirty word exactly, without a clean snapshot of the dirty region.
5. Keep the clean destination \(Y\). If an old activation/state value is no longer needed in the final answer, it remains as reversible history until the enclosing computation is uncomputed; a long computation needs Bennett checkpointing or a retained clean history.

This is the general Bennett/BC compute-copy-uncompute construction on dirty ancillas. The V16 checked pair protocol is the special case where \(f\) is a 2×2 det-one ring map and local per-pair checking is wanted.

### 3.1 Option (a): direct \(R\)-arithmetic on raw products, rounding deferred

For a fixed-weight projection, write each integer significand product as a word in \(R\). A BF16 significand has 8 significant bits and an FP32 significand has 24, so their exact product has at most 32 bits and fits a single 32-bit word before exponent alignment. A general FP32×FP32 product has up to 48 significant bits; a single \(R\) multiplication captures only its low 32 bits, which is not the exact product.

V16 shears can compute
\[
y \mathrel{+}= k_j x_j \pmod{2^{32}}
\]
for a fixed weight significand \(k_j\), or a modulo-\(2^{32}\) matrix-vector projection directly. They cannot:

- align different binary exponents before summation;
- propagate carries across 32-bit limbs of a wide integer;
- normalize a sum or decide a rounding increment;
- implement BF16/FP32 conversion or IEEE special-value rules.

Thus option (a) alone produces an exact **integer ring surrogate**, not FP32. Deferring rounding cannot recover the exponent alignment or high product bits that were never represented. It collapses into option (c) only if each product is first placed on a common fixed-point grid in a sufficiently wide integer and carries are supplied externally. It is exact FP arithmetic only in restricted cases: all operands share a known exponent and no normalization/overflow occurs, or one is considering a single BF16×FP32 significand product before exponent handling. It is not general bit-exact parity for Qwen.

### 3.2 Option (b): BC/Bennett compute-copy-uncompute with garbage on dirty tape

Compile the existing integer-emulated routines (`times32`, `plus32`, the BF16 conversion used by `bf`, the dot-product accumulation and reduction tree, etc.) into a reversible register/Boolean circuit. The dirty tape supplies all temporary registers, carry bits and garbage. After the result is copied to clean output, the full circuit inverse restores the tape and erases the garbage.

This is the most direct route to bit-exact parity: if every emulated operation, operand order, rounding mode and special-case branch is represented exactly, the reversible circuit computes the same 32-bit words as the current integer emulator. Every native operation’s rounding is reproduced at its actual position; no reassociation is made.

The unavoidable price is forward-plus-inverse work, plus clean retention of the source/old destination until the inverse is run. For a projection, compute into the clean output buffer and then uncompute the arithmetic circuit; the input remains clean until the enclosing block is uncomputed. For an in-place rounded residual or recurrent-state overwrite, a separate clean new-value destination or retained rounding history is required—the old value cannot simply be erased by the update.

### 3.3 Option (c): Kulisch-style exact accumulator, then one rounding

Represent every finite FP32 operand as an integer multiple of \(2^{-149}\). Products of two FP32 operands are integer multiples of \(2^{-298}\). A sufficient signed accumulator width for a dot product of at most 4,096 FP32×FP32 terms is:

- maximum product \(<2^{128}\cdot2^{128}=2^{256}\);
- on a \(2^{-298}\) grid, maximum product integer \(<2^{554}\);
- sum of up to \(2^{12}\) terms gives magnitude \(<2^{566}\);
- 18 words = 576 bits includes sign and overflow margin.

For BF16×FP32 products the required width is slightly smaller; 576 bits remains a conservative uniform choice. Handle NaN/Inf and overflow flags separately, and preserve signed-zero information.

Construction per dot lane:

1. Decode each operand into sign, exponent and integer significand. Decoding and exponent alignment use BC gates.
2. Build the exact product, on the \(2^{-298}\) grid, into the wide accumulator. Multiplication by a fixed weight significand can use V16 shears for the low/high partial products; variable×variable products require a BC multiplier or controlled-add multiplier.
3. Add into the 576-bit signed accumulator. The low 32-bit column additions are V16 shears; carries between limbs and variable shifts are BC operations. Carry-save accumulation can defer some carries, but final carry resolution is still required.
4. After the specified summation is complete, normalize the accumulator and apply one round-to-nearest-even conversion to FP32 or BF16.

For a **single** native FP32 addition, this exact-sum-then-one-round construction does reproduce IEEE addition exactly, including cancellation and subnormal results, provided special values and signed zero match. It is therefore directly useful for a residual add if implemented with a sufficient two-operand width.

For a multi-term dot product, one final rounding produces the correctly rounded exact real sum, **not** the native sequential `plus32(times32(...))` result.

To obtain bit-exact native parity, use the hybrid variant \(c'\):

- after every native multiplication that rounds, extract the exact product from the accumulator, normalize and round it once to FP32, and restart accumulation from that rounded product;
- after every native addition, round the exact aligned sum once to FP32 and restart;
- perform the 32-lane accumulations and the fixed horizontal reduction tree in exactly the same order and at exactly the same rounding points as `dot()`;
- when both operands are BF16 and the result is a normal FP32 in range, the product significand is exact, so only exponent/overflow handling is needed; underflow or overflow still requires native behavior.

Thus c′ is bit-exact in principle, but it is a Kulisch implementation of each native rounded event, not one rounding for the whole dot.

### 3.4 Counterexample to “matching summation order is enough”

Take FP32 round-to-nearest-even. Starting from \(1\), add \(2^{-24}\), then add \(2^{-24}\) again in that order:

- Native sequential addition: \(1+2^{-24}\) rounds to \(1\); adding \(2^{-24}\) again rounds to \(1\).
- One exact accumulator with one final rounding: the exact sum is \(1+2^{-23}\), which is representable and rounds to \(1+2^{-23}\).

The order is identical; the results differ because the intermediate rounding events differ. Therefore matching summation order cannot by itself make a one-final-rounding Kulisch accumulator identical to separate `times32` and `plus32`. It would match only if the reference performed exact accumulation with a single final rounding, or if each fused step were emulated with exactly one rounding at the same place.

---

## 4. Resource and parity comparison

Counts below are **extra data working storage beyond existing model tensors and final output buffers**, for one serialized scalar/lane. Code/ROM, host packet buffers, diagnostic SHA state and rollback images are separate. A 576-bit accumulator is 18 words = 72 B.

| Construction | Extra clean data | Borrowed occupied tape | Extra operations vs direct | Bit-exact native parity |
|---|---|---|---|---|
| **(a) Raw ring arithmetic over \(R\)** | V16 saved pair 8 B; 0–4 B raw temporary. No wide accumulator or rounding state. | 8 B live (two words) for a checked pair; routed chains may visit up to 4,000 allowed words. No backup of them. | A clean \(K\)-term dot needs \(K\) shears/accumulations, an \(n\)-output map \(O(n^2)\). A checked V16 pair with an \(m\)-shear program costs about \(4m\) shears plus adds/checks versus \(m\) direct. No exponent/carry/round work is done. | **No** for general FP32/BF16. Exact only for the mod-\(2^{32}\) integer surrogate, or restricted unaligned/unrounded cases. FP32×FP32 loses high product bits; sums lose carries and exponent alignment. |
| **(b) Reversible BC/Bennett circuit on dirty tape** | One 32-bit result temporary 4 B; optionally a 4 B old-value/copy register; V16 pair 8 B if checked linear subcalls are used. About 16–24 B data temp per serial lane. Old source/model history must remain clean until outer uncomputation, or be checkpointed. | Circuit-width dirty words; can be serialized to an 18-word (72 B) conservative bundle, much less in simple cases, and two words for shear-only subcalls. All restored by the adjoint; no backup. | Forward circuit plus inverse plus clean copy/update: approximately twice the one-way reversible-circuit gate count, plus dirty-ancilla gate overhead and any checked V16 shear factor. The circuit itself replaces one native FP instruction with integer emulation gates; total factor depends on the `math32` gate library. | **Yes in principle**, conditional on exact compilation of the existing integer emulator, operand order, rounding mode, special values and BF16 conversion. No execution claim is made here. |
| **(c) Exact Kulisch accumulator, one final round** | 576-bit accumulator 72 B; product/temporary about 8 B; exponents/signs/flags and rounding temporary about 12 B: approximately 92 B, or about 100 B including the 8 B V16 saved pair. Independent of \(K\) for one lane. Parallel outputs multiply this. | Scratch only: decoded operands, partial product, carry and rounding work can use a conservative dirty bundle of up to 72 B (18 words), visited/reused; minimum two words for V16 shear subparts. Accumulator is kept clean in this count. Putting the accumulator on dirty tape saves 72 B clean but requires inverse restore or a saved snapshot. | Per term: decode/align, exact wide add, carries. A textbook serial ripple implementation touches up to 18 limbs plus variable shifts per term; carry-save can lower the per-term constant but needs final carry resolution. Plus one normalize/round per dot. This is much more than one native FP add per term. c′ adds a rounding circuit at every native product and addition boundary. | **c: No in general.** It gives the correctly rounded exact real dot, not sequential rounded FP. **c′: Yes in principle**, with a round at every native rounded event and the same lane/reduction order. For single residual addition, the one-round exact sum does match native add. |

A structural lower bound applies to every bit-exact scheme: the current `math32` emulator has many intermediate rounded results. A reversible catalytic implementation must either retain enough history/checkpoints to uncompute them or recompute them. Because the catalyst must return unchanged, rounding garbage cannot simply be left on the occupied tape as a permanent sink.

---

## 5. Mapping onto the named Qwen operations

### Projections: QKV, O, gate, up, down

Each output is a dot product with fixed weights and a fixed accumulation/reduction order (`dot()` shows 32 lanes followed by its specified tree). In `loop/model.h`, the visible projection operands are BF16 (`u`, `z`, `hidden` and the `B` weight arrays). For normal results in FP32 range, a BF16×BF16 product has at most 16 significand bits and is therefore exact in FP32; exponent overflow/underflow and special values still need handling. The main unavoidable rounding in the projection accumulation is then the `plus32` addition at each lane step and the final `bf()` conversion.

- **Ring level:** each \(y_i\mathrel{+}=w_{ij}x_j\) is a V16 shear with constant coefficient. This is the cleanest direct use of V16.
- **Bit-exact native level:** use option (b), or c′ with an exact-add-then-one-round event for every `plus32`, and reproduce the 32-lane assignment and horizontal tree exactly. Collapsing the tree to one final accumulator round changes results even if the numerical sum is formed in the same conceptual order.
- **Resources:** projections are rectangular and already require a clean output buffer. Serial one-accumulator c/c′ needs about 100 B clean temporary per active output lane, regardless of the number of input terms, plus the existing output buffer. b needs about 16–24 B data temporary plus the retained clean input until the enclosing block is uncomputed.

### Residual adds: `x[i] = plus32(x[i], projection)`

A single FP32 add is exactly a two-operand aligned-integer add followed by one IEEE rounding. Therefore c with a sufficient two-operand accumulator and native rounding/special-value rules is exact here; b is also exact. Option (a) is not: adding the raw bit patterns modulo \(2^{32}\) is not FP addition.

The clean-space subtlety is significant: writing the rounded sum back over the old `x` is lossy. Either compute the new `x` into a separate clean destination and retain the old value until outer uncomputation, or retain a reversible history/checkpoint sufficient to recover the discarded bits. The one-word-at-a-time V16 shear `x += y` cannot implement this as an in-place native residual.

### Delta-rule state update and query output

Ignoring rounding, the standard gated delta update is affine in the state for fixed key/value/rate/decay, with linear part \(I-\beta k k^{T}\) plus a rank-one input term. The query readout is linear in the decayed state. That algebraic linearity is useful for understanding the operation, but the supplied `delta()` performs separate decay multiply, exact dot, subtraction, rate multiply, key scaling and state addition, each with its own rounding. Reassociating into a single matrix update would break bit parity.

- Decay and scaling multiply a dynamic state/activation word by a dynamic or per-head value. Fixed-head decay constants can use constant-shear partial products at the integer level; dynamic products require a BC multiplier or controlled-add decomposition.
- The dot product over `S` and `k` uses FP32 state and FP32 keys, so both multiplication and addition rounding matter. Use b or c′ with a round after each native `times32` and each `plus32`, in the exact lane order.
- The rank-one update \(S_{ij}\mathrel{+}=\beta k_i(v_j-\text{dot}_j)\) can be streamed cell by cell: keep the scalar correction for the current row/column clean, compute the per-cell product into a clean temporary, update the cell through an exact rounded add, then uncompute the temporary. There is no need for a clean backup of the whole state matrix, but the old state word remains as reversible history or must be checkpointed until the enclosing block is uncomputed.
- TRANSFER applies directly to the **integer/wide-accumulator** sweep that totals message differences into a fixed-point state, and to an integer surrogate state. It does not directly implement the final FP32 rounded cell write.
- Delta-rule state is persistent model state, not disposable dirty catalyst. It must remain clean; only its temporary arithmetic workspace may be borrowed from the occupied tape.

### RoPE rotations

For a fixed token position and pair, let \(c=\cos\theta\), \(s=\sin\theta\). Ignoring rounding,
\[
x' = cx - sy,\qquad y' = sx + cy.
\]
At ring level this is an SL(2) map **only if** the chosen fixed-point integer constants satisfy \(c^2+s^2\equiv1\pmod{2^{32}}\). Then a V16 compiled 2×2 program applies directly. If the determinant is not one, use four separate output shears into clean rotated destinations, preserving the inputs, or embed in a larger triangular det-one construction; do not submit a non-det-one matrix to the V16 compiler.

At native FP level, \(c\) and \(s\) are FP32/BF16 constants for that position. Each coordinate normally involves rounded multiplication(s) and a rounded addition/subtraction. Matching parity requires reproducing those rounding events separately in the reference order (b or c′), not merging the rotation into one exact fused calculation. If `sin`/`cos` are generated dynamically rather than tabulated or fixed by the route, the products are dynamic×dynamic and need BC multipliers. Raw modulo-\(2^{32}\) shear rotation is only a fixed-point approximation and is not bit-exact.

### GQA: 8 query heads, 2 KV heads, head width 256

GQA is indexing/broadcast, not arithmetic. Each of the two KV heads is reused by four query heads. No rounding occurs and **no catalytic tape is needed**: route the same clean K/V words to the four query readers. If physical replication into separate clean buffers is required, copying known bits into zeroed destinations is reversible and needs no catalyst. Clean extra storage is zero beyond any destination buffer the engine already requires; tape bytes are zero; bit-exact parity is automatic.

### Nonlinear boundaries

RMSNorm, SiLU, softmax, `sin`/`cos` generation and exponentiation are outside the assigned linear mapping. Their outputs feed the linear kernels as clean FP32/BF16 words. The linear construction must still match the exact input representation and the final `bf()` conversion produced at those boundaries. Excluding them does not remove the need to match their rounding interfaces.

---

## 6. Missing evidence and falsification conditions

1. **`block/math32.h` is not in the supplied context.** The exact rounding mode, subnormal handling, NaN/Inf propagation, signed-zero rules and BF16 conversion behavior cannot be verified from the supplied excerpts. The parity claims for (b) and c′ are conditional on compiling those actual routines exactly.
2. **Full attention and RoPE code are not supplied.** We can state the algebraic rotation and required rounding-event decomposition, but not whether the reference fuses a multiply-add, tabulates constants in FP32 or BF16, or applies a particular special-value order.
3. **Reference FMA and summation policy are not established here.** `dot()` explicitly shows separate `times32` and `plus32` calls and a fixed 32-lane reduction, which rules out a single exact dot for that routine; other projections or llama.cpp compatibility targets may use FMA or different trees. If the target fuses an operation, the exact accumulator must round once per fused event instead of once per separate multiply and add. The parity construction changes accordingly.
4. **No execution is claimed.** The constructions are design-level exactness arguments. A falsifying test is straightforward: compile the actual `math32` routines under the proposed catalytic circuit, run the adversarial cases of signed zero, subnormals, overflow, tie-to-even, cancellation, and the \(1+2^{-24}+2^{-24}\) lane pattern, and compare every output bit plus the full occupied-tape restoration.
5. **V16 implementation overhead is separate from the algorithmic counts.** The standalone V16 payload, compiled maps, SHA state, callbacks, stacks and diagnostic/rollback buffers consume real bytes, as documented in `v16/REVERSIBLE.md` and `v16/TRANSFER.md`. Those are not part of the clean-catalyst accounting above, but they would matter in a real engine budget. The published full-tape validation copies and full rollback image must not be cited as evidence that the runtime construction itself needs no backup.
