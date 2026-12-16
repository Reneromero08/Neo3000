# NEO ∞ · What two orientations preserve

15 December 2026 Arizona · CatCAS · V16 OP166 · studies 172–175

**Checkpoint at the user's pause.** All four measurements are closed.
[The blind test](neo-infinity-frames-174-results.json) passed the
prespecified paired-view criterion. Two aligned predictions improved
absolute sign accuracy in every scene. The compact raw solver beat
the neural path. [The MPNet interaction](neo-infinity-joint-172-results.json)
failed both utility gates. No live job or unopened packet remains.

## What the blind measurement establishes

A quarter turn and reflection applied in opposite orders produce two
views x and Rx of the same 4×4 image. R reverses the 16 coordinates.
Verify this identity on unrounded targets and Q24 replies. For the
unchanged frozen decoder f, let a = f(J(x)), b = R f(J(Rx)). The
intervention is m = (a+b)/2. The output in the other frame is Rm.
These are two measurements of one target. Only the first frame counts.

For any nonzero x and y, a uniformly oriented late hyperplane through
zero gives equal signs with probability 1 − angle(x,y)/π. Rotation
symmetry reduces disagreement to two sectors of total angle 2θ.
[Integer bounds](ANGLES169.md) enclose that probability for the dyadic
inputs. A valid zero prediction earns half. The eight missing pairs
earn zero. Keep all 256 paths and use 32 independent scenes for uncertainty.

| Frozen read or control | Expected sign agreement | Correct of 16,384 late questions | Exhaustive ternary agreement |
|---|---:|---:|---:|
| First residual | 70.27% | 11,649 | 70.25% |
| Second residual, aligned | 71.27% | 11,725 | 71.26% |
| **Registered residual mean** | **77.84%** | **12,862** | **77.84%** |
| Registered linear mean | 73.24% | 12,040 | 73.33% |
| Omit registration | 62.41% | 10,225 | 62.39% |
| Substitute next lane | 62.83% | 10,318 | 62.73% |
| Raw solver at matched coverage | 96.87% | 15,872 | 96.87% |
| Raw solver, unrestricted | >99.99999% | 16,384 | >99.99999% |

The primary 95% scene interval was 76.02–79.41% (50,000 resamples,
seed 174019). Paired gains over the first and second view were 7.57
and 6.56 percentage points, with intervals 6.96–8.15 and 5.95–7.18.
The two negative controls lost 15.43 and 15.00 points. On the 240
mutually available paths the next-lane loss stayed at 13.34 points.
All four one-sided scene sign tests gave 32 wins, zero ties and
p = 2⁻³² each, below the precommitted .0125 threshold. The late
questions were 64 normalized Gaussian directions per path, with
no true or answered ties for the registered mean. Their 78.50%
agreement is a separate diagnostic on these same scenes.

### Why the old order test was insufficient

On [the spent 166 archive](neo-infinity-frames-173.json), the two
singles scored 70.48% and 70.93%, versus 77.71% registered. This was
exploratory. For δ = x − Rx we have Rδ = −δ. Every even vector has
zero dot product with δ. Removing the entire even part left the old
235/256 order wins intact, also observed on the new panel. The new
registered order score was 246/256. Reversing the same prediction does
not provide independent confirmation.

Exact rational arithmetic checks the identity

    (||x−a||² + ||x−b||²)/2 − ||x−m||² = ||a−b||²/4.

On 248 completed pairs the mean reduction was 0.144424. Squared error
fell from 0.592720 and 0.556411 to 0.430141 (even 0.204019, odd
0.226123). Without registration the even error stayed identical and
the odd error rose to 0.611175. The identity guarantees reduced error
relative to the two-error average. Improvement over each single on
absolute signs required the separate blind measurement.

### Custody and cost

[Protocol](../tools/qwen35-small-probe/qtape/holo/conjunction/REPLICATION.md)
51d6c64 · code c5d4513 · commitments e60cb3a · sender 12cae18 ·
permuted packet f8a307f · predictions 91bf705 · opening 98cf203 ·
result 5d0ae70. One custodian controlled the procedural blind. Git
records ordering. There was no independent remote attestation. Seeds
stayed local through prediction commitment. Two isolated services,
no tokenizer, server, training or receiver change. The read saw only
permuted pairs of 32-dimensional J vectors, with zeros for refusals.

* AGS V16 46728c4ff32d2736611d71b59f57926fb26c7c10 plus the pinned
  [OP166 leaf](CERTIFIED.md). The earlier commissioning faults remain
  binding. The 18 boots comprised ten compatibility checks and eight
  live sessions. Eight occupied pads, eight loans each. All 64 owner
  returns and final tape hashes verified. Guest active / tape / recovery
  bytes were 8,192 / 16,384 / 16,384 per session. No general rollback
  claim for neural, host or accelerator state.
* Four Qwen3.5-0.8B BF16 HOLO blocks on all six CPU cores, 4,552 positions
  (1,024 enrollments, 2,046 queries, 1,474 endpoints, eight references).
  There were 23,464 weight reads delivering 1,537,627,008 bytes. Peak
  sender group 1,746,911,232 bytes, 283.35 s. The measured worker phase
  used 4.20 cores on average, including serial work. Independent dense J
  check maximum error 5.02 × 10⁻⁸. Decoder package 43,952 entries,
  512 reads per evaluation, reversed-order and independent evaluations
  charged, maximum discrepancy 2.23 × 10⁻¹⁶ or less. Receiver 0.20 s,
  peak 22,097,920 bytes. Serial traffic excluding fixtures 1,499,200
  bytes in and 309,696 out. Paired wire 131,072 bytes. Retained 174
  artifacts through opening 11,047,633 bytes. Classical evidence remains.
* [Independent C replay](neo-infinity-frames-174-host.json) with address
  and undefined-behavior sanitizers matched all 73,728 reply words and
  refused altered owner, reply digest, reply word and terminal J records.
  No wrong admissions in 4,492 accepted reads. Prefix and presentation
  checks passed. Q14 alone completed all five tables on all 256 paths.
  A conventional cache matched 61,440 words on those tables with 797
  fresh proposals versus 1,287. The second orientation already existed
  in this schedule. Buying it solely for precision adds a second endpoint
  encoding and read per accepted path, plus delivery. Combining available
  views needs one prior 16-double vector per path. A full pair cache can
  retain both in 256 bytes. Raw reversal avoids a second network call.

## What failed on CatCAS

[172 protocol](../tools/qwen35-small-probe/qtape/holo/conjunction/PROTOCOL.md)
d9da308 · execution f6d42c7 · scorer a1951ec · observations cf389db ·
decision e8008df. On the opened [balanced grids](ANGLES169.md), two
signed streams of frozen MPNet activations interacted through a designed
grouped attention rule and a fifth frozen block. This is an engineered
path. Both physical cuts produced exactly zero. The full route got
5,199/10,108 available decisions (51.43%, interval 50.35–52.62%),
below the 55% gate, and 5,199/10,872 overall after 191 missing grids.
The direct residual product got 58.29% available and the camera 57.87%.
The fifth block beat its algebraic bypass by nine cells, interval
−0.79 to +1.05 points. Of 239 perfect grids only 161 had both correct
orientations throughout. In 57 both factors were consistently reversed.
The raw solver got all 2,718 grids. No fresh blind escalation for this
candidate. Six workers used 2,947.14 CPU seconds in 521.18 s, peak
711,221,248 bytes. Charge 11,778 prefix positions, 97,262 fifth-block
positions, 156,579,840 cached signed bytes and 239,437,824 parameter
bytes. The separate 174 result leaves this rejection intact.

## Independent post-opening GPU audit

[175 design](../tools/qwen35-small-probe/qtape/holo/conjunction/accelerator/DESIGN.md)
7ef99fa · input b057be7 · [observation](neo-infinity-device-175-audit.json)
d0818c1 · [counts](neo-infinity-device-175-results.json) edd9790.
This was a physical Vulkan computation on the CatCAS GTX 1050, separate
from the QEMU loan and the CPU-only blind forecast. No model invocation.

Enumerate (3¹⁶−1)/2 = 21,523,360 antipodal classes of nonzero
directions with coordinates in {−1,0,1}. Score exact ties at half.
Multiply each stored binary64 vector by a power of two and bound its
integer L1 norm below 2¹²⁶. Rank the first eight-coordinate sums
together with the negatives of the second eight-coordinate sums.
Comparing these ranks gives the exact sign. The GPU XORs eight
two-bit decisions and check bits into an occupied 32-bit word.
Copy out the live words, undo in reverse row order and compare each
returned word to the generated owner. CPU workers independently add
signed 128-bit sums. All 44,079,841,280 signs matched and all
5,509,980,160 words returned exactly across 16 batches. The same
physical memory was reused. This is 22,039,920,640 cumulative bytes.
The owner is reproducible and host snapshots are retained during the
test. This establishes a reversible read on this allocation.

The [public controls](neo-infinity-device-175-fixture3.json) separately
caught a disabled path, one incorrect code with perfect return, and a
one-word restoration failure with correct live answers. The initial
single-heap preflight stopped before dispatch. On identical fixtures
placing ranks in VRAM changed elapsed time from 13.79 to 3.75 s.
Nouveau logged the previously observed PRIVRING discovery read at
0x122124. No device loss, OOM, swap or thermal stop was observed.

The full audit used six CPU workers, 312.19 CPU seconds in 78.38 s.
GPU timestamps covered 13.90 s of dispatch and 20.92 s of copies and
barriers. The phases did not saturate every resource simultaneously.
Device allocations 1,384,213,504 bytes, minimum reported GPU budget
remaining 547,225,600 bytes. Host-mapped allocations 2,761,708,544
bytes, retained CPU census 16,529,940,480 bytes, service peak
16,585,146,368 bytes, minimum system available 13,698,392,064 bytes.
These accounting domains can overlap. Peak sampled CPU/GPU 55.625/51°C.
The three device transfers per row plus rank uploads total
66,227,257,344 bytes. The oracle allowed a single optimal constant
answer per direction across 256 rows and achieved 62.52%.

[Independent counting](neo-infinity-device-175-compact.json) reproduced
all 2,048 scores and 2,304 tie counts without enumerating the full cube.
Colour the two sets of 6,561 partial sums by half. The doubled credit
for a cross-colour pair is 1 + sign(Δtruth)sign(Δforecast). Sweep by
truth, querying equal groups before insertion. A Fenwick tree counts
smaller and larger opposite-colour forecasts. Exclude the center and
halve by reflection. This takes O(3⁸ log 3⁸) work per score. The local
single-process replay took 37.65 s with 131,024 KiB peak RSS, on a
different CPU and without materializing device answers.

## Pause and resume

The compact controls close any inference advantage claim for this
family. The 32 scenes are spent. Increasing question count cannot
resolve the gap. On resume isolate single-view discrimination and
address loss before another handoff. Require a frozen independently
aligned comparator, raw and matched compact controls, and a separate
test of the cost of acquiring the second view. No declining fresh-work,
general latent communication or unbounded inference claim follows.

Offline verification from Neo3000 with Git history and NumPy

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
F=tools/qwen35-small-probe/qtape/holo/conjunction
python3 -B "$F/test_operate.py"
python3 -B "$F/test_score.py"
python3 -B "$F/test_replication.py"
python3 -B "$F/score.py"
python3 -B "$F/frames.py"
python3 -B "$F/replicate.py" analyse
python3 -B "$F/accelerator/panel.py" analyse
python3 -B "$F/accelerator/compact.py"
~~~

For the extra host replay, compile the sanitizer binary as in
[CERTIFIED.md](CERTIFIED.md#offline-replay) and run
`python3 -B "$F/accelerator/wire_replay.py" "$TMPDIR/interactive"`.
