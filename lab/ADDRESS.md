# Can explicit operations recover a value from Qwen memory?

**Neo3000 · CatCAS CPU · 15 December 2026 MST · Qwen3.5-0.8B BF16 · Frozen J receiver**

**Yes, on this programmed interface.** Across 3,072 addressed reads the
conditioned route made exactly the same choice as decoding the value
in isolation, including the same errors. On overlapping addresses with
a rewrite it recovered **384/384 polarities and 330/384 image choices**.
Pooling those very same heads directly gave **264 and 231**. The original
signed 16×16 update gave **192 and 192**.

**A stronger 16×16 memory solved every choice.** Its write updates leave
the other address unchanged. With raw values it got 3,072/3,072. Storing
the frozen decoder's estimates instead reproduced its image errors.
Three fixed decay rates with the same J input also matched the conditioned
scores. This is evidence for a useful way to read a programmed recurrent
state. The experiment gives no evidence of a uniquely neural memory
advantage or autonomous use of the protocol.

![Measured accuracy on overlapped keys with a rewrite](neo-q38-address-20261215.png)

[Preregistered design](../tools/qwen35-small-probe/qtape/holo/address/PLAN.md) ·
[Analytical proof](../tools/qwen35-small-probe/qtape/holo/address/DERIVATION.md) ·
[All scores](neo-q38-address-20261215-results.json) ·
[Precision stress](neo-q38-address-20261215-precision.json)

## What actually ran

The [previous blind study](RETRIEVAL.md) found no reliable delayed address
selection with an unmarked sequence. Here, three new operations supply
structure explicitly. The [encoder](neo-q38-address-20261215-encode.json)
took continuous 16-vectors through a frozen input map, four HOLO-loaded
Qwen blocks and the existing 32D J projection. The
[memory process](neo-q38-address-20261215-memory.json) separately executed
the real gated delta recurrence of Qwen block 0. An opt-in
[instrumented build](../tools/qwen35-small-probe/qtape/holo/address/tap_build.py)
exposed its native read before gated normalization. No stable runtime
source was patched.

1. WRITE supplies a padded unit key, the 32D message and a three-coordinate
   write index to all 16 heads after convolution. The query is zero.
2. HOLD suppresses new writes. Decay still runs.
3. READ supplies only the requested key as query. Both key and value
   inputs to the update are zero. The second read follows one further
   decay. Each estimate uses just its own output and the log of addresses.

The residual input to the memory graph was zero throughout. The resulting
write gain was 0.5 on every head. The 16 decay factors came from the
frozen model. The protocol supplies the addressing logic, separate value
encoding, index tags and explicit readout. No tokenizer, token IDs,
sampling, model server, language output or new training entered this run.
It is a CPU intervention on the first recurrent block, with an external
decoder. It does not demonstrate a full 24-layer generative pass, a
dirty-tape restoration or a speed or memory saving.

## Material, blinding and paired controls

The [source draw](neo-q38-address-20261215-design.json) used 480 distinct
images excluding all 288 source rows of the two preceding retrieval tests.
The same public collection has been used elsewhere in the Lab. Credit to
E. Alpaydin and C. Kaynak for the [UCI optical handwritten digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The
pinned scikit-learn copy was pooled from 8×8 to 4×4, centered and
normalized. The decision concerns a pair of vectors, with no ten-class
recognition claim.

There were 96 independently randomized frames per panel. In one panel
the two live values were an image and its negation. In the other they
were different images from different digit classes. A third image of
a distinct class served as the stale value. Frame nesting was preserved
throughout. Each frame had four regimes and two assignments per regime.
A and B were random unit addresses with either zero or 0.75 inner product.
Each regime used both X,Y and Y,X assignments with fixed keys and order.

| Regime | Key cosine | Writes before HOLD and both reads |
|---|---:|---|
| Clean | 0 | A ← X, B ← Y |
| Overlap | 0.75 | A ← X, B ← Y |
| Rewrite | 0 | A ← Z, B ← Y, A ← X |
| Joint stress | 0.75 | A ← Z, B ← Y, A ← X |

The [local key opening](neo-q38-address-20261215-opening.json) followed
the Git prediction seal. The original source indices, labels, custodial
key and scoring choices stayed off CatCAS. The encoder necessarily saw
the numerical payloads and the program knew which addresses changed.
The first recurrent process could not access the raw source, hidden
vectors, compact predictions or fitted receiver. The
[conditioned reader](neo-q38-address-20261215-read.json) had the measured
outputs and key schedule, with the original J writes blocked.
A [separate shuffle](neo-q38-address-20261215-mix.json) anonymized
13,632 rows. The [frozen receiver](neo-q38-address-20261215-decode.json)
saw 32D rows with access to order, source, model, controls, taps and
write bank blocked. It had no target, alternatives or query interface.
It held the same 43,952 fitted entries throughout. This is procedural
blinding under one custodian. There was no third-party adjudicator.

## Observed choices

Each entry has 384 decisions per panel. A correct decision requires
a positive dot product of the prediction with target minus competitor.
The half-credit band was ±1e−10. No primary decision landed in it.

| Method | Clean | Overlap | Rewrite | Joint stress |
|---|---:|---:|---:|---:|
| **Polarity** | | | | |
| Original signed 16×16 | 384 | 192 | 384 | 192 |
| Direct head pooling | 384 | 268 | 381 | 264 |
| Query-conditioned | **384** | **384** | **384** | **384** |
| Repeated single head | 384 | 271 | 381 | 266 |
| Three fixed rates | 384 | 384 | 384 | 384 |
| Dual keys, raw values | 384 | 384 | 384 | 384 |
| **Image** | | | | |
| Original signed 16×16 | 384 | 192 | 384 | 192 |
| Direct head pooling | 330 | 233 | 318 | 231 |
| Query-conditioned | **330** | **330** | **330** | **330** |
| Repeated single head | 330 | 229 | 319 | 227 |
| Three fixed rates | 330 | 330 | 330 | 330 |
| Dual keys, raw values | 384 | 384 | 384 | 384 |

* The first read by itself gave **192/192 signs and 165/192 images**
  under joint stress, as did the second. Both assignments and both
  queries were correct on 96/96 polarity frames and 70/96 image frames.
  Conditioning won against the stale alternative on 178/192 polarity
  and 167/192 image probes of rewritten A. This is a different alternative
  from the main choice, so 100% polarity does not mean perfect stale rejection.
* In that regime the original signed rule always preferred the newest
  value. It got every A right and every B wrong. The relevant update
  is $K'=0.8K+0.5(v-0.8Kk)k^\top$. Overlap alone was already sufficient
  to induce this failure. The signed rule got all orthogonal queries.
  A new dual direction solves this two-key problem exactly. Its raw
  image advantage over the conditioned reader was 14.06 points
  (paired 95% interval 9.38 to 18.75).
* Feeding the frozen singleton estimates to the original matrix gave
  248/384 signs and 230/384 images in joint stress. The dual version
  gave 384 and 330. The frozen linear decoder on conditioned messages
  gave 384 and 300. Reversing which query response was used reduced the
  primary scores to 0 and 54. Ignoring the query or ignoring the
  assignment gave exactly 50% by counterbalancing.
* The unmarked sequence on the same clean examples gave 188/384 signs
  and 181/384 images. It used three intervening distractors and a forked
  final probe as in the prior study. That comparison changes several
  aspects of the protocol. The strongest isolation of the query decoder
  is the comparison with direct pooling on **identical measured taps**.

## Statistical decisions

All eight preregistered gates passed. Each required at least 75% absolute
accuracy, at least five points gain, a positive lower 0.625th percentile
of the paired bootstrap and one-sided exact sign p below 0.00625.
Bootstrap resampling used 50,000 draws of 96 whole frames per panel
(seed 38771). The sign test counts which method wins each non-tied frame.
The intervals describe means. Multiple decisions from one frame never
increase its sampling weight.

| Conditioned minus comparator | Gain in points | Paired 95% interval | Better / tied / worse frames | One-sided p |
|---|---:|---:|---:|---:|
| Clean polarity vs implicit | 51.04 | 47.14 to 54.69 | 93 / 3 / 0 | 1.01e−28 |
| Clean image vs implicit | 38.80 | 32.55 to 44.79 | 77 / 10 / 9 | 6.71e−15 |
| Joint polarity vs chance | 50.00 | 50.00 to 50.00 | 96 / 0 / 0 | 1.26e−29 |
| Joint image vs chance | 35.94 | 31.25 to 40.63 | 70 / 25 / 1 | 3.05e−20 |
| Joint polarity vs direct | 31.25 | 29.17 to 33.59 | 96 / 0 / 0 | 1.26e−29 |
| Joint image vs direct | 25.78 | 21.88 to 29.69 | 70 / 25 / 1 | 3.05e−20 |
| Joint polarity vs signed | 50.00 | 50.00 to 50.00 | 96 / 0 / 0 | 1.26e−29 |
| Joint image vs signed | 35.94 | 31.25 to 40.63 | 70 / 25 / 1 | 3.05e−20 |

The signed baseline's frame mean equals chance on every joint frame.
These two contrasts contain the same information. A zero-width bootstrap
interval at the ceiling reflects zero variation here and gives no guarantee
on new populations. The two image choices use the same public dataset
family. Transfer to other domains, longer histories or natural prompts
remains untested.

## Why the interface worked

Each head returns a linear mixture of the writes. Its decay varies with
the head. The index channels expose the coefficient of each write in this
one query. Let $T$ contain these responses and $Y$ the 32 payload
coordinates across heads. The reader selects the row of $T^+Y$ for the
last occurrence of the requested address using a relative SVD cutoff
of $10^{-5}$. The input values themselves never enter that inverse.

The [derivation](../tools/qwen35-small-probe/qtape/holo/address/DERIVATION.md)
factors the ideal response into a diagonal gain, a Vandermonde matrix
and one diagonal projection per write. For these keys, the requested
projection is at least 23/32. Three distinct clocks suffice in exact
arithmetic for up to three writes. All 768 joint-stress response
matrices had rank three at the chosen cutoff. A single clock repeated
across the heads lost that ability. The
[secondary controls](../tools/qwen35-small-probe/qtape/holo/address/DIAGNOSTICS.md)
were fixed during encoding before the first addressed run.
The three-clock control used 1, 0.8 and 0.5 in FP64 and had maximum
joint relative J error 4.14e−14 or less. It retained the Qwen encoder
and the same receiver. Thus diverse time constants suffice for the
observed separation without a learned choice of rates.

## Numerical and causal checks

* Eight counterfactual zero-payload runs left all tags unchanged and
  erased all measured payloads. Eight zero-query runs produced zero
  outputs with identical full-state hash sequences. Swapping the
  assignments left the tags bit-identical across every paired history.
* The worker checked state support and every state update. Maximum
  absolute errors were 9.08e−8 for the state versus independent FP64
  recurrence and 1.02e−8 for the native read versus contraction of the
  measured state. The [offline closed-form audit](../tools/qwen35-small-probe/qtape/holo/address/audit.py)
  reproduced all 3,072 payloads within 1.16e−8 and their tags within
  1.69e−8. Independent transposed least squares matched the output of
  the inverse within 1.92e−13. Both signed rules matched within 1e−15.
* The independent integer projection matched bitwise, with maximum
  dense deviation 1.12e−7. Every decoder row passed reversal parity.
  The second forward implementation differed by at most 2.23e−16.
  A compensated scalar implementation using the source indices and
  both hidden permutations checked all 39,936 main and diagnostic
  two-choice decisions. These are arithmetic checks on reused data.
* On joint stress, relative J reconstruction error had median 7.81e−6,
  95th percentile 6.61e−5 and maximum 1.513e−4. Exact agreement on
  decisions coexists with real continuous error. The maximum norm of
  the inverse row grew from 6.85 on clean reads to **14,982.28**.
  Noise in a small singular direction matters.

### Precision sensitivity after opening

A separate [post hoc check](neo-q38-address-20261215-precision.json)
rounded the measured 35 output channels per head once, then performed
the same inverse in FP64. It neither reran the model nor estimated
new task accuracy. The BF16 weight archive stayed unchanged.

| Storage of the measured read | Median relative J error | Worst | Above 1% error |
|---|---:|---:|---:|
| FP32 as measured | 0.000781% | 0.01513% | 0/768 |
| Simulated FP16 | 3.484% | 30.77% | 553/768 |
| Simulated BF16 | 30.58% | 134.72% | 768/768 |

Preserve FP32 at this boundary and FP64 in the solve. A claim about
reduced precision in any other part of the model needs its own test.

## Cost and interpretation

The two scientific workers ran 4,040 encoding and control steps and
8,544 instrumented steps. Synthetic engineering used 17 more. Each
worker streamed 1,537,627,008 bytes in 23,464 reads from lossless HOLO.
Encoding took 194.8 s and the intervention took 326.0 s including loads
and audit traffic. The remaining three scientific roles totaled 5.65 s.
The largest sampled unit peak was 1,728,753,664 bytes under an 8 GiB
hard limit. All six units exited with zero swap, OOM events and guest
boots. These are instrumented costs, unsuitable as throughput benchmarks.

| Memory rule | State at the tested precision, excluding model and working buffers |
|---|---|
| Qwen first matrix | 16 × 128 × 128 FP32, 1,048,576 bytes even though only 35 × 16 coordinates per head are occupied |
| Three fixed rates | 3 × 35 × 16 FP64, 13,440 bytes including tags |
| Original signed rule | 16 × 16 FP64, 2,048 bytes |
| Dual-key signed rule | Same matrix plus the other address when updating |

The programmed reader also uses up to three 16D key rows (384 bytes
as FP64), 16 × 35 tapped FP32 entries per read (2,240 bytes), a 16 × 3
or smaller SVD and FP64 work arrays. The hardware measurement includes
additional live context, model and audit buffers. The comparison
measures utility under different allocations. It is not an equal-byte
or equal-compute contest.

**Next experiment.** First measure isolated discrimination on a fresh
private panel before measuring memory. Compare this fixed 0.8B route and
a stronger encoder independently aligned on separate public anchors,
keeping the J receiver and raw dual-key reference fixed. Then measure
the additional errors at retrieval. Here all 54 joint image errors
were already present in the isolated representation and receiver.
That observation cannot locate the loss between the camera, encoder,
projection and receiver. It does identify where a model upgrade must
show its benefit. A separate task would test whether a model can
generate the operations without an external schedule.

## Offline verification

From the Neo3000 root, set DIGITS to the scikit-learn digits.csv.gz
matching the [design hash](neo-q38-address-20261215-design.json).
The draw used NumPy 2.3.5. Exact QR and replay bytes require a compatible
numeric stack and Git history containing the seal.

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
A=tools/qwen35-small-probe/qtape/holo/address
python3 -B -m unittest discover -s "$A"
python3 -B "$A/score_address.py" "$DIGITS"
python3 -B "$A/precision.py"
~~~

The replay verifies the sealed tree, receipts, draw, paired controls,
closed-form answer, row order and decisions without loading a model.
The actual hidden vectors and synchronized state hashes are preserved.
Full numerical reruns of the encoder or frozen neural receiver require
the original pinned CatCAS weights and calibration. Offline verification
does not independently attest physical hardware or prove that nobody
with privileged access inspected the key.

| Milestone | Neo3000 revision |
|---|---|
| Pre-contact design and source hash | 8092b90 |
| Address reader and diagnostic controls | 2409110 |
| Analytical audit and scoring rules | ea0a558 |
| Full prediction seal | 625e9c3 |
| Opening and registered scores | e8b013f |
