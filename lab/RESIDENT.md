# CAT_CHAT · Can the result of one Qwen read control the next?

16 December 2026 Arizona · CatCAS · Qwen3.5-0.8B BF16 · V16 standard + OP187

[Original goal](CAT_CHAT.md) · [Frozen plan](../tools/qwen35-small-probe/qtape/holo/resident/PLAN.md)
· [Controller](../tools/qwen35-small-probe/qtape/holo/resident/resident.py)
· [Guest](../tools/qwen35-small-probe/qtape/holo/resident/guest.c)
· [Commission](neo-resident-187-commission.json) · [Pilot](neo-resident-187-pilot.json)

**63/64 complete paths. All six predeclared checks passed.** Erasing the
initial observation reduced first-read accuracy from 64 to 32. Zeroing
the returned calibration vector reduced second-read accuracy from 63 to
35. A direct solver using two cue signs got all 64 paths right. Zero
whole Qwen passes saved.

| Condition | First port | Second port | Final polarity | All three |
|---|---:|---:|---:|---:|
| V16 live | 64 | 63 | 64 | 63 |
| Same algorithm in ordinary memory | 64 | 63 | 64 | 63 |
| Negate the message | 64 | 0 | 32 | 0 |
| Replace the message with zero | 64 | 35 | 48 | 33 |
| Erase the cue before the common probe | 32 | 32 | 48 | 16 |
| Reverse both first measurements | 64 | 0 | 32 | 0 |
| Restore the normal route on another owner | 64 | 63 | 64 | 63 |

Every row is scored against the same original 64 targets. For the two
reversal controls low original accuracy is expected. The two interventions
produced identical subsequent hidden hashes and scores. Both reversed
the second read in 63 cases. The final answer flipped correctly in every
one of the 32 cases with different final values and stayed fixed in the
32 cases with equal values. The live, ordinary and restored runs gave
the same complete transcript SHA-256
`8c51eb05d4f27acdc4c84f5238d7a8b94a56a5a786958108198315b6f3277e7b`.
The reset also shortens the input by one position, so it tests dependence
on the prefix as a whole. It cannot isolate a specific recurrent layer.

**The missed decision matters.** In zero-based case 11 both cue signs
were negative. The first port correctly selected −1 from (−1, +1).
The calibration coordinates ranged from −0.827 to −0.730. Composing
with that measurement made all 32 positive. The second score was
−0.340685, selecting port 0 instead of 1. Both final values were +1.
Answer-only scoring would have hidden the error. This localizes it to
the re-entry and readout path without identifying which component caused it.

**Post hoc falsification.** All 2,048 calibration signs were correct.
Keep the first predicted route, use only the first calibration sign and
apply the direct rule below. This solves 64/64 complete paths, including
case 11. There is causal dependence on the returned signal in this
implementation. The data do not require rich vector reasoning or a
neural second decision.

The full service took 525.35 s. Of 1,984 model positions, 256 were for
calibration, 256 for the primary path and 1,472 for controls. Live took
68.59 s and ordinary 36.58 s in one fixed order. This includes QEMU and
verification on the live path and is not a speed estimate. Peak charged
memory was 1,713,487,872 bytes with zero swap and no OOM. All 384 episode
returns passed across six different masked owners. Replay reconstructed
1,152 intermediate tape digests and all six boot returns. One public
factorial cannot establish accuracy on new task structures.

## Where computation happens

This is an opt-in diagnostic at checkpoint 2. The
[prior worker](../tools/qwen35-small-probe/qtape/holo/guarded/worker_build.py#L72)
already supports successive continuous inputs. The new part is the return
path from a model-derived measurement through an occupied V16 bank and back
into the same live sequence before selecting another measurement.

~~~text
CPU     cue → Qwen → common probe → Qwen → 33 linear outputs
V16     sign of first output selects one of two polarity measurements
        apply its sign to the other 32 outputs on occupied tape
CPU     lift returned vector → same Qwen → one linear output
V16     sign selects one of two other measurements → return value and restore bank
CPU     lift last value → same Qwen → one linear output → structured answer
~~~

| CAT_CHAT component | What this pilot implements | Remaining gap |
|---|---|---|
| Residency | One HOLO-loaded process, 24 blocks per input, four positions per normal episode | No cross-episode memory, restart or long conversation |
| Feedback | The guest returns a continuous function of the first model readout and new evidence to the next position | No unconstrained deliberation |
| Relational memory | Two alternative readings for each of two questions and a task-local 32D message, on one bank | No demonstration of a shared J coordinate system, durable knowledge or open-ended hypotheses |
| Selection | Two addresses follow signs of trained projections of Qwen state | The designer supplies questions, schedule, operators and stopping rule |
| Catalytic execution | Guest reads and changes 38 occupied words across two decisions | Transformer layers execute on the CPU. Both ordinary state and a clean owner snapshot exist |
| Translation | A mechanical adapter emits two integer port IDs and a signed answer at the boundary | No free-form speech, external command execution or general semantic decoder |
| Qualification | Public complete factorial, interventions, exact clean twin, direct and dummy controls | No blind generalization, model necessity or resource advantage |

The three centered ridge fits use binary64 coefficients and teacher-forced
inputs. Their total is 35 × 1,025 × 8 = 287,000 bytes. The controller
narrows each prediction to binary32 before the next operation. The first
head estimates a route score and 32 noisy copies of a calibration sign.
Sign-bit XOR preserves every magnitude bit, including signed zero. That
does not guarantee that a fitted prediction is correct. J here is a local
variable. The [earlier shared J-space receiver](CAL183.md) is unchanged
and out of this path.

## Strongest counterexample

Write the initial signs as r and p. Let U and V be pairs of later signs.
Index negative by 0 and positive by 1. The complete reference is

~~~text
a = index(r)
b = index(p × U[a])
answer = V[b]
~~~

A direct solver can recover r and p from the first two cue components
because the noise magnitude is below one. It keeps two bits, makes the
same two indexed reads and solves all 64 cases with zero transformer calls.
A [trivial replacement worker](../tools/qwen35-small-probe/qtape/holo/resident/test_resident.py)
also passes using the same fitting procedure. Never credit a neural or
clean-memory advantage for this family.

As a post-design check, give a decoder all four later signs. Constrain the
encoder to summarize only the initial pair before those signs are known.
Enumerate every assignment of the four possible prefixes to m states. For
each state and suffix take the majority final sign. This is optimal under
uniform scoring because the choices are independent. The maxima for
m = 1, 2, 3, 4 are **48, 56, 60, 64** of 64. Even an exact final-only
solution requires distinguishing the four prefixes in this restricted
game. This bound excludes nuisance IDs, episode order and side channels.
It gives no lower bound on general neural reasoning.

## Verification and cost

The local builder first requires a byte-identical standard V16 guest.
The [manifest](../tools/qwen35-small-probe/qtape/holo/resident/manifest.json)
pins the release, unmodified ELF, extension and source. CatCAS ran
single-vCPU QEMU TCG with 128 MiB guest memory, no network or display,
at reduced CPU and I/O priority. An unprivileged service enforced a
6 GiB high watermark, 8 GiB hard limit, zero swap and a 1,100-second
deadline. Commissioning checked the registry, four ordinary episodes
and a deliberately aborted write. The fault is explicitly signaled
by the guest. It tests rollback after an error, not spontaneous fault
detection.

The 152-byte bank has a 152-byte clean owner copy plus a 152-byte mask,
stack, V16 runtime and host verification buffers. Each guest episode
returns to its masked owner. Each boot removes the mask and checks the
complete 16 KiB tape against its pre-boot digest. These are hash checks
under the guest and controller trust assumptions. The host sees all
operands and computes expected transitions independently for verification.
Changing the first measurement and negating the message are algebraically
equivalent in this design. Their equivalence checks implementation fidelity.

From the NEO root run the offline checks with Python and NumPy.

~~~sh
study=tools/qwen35-small-probe/qtape/holo/resident
OPENBLAS_NUM_THREADS=1 python3 -B -W error "$study/test_resident.py"
python3 -B -W error "$study/audit.py"
~~~

The [auditor](../tools/qwen35-small-probe/qtape/holo/resident/audit.py)
reconstructs the tape in bytes, checks the three intermediate hashes
per episode, verifies the action decisions, and independently scores
the factorial. It cannot recompute hidden states or refit weights from
hashes. Neural replay requires the original artifacts and hardware. The
controller records hidden hashes at each boundary. They do not bind every
internal attention and recurrent byte.

The AGS shared-review lead `94341c74f63e2d710507` on
`opencode-go/deepseek-v4.1-flash` reviewed the mechanism before contact
and the frozen design afterward with zero helpers. No case outcomes were
used to change the protocol.
