# catinf managed lead plan

worker_ref `73dc4146085909c12094`

---

Read-only turn: no files edited.

## Current behavior understood from the listed files

### `loop/model.h` `finish()`
Current `finish(post, down, left, up)` performs the Qwen MLP residual block in three stages:

1. `normalize(post)` computes `u[i] = bf((x[i]*scale)*post[i])`, where `scale = norm(x,WIDTH,1)`.
2. For `j < FF=3584`, it stores in a clean `hidden[j]` array:
   `hidden[j] = bf(times32(silu32(project_n(u,left[j],WIDTH)), project_n(u,up[j],WIDTH)))`.
3. For each output `i < WIDTH`, it adds the projection through `down[i]`:
   `x[i] = plus32(x[i], project_n(hidden,down[i],FF))`.

`finish` is called after every attention block (`attention.h`) and every recurrent block (`loop.h`), so for 24 blocks × 2 positions it executes 48 times. Witnessing is outside `finish`, in `loop.h`.

### Loan/backing model
In `loop/model.h`:
- `backing[USED]` is a clean mirror/mask.
- `gdn_read_cell(i) = loan[i] ^ backing[i]`.
- `gdn_write_cell(i,a) = (loan[i] = backing[i] ^ a)`.
- Thus the tape holds an encoded logical value, and `backing` lets the guest read/write logical state without knowing the owner’s original words.
- `USED=3584` words covers the GDN tile, attention keys, and feedback. `loan` points into the V16 tape.

In `loop/guest.c`, the request supplies `pad[USED]`. The guest XORs the tape with `pad`, saves `backing[j]=t[j]` (so logical tape state starts at zero), runs `infer`, restores `t[j]=backing[j]`, un-XORs with `pad`, and checks the tape hash. The extra `parked`, `store`, and `histories` arrays are ordinary guest RAM, not tape backing.

The clean `hidden[FF]` array in `model.h` is also a clean copy of MLP activations, which the new spec forbids for the catalytic path except as one scalar (and explicitly allows for mode 1).

### Request and serial format in `loop`
`Request` is:

- `F magic` (`189`)
- `F fault` / mode
- `F input[WIDTH]`
- `F pad[USED]`
- `uint8_t sha[32]` (weight-image hash)
- total `18472` bytes.

The Holo packet wrapper carries the body and metadata; `catcas.py` constructs the packet, checks the model/weights, boots QEMU with the unchanged flags (`tcg`, `1200M`, no NIC, `isa-debug-exit`), and parses:

- byte `0`: `'Q'` on success,
- bytes `1..129`: four 32-byte hashes (`initrd`, `image`, pre/pad-masked tape hash, post tape hash),
- bytes `129..225`: three 32-byte seals,
- bytes `225..1825`: 50 × 32-byte witness traces,
- bytes `1825..5921`: final `x` as 1024 little-endian `F` values,
- from offset `5921`: JSON receipt `{"opcode":189,"before":"...","after":"...","error":...}`.

On nonzero error the guest does not emit the `'Q'` blob; it emits only the JSON receipt.

## Proposed implementation plan

New files under `tools/qwen35-small-probe/qtape/holo/catinf/`:

- `model.h` — adapted from `loop/model.h`
- `attention.h` — adapted copy of `loop/attention.h`
- `loop.h` — adapted copy of `loop/loop.h`
- `guest.c` — opcode `195`, `NEO_CATINF`
- `build.py` — adapted from `loop/build.py`
- `catcas.py` — adapted from `loop/catcas.py`
- `test_catinf.py` — offline numpy-only unit tests

`rotary.h` and `word_n.h` remain generated into the build output directory by `build.py`; `../block/math32.h` and `../guarded/word.h` remain shared unchanged.

### 1. `catinf/model.h`

Remove `static F backing[USED]` entirely. Replace the GDN/key/feedback state with a private guest array, e.g.:

```c
static F state[USED];
static volatile F *loan; /* borrowed V16 tape, used only by catinf MLP */
static F gdn_read_cell(unsigned i) { return state[i]; }
static void gdn_write_cell(unsigned i,F a) { state[i]=a; }
```

`exchange`, `delta`, attention keys, and feedback all continue through `gdn_read_cell`/`gdn_write_cell`, so they now live entirely in `state[]`. Initialize `state[USED]` to zero at the start of an inference. Keep `loan` only as the borrowed tape pointer for the catalytic MLP.

Remove `backing`; remove the `hidden[FF]` BF16 array from the catalytic path. Retain a clean `hclean[FF]` only for mode 1 as required by the spec.

#### Exact fixed-point helpers

Add exact conversions using integer arithmetic only:

- `bf16_to_fixed(B b, unsigned shift)`:
  - Decode BF16 sign, exponent, and significand exactly (including BF16 subnormals).
  - Compute the exact value scaled by `2^shift`.
  - Round to nearest, ties-to-even.
  - Return a two’s-complement `uint64_t` bit pattern representing signed 64-bit, so arithmetic can stay unsigned modulo `2^64`.
  - Detect infinity/NaN and any result outside signed `int64` range, set existing `numeric_error`, and return a safe value.
- Both `h_j` and `w_ij` use this routine:
  - `h_j = bf16_to_fixed(hidden_bf16(...), HS)`
  - `w_ij = bf16_to_fixed(down[i][j], WS)`
- `fixed_to_float32(uint64_t o, unsigned scale_bits)`:
  - Extract sign and magnitude safely, including `INT64_MIN`.
  - Use the existing `pack32(sign, mag, -(WS+HS), 0)` directly, which performs one correctly rounded binary32 conversion.
  - Then `x[i] = plus32(x[i], converted)`.

`HS=WS=20`; fixed scale for `o` is `2^-(HS+WS) = 2^-40`.

For `h_j`, compute the same BF16 expression as the existing `finish`:

```c
hidden = bf(times32(silu32(project_n(u,left[j],WIDTH)),
                     project_n(u,up[j],WIDTH)));
h = bf16_to_fixed(hidden, HS);
```

#### Tape representation and ring arithmetic

Treat `loan[0..3583]` as 1792 little-endian 64-bit cells:

- cell `j` = `loan[2*j]` low word, `loan[2*j+1]` high word.
- Provide explicit 32-bit carry/borrow helpers:

```c
uint64_t cell_load(unsigned j);
void cell_add(unsigned j, uint64_t h); /* modulo 2^64 */
void cell_sub(unsigned j, uint64_t h); /* modulo 2^64 */
```

Use unsigned arithmetic so wraparound is defined. Do not store a clean copy of the tape.

Accumulator `o[WIDTH]` is a guest clean accumulator, stored as `uint64_t` and interpreted as signed int64 bits at the end. All products and subtractions use unsigned modulo-`2^64` arithmetic:

```c
uint64_t prod = w * r; /* unsigned wrap */
```

For each chunk `c=0,1` with `base = c*1792`:

1. Zero `o[i]`.
2. Subtract phase: for each `j` in the chunk, load `r=cell_load(base+j)` and for all `i`:
   `o[i] -= w_ij * r`.
3. Increment phase: for each `j`, compute scalar `h_j` and:
   `cell_add(base+j, h_j)`.
4. Mode 3 causal hook: only for the selected target layer/chunk, flip one bit of one tape word after step 3 and before step 5.
5. Add phase: for each `j`, load `r=cell_load(base+j)` and for all `i`:
   `o[i] += w_ij * r`.
6. If mode 3 target: flip the same bit back.
7. Uncompute phase: unless mode 2 targets this chunk, recompute scalar `h_j` and:
   `cell_sub(base+j, h_j)`.

`h_j` is never stored in mode 0: only one scalar variable exists, and it is recomputed for uncompute.

Mode semantics:

- **Mode 0, catalytic:** all chunks use the tape as above, never storing `h_j` in a clean array.
- **Mode 1, conventional control:** compute `hclean[j]` once into a clean array, then accumulate `o[i] += w_ij * hclean[j]` for all chunks using the same modulo-`2^64` arithmetic and same `w`/`h` conversions. The tape is not modified. Since addition in `Z/2^64` is associative and commutative, the final accumulator bits must match mode 0 exactly.
- **Mode 2, kill:** omit step 7 only for the target layer 0, chunk 0. The tape remains `r_j + h_j` for that chunk; later chunks/layers continue normally, leaving the owner tape dirty. The guest must return a tape-mismatch error.
- **Mode 3, causal:** for the target layer 0, chunk 0 only, flip a deterministic bit after step 3 and restore it after step 5. Recommended flip: `loan[0] ^= 0x80000000U` (a high bit of the low word of cell 0), which changes `r_0` by `±2^31` modulo `2^64`; restoring occurs before step 7, so uncompute still uses the exact `r+h` value and the tape restores. The final vector must differ from mode 0; the controller/test should verify this rather than assume the fixed delta survives `plus32` rounding.
- **Target execution assumption:** treat “layer 0 chunk 0” as the first execution only (`pos==0`, `il==0`, `c==0`) using a one-shot latch. This avoids applying the fault in both token passes and makes mode 2/3 unambiguous. This is a scope decision worth confirming with the coordinator.

The adapted `loop.h`/`attention.h` should set model-visible `layer` and `pos` globals around block calls and pass the request `mode`; remove the old `fault==1/2/3` tape-injection blocks from `loop.h`.

### 2. `catinf/guest.c`

Request layout:

```c
typedef struct {
    F magic;          /* 195 */
    F mode;           /* 0..3 */
    F input[WIDTH];   /* 1024 x F = 4096 bytes */
    uint8_t sha[32];  /* weight-image SHA-256 */
} Request;
```

No `pad`, no `backing`; `sizeof(Request) == 4136`. Keep `PREFIX=72<<20` and the existing weight-image validation/layout. Set `loan = t` directly with whatever owner content the V16 tape contains; do not XOR or initialize it.

Execution order:

1. Validate the weight-image pointer, request length/tag, `magic==195`, `mode<=3`, and weight SHA.
2. Reset `state`, `numeric_error`, and mode latches.
3. Hash the tape before compute (`entry`).
4. Verify `entry` matches the expected `before` parameter, or set the ownership/hash error path.
5. Run `infer(weights, r->input, r->mode)`.
6. Hash the tape after compute (`after`).
7. Compare `entry` and `after`:
   - modes 0/1/3: mismatch is error `102`;
   - mode 2: mismatch is the expected kill result and must be reported as error `102` (do not turn it into success). If mode 2 unexpectedly restores the tape, report a distinct failure code, proposed `104`.
8. Preserve the existing `100`/`101`/`102`/`103` style for malformed request, weight mismatch, tape mismatch, and tape-owner precondition mismatch.
9. On success, emit the same serial layout as `loop/guest.c`:
   - `'Q'`,
   - four hashes: `initrd`, `image`, pre-compute tape hash, post-compute tape hash,
   - three seals from `bank_seal` (same offsets),
   - 50 witness traces (same `witness` calls and ordering),
   - final `x` vector.
10. Emit JSON receipt with `"opcode":195`, `"before"` = pre-compute tape hash, `"after"` = post-compute tape hash, `"error"` = error code. Use actual pre/post hashes so mode 2’s JSON visibly reports `before != after`.

Replace the module descriptor with opcode `195`, name `NEO_CATINF`, retaining the same geometry range fields and `HOLO_RET_EXACT_SHA256` as `loop_guest.c`, and register with `v11_register_payload_module(...,195)`. Use distinct symbols such as `catinf_register` / `catinf_image` to avoid confusion with the loop module.

### 3. `catinf/build.py`

Copy `loop/build.py` and adapt only the module-specific parts:

- Keep the same `guarded/word.h` pin and generated `word_n.h` and `rotary.h` logic.
- Replace `loop_register()`/`loop_image()` registry patch with `catinf_register()`/`catinf_image()`.
- Compile `catinf/guest.c` with the same `CFLAGS_V151`, include paths, `-fstack-usage`, link, and `tape separation` check.
- Keep all QEMU flags out of build; they remain in `catcas.py`.
- Ensure the registry contains exactly one opcode-195 registration.

### 4. `catinf/catcas.py`

Adapt from `loop/catcas.py`:

- Update `PINS['guest']` after building the new module; keep model/weights pins.
- Request body becomes `struct.pack('<II',195,mode) + input + weights_sha` — no pad.
- Generate the same owner tape seed/content model, but expected tape hashes are hashes of the raw owner tape, not `raw ^ pad`.
- For success modes 0/1/3, expect serial blob layout unchanged:
  `[sha(req), WEIGHTS, raw_hash, raw_hash]` as the first four header hashes, then seals/traces/final vector at the existing offsets.
- For mode 2, expect no `'Q'` success blob because the guest exits with tape-mismatch error; parse the JSON receipt only and assert `error == 102` and `before != after`.
- Update receipts to `opcode==195` and compare mode 0 vs mode 1 output bitwise, mode 3 output differs from mode 0, and mode 2 leaves the tape dirty.
- Keep QEMU invocation unchanged: `-machine pc,accel=tcg`, `-m 1200M`, no NIC, `-display none`, `-serial stdio`, `-no-reboot`, `-device isa-debug-exit`.

### 5. `catinf/test_catinf.py`

Offline `unittest` using only numpy (plus Python standard library), no VM/QEMU/compilation. Implement a numpy reference model of the two 1792-wide chunks with `uint64` wraparound arithmetic:

- random owner tape of 1792 arbitrary 64-bit cells;
- random signed weight matrix `W[1024,3584]` and random signed `h[3584]`, converted to modulo-`2^64` bits;
- run the exact phase sequence: subtract old `r`, add `h`, add new `r`, subtract `h`;
- conventional reference stores `h` and accumulates `sum W*h mod 2^64`;
- assert catalytic accumulator bytes equal conventional accumulator bytes bitwise;
- assert tape equals owner tape exactly for random arbitrary owner words, including edge values;
- assert mode 2 leaves the chunk tape dirty (and later chunk restored);
- assert mode 3 flip/unflip changes accumulator/output versus mode 0 and restores the tape exactly;
- include tests with negative/high int64 values to exercise wraparound and signed-bit preservation.

## Risks and points to confirm

1. **Performance:** 48 `finish` calls × two chunks × 1024×1792 inner products, plus recomputed `h_j` projections for uncompute, is substantially heavier on TCG than the original MLP. Watch the 990s boot timeout; weight conversion and loop order may need profiling.
2. **Tape restoration on mode 3:** the flip must occur after `r_j += h_j` and must be undone before `r_j -= h_j`; flipping before the addition can fail to restore because XOR and addition do not commute under carries.
3. **Mode 3 observability:** the flipped delta must survive `fixed_to_float32` and `plus32`. Choose a high bit/word and verify on the actual model; the offline test can only verify the modeled arithmetic.
4. **Rounding contract:** I propose nearest-even for both exact BF16-to-fixed conversions, matching `word.h`’s `pack32` behavior. Confirm if “round” was intended to be ties-away or another rule.
5. **Out-of-range handling:** both `h` and `w` conversions can exceed signed 64-bit range. Setting `numeric_error` is required, but if an error occurs mid-chunk after some tape writes, the tape may not restore; if restoration on numeric error is required, add a preflight validation pass before mutating tape.
6. **Mode/layer target ambiguity:** I propose one-shot (`pos=0`, layer 0, chunk 0). If the spec means every execution of layer 0 or both token passes, the latch must change.
7. **Error-code contract for mode 2:** using `102` for expected mismatch and a separate code for “kill unexpectedly restored” is defensive, but the controller should agree on the exact numeric codes and absence of the `'Q'` blob on mode 2.
8. **Private state initialization:** replacing XOR-backed `loan` state with `state[]` requires zeroing `state[USED]` and confirming every path (`exchange`, keys, feedback) goes through `gdn_read_cell`/`gdn_write_cell`, not direct `loan[]` access outside the catalytic MLP.
9. **Serial hash semantics:** removing `pad` changes the two tape hashes sent in the header from `hash(owner ^ pad)` to `hash(owner)`; `catcas.py` and any controller expectations must be updated together.
10. **No clean backing copy:** `hclean[FF]` is present solely for mode 1 as required; ensure mode 0 never touches it, and do not retain the old `hidden[FF]` BF16 array in the catalytic path.

Proposed commit subject:

`Add NEO_CATINF opcode 195 catalytic MLP guest module`