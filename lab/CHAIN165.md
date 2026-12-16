# NEO ∞ · Three reads through Qwen on a single V16 loan

15 December 2026 MST · CatCAS · OP165 · neo-infinity-165-20261215

**The registered chain failed.** All 192 loans returned the owner’s
bytes, and the independent solver matched all 73,728 returned words.
One initial observation reached a row that was supposed to be used
only at the second hop. Altering that row changed the first reply.
This violates the sealed check that both arms share an identical
prefix. The failed trial remains closed.

[Rejection](neo-infinity-165-20261215-rejection.json) ·
[All diagnostics](neo-infinity-165-20261215-diagnostic.json) ·
[Exact return and finite-state bound](../tools/qwen35-small-probe/qtape/holo/chain165/BOUND.md) ·
[Replay](#offline-replay)

## One query that breaks the claim

In scene 11, lane 0, with zero-based indices, the intended rows were
0 → 8 → 16. The first cue selected row 12 in both worlds. It is a
middle row. Its new contents changed the first reply. The observed
paths were **12 → 20 → 25** and **12 → 21 → 1**. Squared distances
to 12 and 0 in normalized floating J were 0.096824 and 0.103142.
The corresponding Q13 sums were 6,496,707 and 6,920,963. Both
selected 12. The table faithfully returned the wrong binding.

The [original scorer](../tools/qwen35-small-probe/qtape/holo/chain165/evaluate.py)
stopped at the assertion on pre-intervention replies. The
[separate analysis](../tools/qwen35-small-probe/qtape/holo/chain165/diagnostic.py)
keeps all 256 paths. Everything below that depends on the opening is
descriptive. No second draw, refit, model retry or revised pass rule.

## Post-opening measurements

| Measurement | Count | Rate | Scene bootstrap 95% interval |
|---|---:|---:|---:|
| All three intended routes using J | 247/256 | 96.48% | 93.36–98.83% |
| All three using a hidden-state sign projection | 254/256 | 99.22% | 98.05–100% |
| Both answers correct when the middle link changed | 225/256 | 87.89% | 81.25–93.36% |
| Both answers correct when action order changed | 231/256 | 90.23% | 85.94–94.14% |

J lost three paths for the first time on each successive hop.
All nine first errors were already present before Q13 key rounding.
The sign projection gained 2.73 percentage points, with paired interval
0.39–5.08 points. It still lost two paths. It used 64 bytes per key
and a separate fixed 1,024×32 array of signs. This study evaluated
it on the base graph only. The J receiver was unchanged in both cases.

The residual head scored 238 and 242 single wins in the two middle
worlds, and 244 and 241 in the order worlds. The corresponding joint
scene sign tests give 1.49×10⁻⁸ and 2.33×10⁻¹⁰. The linear head
scored 202 and 191 joint wins. Disabling G reduced the residual
single score to 126/256. A constant output gave 128. Physical row
reordering changed no returned vector or decision. Reversing the
actions left all intermediate images unchanged and changed 255
of the 256 terminal images.

A raw nearest-camera table with explicit action composition got
**256/256 joint wins in both tests**. Keeping F, G or H alone gave
130, 127 or 127 base wins. Removing F, G or H gave 127, 130 or 132.
Those controls replace the missing records with identity operations.
The network has no demonstrated advantage on this family.

## What crossed the boundary

[OP164](NATURAL.md) let a fresh observation select one saved J vector.
Here a guest reply becomes the input to a new Qwen calculation while
the same tape stays on loan. At no point in the primary loop does
the guest send the host a selected index or a next-step instruction.
The intermediary is an explicit 16-coordinate Q24 camera image. This
is a materialized numerical interface. A cross-model latent handoff
remains a separate experiment.

~~~text
A observation → frozen Qwen → Q13 key → guest read 1
  B camera   → frozen Qwen → Q13 key → guest read 2
  C camera   → frozen Qwen → Q13 key → guest read 3 and apply actions
  D image    → frozen Qwen → 32D J   → anonymous frozen receiver
~~~

The [CatCAS controller](../tools/qwen35-small-probe/qtape/holo/chain165/chain.py)
evaluates four Qwen3.5-0.8B blocks on CPU with BF16 HOLO weights,
one fresh position per call. The camera maps a 4×4 image to 1,024
continuous inputs. There are no token IDs, tokenizer, prompt, sampling,
server or GPU. A fixed integer projection produces J. The guest uses
nearest Q13 keys over all 32 rows regardless of hop. It receives the
current eight queries together. Each lane sees only its own history.
The host supplies the table and schedules calls. It retains the source
operands and evidence. No ordinary host lookup selects an intermediate.

The [V16 guest](../tools/qwen35-small-probe/qtape/holo/chain165/chain.c)
has the unmodified OP164 primitives and an additional registered leaf.
It stores the next camera image and an explicit action in each record.
The actions are predetermined pixel permutations. The guest composes
them while walking and applies the product once at the endpoint.
Qwen computes the numerical observations and addresses. It did not
learn the graph, the order of operations or pixel transformations.

## Blind comparisons

The [plan](../tools/qwen35-small-probe/qtape/holo/chain165/PLAN.md)
uses 32 independent scenes of synthetic two-stroke images. Each scene
contains eight disjoint paths plus eight distractor rows. All three
query images have independent noise of magnitude 0.10 before
normalization. The same initial cues are used in all six worlds.

* The middle intervention exchanges the destinations of adjacent
  path pairs in G, leaving the actions unchanged.
* The order intervention exchanges the first two operations, a
  quarter turn and a reflection. The endpoint remains identical.
* Presentation reorders physical storage. Another world replaces
  the J key by a fixed sign projection of the hidden state at equal
  key width. The last sends all middle destinations to a distractor.

The question in each primary test is whether the receiver's answer
follows the intervention. The two alternative images are available
only for local scoring. The controller could infer structure from its
operands. The [predictor](../tools/qwen35-small-probe/qtape/holo/chain165/receive.py)
receives 1,536 shuffled final J rows plus a zero control. Its weights
are frozen. It has no read access to the draw, trace, model or original
order. The local key commitment precedes contact. The opening follows
the prediction and scorer seal. One custodian controls both sides.
Git ordering documents the procedure and cannot establish independent
custody or attest remote execution.

A joint win needs two strictly positive target-minus-foil margins
over 1e-10. The paired interval resamples whole scenes 50,000 times
with seed 165016. Sign tests compare the per-scene fraction of joint
wins to a 50% performance hurdle, ignoring ties. The two tests each
have a .025 threshold. Single-decision accuracies give half credit
for ties. All comparisons reuse the same 32 scenes.

## Cost and replay evidence

The independent clean solver used the recorded Qwen queries and the
requested table. It reconstructed the physical XOR state directly,
checked every serial transcript and compared its computations with a
host sanitizer replay. Two negative tests ran on CatCAS before the draw.
One altered a logical value before the commitment. The new readback
check caught it before the first query. One interrupted the guest after
the first response. Both returned the original bytes and refused
completion. The standard V16, OP164 and OP165 images agreed on the
4,096-step OP60 trace. Two OP165 builds were byte-identical.

| Resource | Recorded cost |
|---|---:|
| Scientific loans and owners | 192 loans on 16 incoming tapes, 12 loans per boot |
| QEMU boots | 11 commissioning and 24 chain, including compatibility checks |
| Active loan / whole tape / reserved snapshot | 8,192 / 16,384 / 16,384 bytes |
| Static guest state including all key and owner data | 6,720 bytes |
| Compiled play / outer operation stack frames | 1,040 / 128 bytes, excluding callees |
| Serial loan input / output excluding owner fixtures | 1,837,056 / 308,160 bytes |
| Qwen positions | 1,024 enrollments, 6,144 path positions, 8 reference checks |
| Chain process group | 451.81 s, 1,762,856,960 bytes peak |
| Frozen prediction | 0.42 s, 28,954,624 bytes peak |
| Stored numerical audit archives | 10,100,002 bytes |

The 128 MiB TCG guest shared a cgroup with the CPU worker. The HOLO
archive supplied 1,537,627,008 bytes. The chain retained classical
observations and hidden outputs for audit. All four process groups
recorded zero swap, memory pressure events and OOMs. The two independent
J computations agreed bit for bit, with maximum error 4.02×10⁻⁸
against dense projection. Both heads were invariant under prediction
order reversal. The independent forward check differed by at most
1.67×10⁻¹⁶. Processes exited after sealing their evidence.

The clean comparison with full keys and records uses 6,144 bytes.
The raw camera control exactly round-trips every tested table in
3,256 bytes. It needs 3,200 bytes for 1,024 signed 25-bit coordinates,
8 bytes for 32 two-bit action selectors and 48 bytes for the three
pixel maps. That is packed data size. The Python oracle expands it
and uses temporary workspace. No timing or peak-memory win follows.

The [static path control](neo-infinity-165-20261215-bounds.json)
reproduced all 1,536 endpoints given the recorded first routes and
observed transitions. Each fixed table has at most 256 combinations
of row and orientation per lane. Even an arbitrarily long deterministic
walk on this graph must loop. Of 7,168 challenge calls, 2,415 input
images were distinct across the entire archive. Deduplication happened
after model exit. Repeated inputs and static walking cannot establish
growing useful inference or decreasing fresh work.

## Offline replay

Use Python and NumPy 2.3.5 in this checkout with Git history. These
commands need no remote service, model or VM. The replay requires the
original scorer to stop on exactly the archived assertion.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
J=tools/qwen35-small-probe/qtape/holo/chain165
python3 -B "$J/test.py" -v
python3 -B "$J/replay.py"
~~~

For a host sanitizer replay set KB to the pinned AGS knowability_bridge
source directory and TMPDIR to a fresh managed disk allocation.

~~~sh
gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie -fno-omit-frame-pointer \
    -fsanitize=address,undefined -fno-sanitize-recover=all \
    -I "$KB/v11_modular_core" "$J/host.c" -o "$TMPDIR/host" -lcrypto
python3 -B "$J/oracle.py" "$TMPDIR/host"
python3 -B "$J/replay.py" "$TMPDIR/host"
~~~

| Record | NEO Git |
|---|---|
| Preregistration, guest and draw commitments | 0bf4e50 |
| Transport and independent oracle | 20ee196 |
| Public fault evidence and model loop | e9675a0 |
| Frozen readout and scorer | ffa87a4, 50594df |
| Prediction seal | a4bd17a |
| Opening, rejection and diagnostics | b905162 |
