# NEO ∞ · When a reused address can safely return a new answer

15 December 2026 MST · CatCAS · V16.0 plus OP166 · neo-infinity-166-20261215

**The blind safety and work tests passed.** The guest returned all 128 loans
and admitted zero wrong ordinary reads under the declared noise bound.
Reusing an address saved 2,512 of 6,066 Qwen positions compared with
recomputing the same addresses. On 996 hits the reply changed. A clean
table also supports this optimization. A conventional cache beat the
candidate on the same recorded inputs after opening.

[Plan](../tools/qwen35-small-probe/qtape/holo/certified/PLAN.md) ·
[Conditional proof](../tools/qwen35-small-probe/qtape/holo/certified/PROOF.md) ·
[Sealed trial score](neo-infinity-166-20261215-results.json) ·
[Later controls](neo-infinity-166-20261215-compact.json) ·
[Offline replay](#offline-replay)

## What kept the first read honest

[OP165](CHAIN165.md) failed when an early cue reached a middle row.
OP166 tests the remedy on 32 fresh synthetic scenes with eight paths
and 32 continuous keys each. At each hop the nearest normalized Q13 J
key proposes a row. The guest admits it only if the corresponding camera
key is the **only** one within 1,655 units of the Q14 image. The first
refusal zeros the reply and stops that lane. All refusals count as misses.

The [radius proof](../tools/qwen35-small-probe/qtape/holo/chain165/GUARD.md)
assumes unit images with additive perturbation of norm at most 0.10
before normalization. The true key is inside the radius, so a unique
match certifies the proposed row. The guard has no intended address.
After the first hop its input comes directly from the previous reply.

* **8,276 ordinary admissions, zero wrong.** These are repeated reads in
  two arms and a storage permutation across 32 independent scenes. With
  reuse enabled there were 3,762 admissions, 38 disagreements with J
  and 40 subsequent inactive slots. Base paths completed at 248/256
  (96.88%, scene interval 94.53–98.83%). Each of the next three tables
  also completed 248. The disabled table completed 250.
* **192/192 targeted refusals.** At each hop, 32 overlapping neighborhoods
  and 32 empty ones stopped on schedule with the right prefix.
* **32/32 false sources passed outside the bound.** Each supplied the
  exact observed image of a different enrolled key. The genuine twins
  passed too. All subsequent results agreed. The observation cannot
  identify which source produced it.

## Did the right change propagate?

The [guest](../tools/qwen35-small-probe/qtape/holo/certified/certified.c)
installs five tables in succession on the same occupied cells. It
composes programmed rotations and reflections along a three-hop path.
After each installation it checks the requested values and physical
digest. The comparison below holds the initial observations fixed.
Counts include every path, including refusals. A joint win requires the
frozen receiver to prefer the right image in **both** worlds.

| Adjacent worlds | Replies changed at hops 1 / 2 / 3 | Single wins | Joint wins | 95% interval | Linear joint | Raw joint |
|---|---|---|---:|---:|---:|---:|
| Exchange middle destinations | 0 / 250 / 250 | 230, 229 | 209/256 | 75.39–87.50% | 198 | 256 |
| Replace final images | 0 / 0 / 248 | 236, 237 | 225/256 | 83.98–91.41% | 189 | 256 |
| Reverse the two actions | 0 / 0 / 248 | 244, 239 | 235/256 | 88.28–94.92% | 196 | 256 |

The original and permuted base presentations gave identical replies
and predictions. Disabling the middle mapping reduced base single wins
to 124/256 against the exchanged alternative. The constant gave 128.
The raw solver restricted to F, G, H, FG, FH or GH gave 128, 135, 135,
122, 128 or 135 base single wins. The complete raw solver got every
joint choice right. The learned receiver left performance on the table.

The two primary contrasts were middle and action order. Relative to
the 50% hurdle, the scene counts above / below / tied were 28 / 0 / 4
and 32 / 0 / 0. One-sided exact sign probabilities were 3.73×10⁻⁹ and
2.33×10⁻¹⁰ with ties omitted, against .025 each. The observed joint rate
had to reach 75%, with lower interval end above 50%. The intervals use
50,000 whole-scene bootstrap samples with seed 166016. A win needs a
margin over 10⁻¹⁰. Single decisions alone give half credit to a tie.
The late edit, linear readout and raw comparisons are descriptive.

## What work disappeared

The same deterministic encoder and dictionary serve one loan. Each of
24 slots keeps an exact 16-word Q24 input and one admitted row index.
A changed input invalidates its slot. A hit still checks the radius,
reads the current value and recomputes the action. Replaying the last
reply would have been wrong 996 times. Of those changes 248 occurred
when the actions reversed and the stored image data stayed fixed.

| Table just installed | Fresh queries | Reuse queries | Endpoint calls per arm | Cumulative fresh | Cumulative reuse | Saved |
|---|---:|---:|---:|---:|---:|---:|
| Base | 760 | 760 | 248 | 2,032 | 2,032 | 0.00% |
| Exchange | 760 | 256 | 248 | 3,040 | 2,536 | 16.58% |
| New images | 760 | 8 | 248 | 4,048 | 2,792 | 31.03% |
| New order | 760 | 8 | 248 | 5,056 | 3,048 | 39.72% |
| Original with G disabled | 760 | 256 | 250 | 6,066 | 3,554 | 41.41% |

Both arms pay for 1,024 enrollments in this comparison. The final
paired 95% interval for the saving is 41.20–41.59%. All 61,440 matched
reply words, choices, statuses and both sets of predictions agreed.
The savings measure four-block model positions only. The experiment
did not measure a wall-clock, energy or total-compute improvement.

**Realignment after opening.** The [compact replay](../tools/qwen35-small-probe/qtape/holo/certified/compact.py)
uses a single least-recently-used list across the eight lanes. It can
retain a proposed row even after refusal because it rechecks the unique
neighborhood every time. It charges the recorded encoder for every miss.
With 24 entries its five query counts were 760, 6, 0, 0 and 32.
It would use **3,064** positions including enrollment and endpoints,
490 fewer than OP166, with identical replies, statuses and choices.
This is an offline count with recorded model outputs. Neither the
candidate nor the control needs access to future tables to implement
its policy.

Using only the Q14 uniqueness test as a router solved all 1,280
ordinary three-hop paths across the five tables in replay with zero
wrong admissions. All 1,024 enabled endpoints matched the exact target
words. This comparison ends at the camera image. It supplies no extra
frozen predictions. The synthetic family is too easy to establish a
need for neural routing. Retire it as a test of resource superiority.
On this architecture even perfect address reuse still requires a
terminal call for every completed path. The next useful test is
independent model continuation from J, with fresh external evidence
and explicit observation and compact bypasses.

## Custody, return and cost

The [live controller](../tools/qwen35-small-probe/qtape/holo/certified/run166.py)
ran four Qwen3.5-0.8B blocks with BF16 HOLO weights and a continuous
camera on CPU. No tokenizer, token IDs, server, GPU or receiver updates.
The first arm alternated by scene. The schedule also presented
a permuted base and a separate stress loan. The controller saw numerical
operands. A separate mixer shuffled 3,072 terminal J vectors and one
zero. The [43,952-entry predictor](../tools/qwen35-small-probe/qtape/holo/certified/predict.py)
had no access to the draw, original order, taps, model or live trace.
One custodian controlled the procedural blind. Git records the order.
Independent custody and remote execution attestation remain open.

| Check | Observation |
|---|---|
| Firmware | AGS `46728c4ff32d2736611d71b59f57926fb26c7c10` plus the NEO leaves |
| Integrity | Two identical builds, four registries checked, same 4,096-step OP60 trace |
| Physical returns | 16 independently masked owners, eight loans each, 384 table installations |
| QEMU boots | 11 first public attempt, 14 commissioning, 26 live including compatibility |
| Active bytes / tape / reserved snapshot | 8,192 / 16,384 / 16,384 |
| Static leaf data | 6,720 plus 1,024 witness bytes and 1,560 cache bytes = 9,304 bytes |
| Compiled epoch / outer stack frames | 1,120 / 144 bytes excluding callees |
| Serial input / output excluding fixtures | 3,222,272 / 619,392 bytes |
| Qwen positions physically executed | 2,048 enrollments + 6,424 queries + 2,796 endpoints + 8 references = 11,276 |
| HOLO transfer / saved NPZ archives | 1,537,627,008 / 12,077,694 bytes |
| Live CPU and 128 MiB TCG group | 623.22 s elapsed, 1,784,672,256 bytes peak |
| Commission / mix / prediction | 3.66 / 0.13 / 0.79 s elapsed, peaks 91,652,096 / 23,662,592 / 37,711,872 bytes |

The [first public controller](../tools/qwen35-small-probe/qtape/holo/certified/PREFLIGHT.md)
expected 14 masks for 15 exchanges. It stopped before the private draw.
The repaired [commission](neo-infinity-166-20261215-commission.json)
checked normal completion, a changed value before commit, cancellation
after one reply and an injected bit flip reversed after detection.
The guest reported errors 0, 11, 2 and 8 respectively and returned the
owner each time. Power loss during a write remains outside the proof.

[Independent replay](../tools/qwen35-small-probe/qtape/holo/certified/checkwire.py)
reproduced 147,456 words and the owner and serial digests. The guest
checked SHA-256 before masking was removed. The sanitized host replay
compared the full tape and guards byte for byte and verified that
static state was cleared. The worker retained classical operands for
audit. Process exit closed contexts and allocators. No attempt was
made to restore overwritten messages, the heap or neural state.
The four sealed groups recorded zero swap or memory pressure events
under a 6 GiB high watermark and 8 GiB cap.

The live run shared the main enrollment across both arms and the
presentation control. Its other 1,024 enrollments used stress keys.
Only after execution were 11,268 non-reference positions reduced to
2,727 distinct recorded inputs. Two integer J computations agreed
exactly. Maximum error against dense projection was 4.00×10⁻⁸. Both
heads were order invariant and differed from independent prediction
by at most 2.23×10⁻¹⁶.

A clean table needs 6,144 bytes for full keys and values plus 2,584
for the same checks and cache. The raw camera solver used a 3,256-byte
packed representation. These figures exclude temporary workspace and
expanded Python arrays. A memory win and an unbounded recurrence remain
unproved.

## Offline replay

From Neo3000 with Git history and NumPy 2.3.5, without CatCAS or weights.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
G=tools/qwen35-small-probe/qtape/holo/certified
python3 -B "$G/seal166.py"
python3 -B "$G/checkwire.py"
python3 -B "$G/judge.py"
python3 -B "$G/compact.py"
~~~

With KB pointing to the pinned AGS knowability_bridge and TMPDIR to
managed disk scratch, replay the exact C implementation locally.

~~~sh
gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie -fno-omit-frame-pointer \
    -fsanitize=address,undefined -fno-sanitize-recover=all \
    -I "$KB/v11_modular_core" "$G/check.c" -o "$TMPDIR/interactive" -lcrypto
python3 -B "$G/host_test.py" "$TMPDIR/interactive"
python3 -B "$G/checkwire.py" "$TMPDIR/interactive"
python3 -B "$G/checks.py" "$TMPDIR/interactive" -v
python3 -B "$G/judge.py" "$TMPDIR/interactive"
~~~

[Draw commitment](neo-infinity-166-20261215-design.json) `4317c65` ·
[Live evidence](neo-infinity-166-20261215-chain.json) and
[predictions](neo-infinity-166-20261215-decode.json) sealed in `465c2e2` ·
[Opening](neo-infinity-166-20261215-opening.json) and verdict `9dc835d`.
The live controller was frozen in `468c913`, decoder in `7e32016` and
scorer in `240f350`. All 32 scenes are spent.
