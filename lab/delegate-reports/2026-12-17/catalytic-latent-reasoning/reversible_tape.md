# catalytic-latent-reasoning / reversible_tape

worker_ref `7fd62c556e6f50638f85` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `f0c727e8aaa2863ab86bf654a68d66da34f960e7e0dc9c6b74a073d80f1ba8f3` · input_sha256 `c73e7b356d35d4b45e12efaa3575cf1cf94833738858d64356a1ab8f9da22178`

---

## Verdict and key observation

**Observation (information-theoretic; falsifiable).** Additive masking `T[i] = τ[i] + v[i] (mod 2³²)` cannot make `v[i]` readable from `T[i]` when `τ[i]` is arbitrary and unknown. A single raw read is uniformly masked by `τ[i]`. The proposed “difference of two reads” only works if one of the two reads is of a state whose difference from the first is already known. In particular:

```c
v    = recompute_v(...);   // the only source of v
r1   = T[i];
T[i] -= v;
r2   = T[i];
// r1 - r2 == v, but this is a tautology: we subtracted v.
```

If the recomputation is removed, `r1 - r2` reveals nothing about `v`; it only reveals the delta the program itself applied. Similarly, a compute–uncompute pair `+v … −v` has a net read difference of zero, not `v`.

**Consequence.** Backup-free storage of independent latent data on arbitrary dirty tape is impossible without clean memory proportional to the data, or without recomputation from read-only inputs. With clean capacity `c` bits and an `N`-word arbitrary dirty tape, restoring all `τ` leaves no net information capacity in the tape for independent `v`. Here all latent values are deterministic functions of the read-only model, seed, position, and known fault, so recomputation is possible—but the tape provides storage capacity only in the sense that it is occupied and later peeled; every read is effectively a recomputation, with a large time cost. This matches the register-program/catalytic view if the “register machine” is allowed to recompute.

I give the strict backup-free construction below, then the significantly cheaper practical variant. None of this was executed.

---

## 1. Catalytic representation and primitives

Let `T[0..USED-1]` be the borrowed tape interpreted as `uint32_t`, with unknown initial words `τ[i]`. Use integer arithmetic modulo `2³²` on raw FP32 bit patterns; never perform floating-point arithmetic on masked words.

Invariant:

```text
T[i] = τ[i] + logical[i]  (mod 2^32)
```

`logical[i] = 0` means the cell is open/restored to its owner value `τ[i]`.

```c
static inline uint32_t bitsF(F x) {
    uint32_t u; memcpy(&u, &x, 4); return u;   /* no FP interpretation */
}
static inline F frombits(uint32_t u) {
    F x; memcpy(&x, &u, 4); return x;
}

/* logical 0 -> v */
static inline void cat_seal(unsigned i, uint32_t v) {
    T[i] += v;                                  /* mod 2^32 */
}

/* known logical change oldv -> newv; preserves τ */
static inline void cat_delta(unsigned i, uint32_t oldv, uint32_t newv) {
    T[i] += newv - oldv;
}

/* inverse: logical v -> 0, restores τ[i] */
static inline void cat_peel(unsigned i, uint32_t v) {
    T[i] -= v;
}
```

A read requires a producer that recomputes the exact current logical word from read-only state and control:

```c
typedef uint32_t (*WordProd)(void *ctx, unsigned i);

static uint32_t cat_read(unsigned i, WordProd P, void *ctx) {
    uint32_t v = P(ctx, i);          /* recomputation; must NOT read T[i] */
    uint32_t r1 = T[i];
    cat_peel(i, v);
    uint32_t r2 = T[i];
    (void)r1; (void)r2;              /* r1-r2 == v by construction */
    return v;
}
```

A logical write is `cat_delta(i, oldv, newv)`, where `oldv` must come from the producer or from clean control state. A raw store `T[i] = newv` would erase `τ[i]` and is forbidden.

### Why “difference of two reads” is not a read primitive

For a fixed `i` and arbitrary `τ[i]`, `T[i]` before any producer evaluation is `τ[i] + v`. Since `τ[i]` is arbitrary, `T[i]` is uniform and contains zero information about `v`. Two raw reads of the same cell without an intervening known change are identical. Two reads around our own `T[i] -= v` differ by `v` only because we supplied `v`.

Thus the only valid “read” is:

1. recompute `v` from model/seed/control;
2. peel `T[i] -= v`;
3. optionally check `r1 - r2 == v` as an operational check that the subtraction happened.

This is a hard limitation, not an implementation detail.

---

## 2. Component-by-component design

Assume `WIDTH=1024`, `BANK=1024` words (4096 B), keys occupy 1536 words (6144 B), feedback occupies 1024 words (4096 B), and `USED=3584` words (14,336 B), matching the storage table.

### A. Feedback vector (`FEED .. USED-1`, 4096 B)

Write at the end of position 0, where the current loop does:

```c
gdn_write_cell(FEED+j, times32(x[j],0x3b800000U));
```

Use the catalytic wrapper: if the cell is currently open (`logical=0`), `cat_seal(FEED+j, bitsF(v))`. Do not retain `x` as a backup if the strict design is being tested; the loop may still zero `x`.

Read at the start of position 1:

- **Batched producer:** recompute the final normalized `x` of position 0 from `model` and `seed` exactly once, producing all 1024 words; for each `j`, `x[j] = frombits(cat_read(FEED+j, producer, ctx))`. Leave each cell peeled (`τ`), since this is the last use of feedback.
- **Per-word producer (strict small-state):** for each `j`, recompute the position-0 replay up to the final normalization for word `j`, then call `cat_read`. This is 1024 replay evaluations rather than one.

No re-seal after this read is needed because the loop has only two positions.

### B. Saved first-position keys (`KEY .. FEED-1`, 6144 B)

At each of the six attention layers in position 0, after computing a key vector, seal the words:

```c
for each word j of block b:
    cat_seal(KEY + off[b] + j, bitsF(k[j]));
```

At the corresponding attention layer in position 1, materialize the key block by replaying position 0 from seed through attention block `b`, then for each word:

```c
k[j] = frombits(cat_read(KEY + off[b] + j,
                         prod_key_pos0_b, ctx));
```

After the block is consumed, leave all its cells peeled. Do not reseal.

- One clean 1024-byte key window per block gives one prefix replay per block.
- A 6144-byte clean window holding all six keys allows one replay for all six blocks, but costs more clean memory than a 4 KB scratch and is not needed.
- With only per-word registers, each of the 1536 key words requires its own prefix replay.

### C. One recurrent tile (`loan` words `0..BANK-1`, 4096 B)

The tile is updated during `layer(p,pos)` and swapped through the 17 parked clean slots. In the strict design every `gdn_read_cell`/`gdn_write_cell` on the bank is wrapped:

```c
static F cat_gdn_read(unsigned j, ...) {
    return frombits(cat_read(j, prod_current_tile_word, ctx));
}
static void cat_gdn_write(unsigned j, F newv, ...) {
    uint32_t old = prod_current_tile_word(ctx, j);
    cat_delta(j, old, bitsF(newv));
}
```

At a swap with parked slot `slot`:

1. The current bank value is needed to move into `slot`. Recompute it with the tile producer; use it to peel the bank and save it to `slot` as the loop does.
2. Load the incoming `slot[j]` as the new logical bank value with `cat_seal(j, bitsF(slot[j]))`.
3. Run the layer; its reads/writes again use the producer.

In the two-position loop, at position 1 the updated tiles are dead at the end except for routing through the ring. The last uses must be peeled, not resealed. If the loop is generalized beyond two positions, every tile’s final use must be identified and left peeled.

**Cost warning:** a tile producer is much more expensive than a feedback or key producer because it depends on a prefix of layers and, for position 1, on position 0’s recurrent states. The number of hooks is on the order of `1024 ×` the number of tile reads, writes, and swaps—tens of thousands of producer evaluations before any per-word explosion. This is the dominant cost.

---

## 3. Fault handling

The current fault block is not compatible unchanged with additive masking because it assumes raw loan words are logical words.

- **Fault 1 (`gdn_write_cell(j,0)` on bank):** if `gdn_write_cell` is implemented as a logical write, zeroing means `cat_delta(j, old_tile_word, 0)`, which restores the mask and sets logical state to zero. The recomputation producer must then report zero for the faulted state, so later reads return zero rather than the pre-fault tile. If the fault were implemented as raw `T[j]=0`, `τ[j]` would be irreversibly destroyed; no backup-free scheme can restore it.
- **Fault 2 (`gdn_write_cell(j,0)` on keys):** same: peel the original key word to `τ`, mark logical key as zero, and let the position-1 producer return zero. This costs one key-prefix recomputation at fault injection.
- **Fault 3 (`loan[j] ^= SIGN` on raw tape words):** this is the hardest case. After raw XOR, the word is `(τ[j]+v[j]) ^ SIGN`; subtracting `v[j]` does not restore `τ[j]`, because XOR is not additive masking modulo `2³²`. Two options:
  1. **Restoration-only:** immediately cancel the known fault with `T[j] ^= SIGN`, then peel normally. This tests restoration but makes the fault a logical no-op.
  2. **Translate to logical sign flip:** cancel the raw XOR first, then recompute the original feedback word `v` and apply `cat_delta(j, v, v ^ SIGN)`. The position-1 producer then returns `v ^ SIGN`. This preserves the intent of a sign-flip fault, but it is not bit-for-bit equivalent to the current raw-XOR behavior against arbitrary owner bytes.

  **Counterexample to exact equivalence:** with unknown `τ`, the logical effect of raw XOR is `((τ+v)^SIGN)−τ`, which depends on `τ`. No deterministic backup-free reader can recover a `τ`-independent corrupted value from that word. If the V16 test requires the same corrupted output as the backing version for fault 3, backup-free additive storage cannot meet that requirement without extra clean state or known owner bits.

---

## 4. C-like pseudocode against `loop.h`

The following shows the wrapper structure; producers are deterministic replay routines over `model` and `seed`.

```c
/* T is the loan tape viewed as uint32_t T[USED].  No backing[]. */

static void cat_write_logical(unsigned i, WordProd P, void *ctx, F newv) {
    uint32_t old = P(ctx, i);              /* exact current logical word */
    cat_delta(i, old, bitsF(newv));        /* preserves tau */
}

static F cat_read_logical(unsigned i, WordProd P, void *ctx) {
    return frombits(cat_read(i, P, ctx));  /* peels to tau */
}

/* Position 0 write of feedback: */
for (unsigned j = 0; j < WIDTH; j++) {
    F v = times32(x[j], 0x3b800000U);
    cat_seal(FEED + j, bitsF(v));          /* cell must be open before seal */
    x[j] = 0;
}

/* Position 1 start: */
if (fault == 1) {
    /* logical zero of current bank: recompute old bank words and peel */
    for (unsigned j = 0; j < BANK; j++) {
        uint32_t old = prod_bank_pos0(j, ctx);
        cat_peel(j, old);                  /* logical zero */
    }
}
if (fault == 2) {
    for (unsigned j = KEY; j < FEED; j++) {
        uint32_t old = prod_key_pos0(j, ctx);
        cat_peel(j, old);                  /* logical zero */
    }
}
if (fault == 3) {
    for (unsigned j = FEED; j < USED; j++)
        T[j] ^= SIGN;                      /* cancel known raw fault */
    /* optionally: translate to logical sign-flip here */
}

for (unsigned j = 0; j < WIDTH; j++) {
    uint32_t v = prod_feedback_pos0(j, ctx);
    if (fault == 3 && TRANSLATE_FAULT3) v ^= SIGN;
    x[j] = frombits(cat_read(FEED + j, const_prod, &v));  /* peel */
}

/* Recurrent layers: replace gdn_read_cell / gdn_write_cell with
 * cat_read_logical / cat_write_logical using prod_tile_word.
 * At the final use of each tile/key/feedback cell, do not reseal. */

/* No restoration copy is performed in execute().  After infer returns,
 * the existing tapehash(t, after) == dirty check is the restoration test. */
```

For the tile swap, the loop becomes conceptually:

```c
F *slot = parked[(turn - 1) % 17];
for (unsigned j = 0; j < BANK; j++) {
    uint32_t old = prod_tile_word(j, ctx);  /* recompute old bank word */
    uint32_t inc = bitsF(slot[j]);
    cat_delta(j, old, inc);                 /* tau + inc */
    slot[j] = frombits(old);                /* park old value */
}
/* layer() uses cat_read_logical/cat_write_logical on bank words 0..BANK-1 */
```

The `cat_delta` step assumes `T[j]` was sealed as `τ[j]+old`. If `T[j]` was already peeled because the fault zeroed it, the producer must report the faulted logical value (`0`), not the pre-fault value.

---

## 5. Recomputations per read (order of magnitude)

Let one “layer pass” mean one execution of one recurrent/attention layer in a position-0 replay; a full position-0 replay is 24 layer passes plus the final normalization.

| Component | Batched producer | Per-word producer (strict registers) |
|---|---:|---:|
| Feedback, 1024 words | 1 full pos-0 replay for all words | 1024 prefix/full replays |
| Keys, 6 blocks | prefix replays through layers 3,7,11,15,19,23: `4+8+12+16+20+24 = 84` layer passes (≈3.5 full pos-0 passes) | `256 × 84 = 21,504` layer passes (≈896 full passes); 1536 prefix replays |
| One tile | at least one producer replay per swap/read prefix; 17 swaps in position 0 and 18 in position 1, plus layer hooks | multiply every tile hook by 1024; tens of thousands of prefix replays |

Additional costs:

- Fault 2: one extra key-prefix replay to peel the logical keys to zero.
- Fault 1: one extra tile producer for the current bank.
- Fault 3 translated: one extra feedback replay.

These counts assume a **pure producer** that can run a position-0 replay with its own scratch without disturbing live parked tiles, convolution histories, or position-1 state. That assumption is significant: the full model also has 1,327,104 bytes of convolution histories and 69,632 bytes of parked tiles in ordinary RAM. If a replay must use separate scratch for those, clean bytes could exceed the 14,336-byte backing and the design loses its advantage. This is unresolved from the supplied files.

---

## 6. Restoration proof and kill controls

**Invariant:** every tape word is `τ[i] + logical[i]`; every logical update is an exact additive delta; every final-use read peels the exact logical value.

**Termination:** after position 1, every feedback word, every saved-key word, and every tile word has been peeled on its last use and not resealed. Therefore `T[i] == τ[i]` for all `i < USED`. The guest then takes `tapehash(t, after)`; it must equal `dirty`. The subsequent `t[j] ^= pad[j]` returns the original owner tape. No `backing[]` copy and no `erase(backing, ...)` exists.

**Kill controls:**

1. Delete one or all `cat_peel`/`T[i] -= v` operations: the corresponding word remains `τ[i]+v`; the after-hash differs from `dirty` with probability `1−2⁻²⁵⁶` (and byte-for-byte comparison fails unless `v=0`).
2. Replace a peel with raw `T[i] = 0`: `τ[i]` is destroyed; restoration fails for arbitrary owner data.
3. Keep peels but drop seals: the word becomes `τ[i]−v`; restoration fails.
4. Wrong producer bit: peel subtracts the wrong value, leaving residue; restoration fails. This is a good test of exact replay determinism.
5. If `v=0` for a particular word, that word’s peel is untestable by that word alone; use nonzero probe words or per-word diagnostics when validating.

---

## 7. Clean-byte comparison

Accounting separately for the loop’s existing `x[WIDTH]` activation array (4096 B, already present in `infer`) and for the extra backing being replaced:

| Mode | Extra clean working bytes beyond existing loop arrays | Total clean working state (including existing 4096 B `x`) | Tape writes | Recompute |
|---|---:|---:|---|---|
| Current backing | 14,336 B `backing[]` | 18,432 B | raw logical writes, restore from `backing` | none |
| Strict register-only catalytic | ~32–64 B registers/counters (no vector buffer; theoretical producer assumed) | ~4,128–4,160 B | all three components sealed and peeled | enormous; per-word prefix replays; likely impractical |
| Windowed catalytic | 4,096 B scratch + ~32–64 B registers = ~4,128–4,160 B | ~8,192–8,224 B | optional/forced tape seals for kill test | batched: 1 feedback replay + 84 layer passes for keys; tile still expensive unless scratch carries tile |
| Practical no-tape variant | 4,096 B scratch + ~32–64 B registers | ~8,192–8,224 B | none (dirty tape untouched) | keep feedback in `x`; recompute keys from pos-0 prefixes (84 layer passes) or one replay with 6 KB buffer; tile carried in scratch |

Savings versus 14,336 B:

- Strict: 14,336 − ~64 = ~14,272 B saved (≈99.6%), at potentially prohibitive time cost.
- Windowed: 14,336 − ~4,160 = ~10,176 B saved (≈71.0%).
- Practical no-tape variant makes the kill control irrelevant because there is no inverse to drop; if the experiment must demonstrate catalytic restoration, the tape seal/peel path must actually be exercised.

The 2,048 unused tape bytes beyond `USED` are still owner bytes unless shown otherwise; they cannot be counted as clean registers.

---

## 8. Exactness and unresolved evidence

**Why rounding/non-associativity is avoided:** all tape operations are `uint32_t` addition/subtraction modulo `2³²` using `memcpy` bit reinterpretation. No FP arithmetic is performed on masked words. Since the model itself is executed by bit-exact integer-emulated FP and producers replay the same fixed order, the logical words are identical bit patterns, including negative zero and any NaN payloads. Any reassociation, parallel reduction, FMA contraction, or FP canonicalization in a producer would break restoration.

**Uncertainties / missing evidence:**

- The supplied loop does not show the internals of `layer`, `attention`, `gdn_read_cell`, or `gdn_write_cell`; the exact tile hook count and whether the layer can be streamed word-by-word with only registers is not established.
- A strict register-only producer appears to require at least enough scratch to run a layer, and possibly separate convolution-history scratch; without that, the “~32–64 B” claim is theoretical and not a verified implementation.
- Fault 3 as raw XOR is fundamentally incompatible with additive masking for arbitrary owner bytes; a test demanding bit-identical fault behavior to the backing version would falsify the backup-free design.
- The current owner fixture is described as deterministic and padded. If known padding/zero bits exist in the owner data, they are genuine extra clean capacity, but the brief does not quantify them, so the design does not rely on them. Using the fixture seed to regenerate `τ` would be a hidden backup and should be forbidden in the kill controls.
