# Adaptive inference on four linked items

`neo-adaptive` is an opt-in Linux CPU experiment. It uses Neo's hybrid cache
with synthetic contents. It never opens a model, starts a server, or changes
the stable runtime. It checks a precise question. Can a reader identify two
hidden permutations by asking five questions, then handle later edits after
the process that read the source has exited?

## Run offline

Use Python 3.11 or later and the [CPU build prerequisites](README.md#offline-checks).
Use the assigned checkout and a disk-backed compiler temporary directory.
Build one translation unit at a time.

```sh
cmake -S tools/qwen35-small-probe -B build/qwen35-small-cpu -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG" \
  -DCMAKE_C_FLAGS_RELEASE="-O2 -DNDEBUG"
cmake --build build/qwen35-small-cpu --target neo-adaptive -j 1
python3 -IB scripts/check_adaptive_inference.py
(ulimit -v 196608 && python3 -IB scripts/test_adaptive_inference.py)
```

The checker limits each process to 192 MiB of virtual address space or the
existing lower limit. Before starting each child it requires an 8 GiB host
reserve plus the budget and checks the same Linux pressure thresholds as
the small-model launcher. The children run sequentially. The limit does
not cover compilation or other applications.

## Try a single history

Use digits 0 through 3 for items WXYZ, vaults JKLM and labels ABCD.
Supply F (item to vault) followed by G (vault to label). Each half must
be a permutation. The identity case produces `11201`.

```sh
(
  ulimit -v 196608 || exit 1
  bin=build/qwen35-small-cpu/neo-adaptive
  printf '01230123\n' | "$bin" capture
  printf '11201\n' | "$bin" project
)
```

Each invocation accepts 1 through 576 lines. Only pass the five digits of
`rows[i].code` to the second process. The checker shuffles these codes
independently. The control named `disabled` stays with the grader.
`base` gives the four current answers in item order. Each entry of
`edits` gives the new code and answers after exchanging the values of G at
JK, JL, JM, KL, KM or LM respectively. Feed any new code to `project`
again to continue. Each nine-digit segment of `orbit` contains the next
five-digit code followed by its four answers.

## How the reader works

An observation asks for G at a temporarily exchanged F address. Each
observation starts from the same original tables. The first three ask W
under JK, X under JL and Y under JM. Only the equality pattern of their
replies determines the last two exchanges, both queried at Z.

| First three replies | Fourth | Fifth |
| --- | --- | --- |
| First two equal, third different | JM | KM |
| First and third equal, second different | JL | KL |
| Last two equal, first different | JK | KL |
| All equal or all different | JK | JL |

For any permutation G of two-bit words, the four outputs XOR to zero.
Consequently `G(d) XOR G(d XOR v) XOR G(0) = G(v)` for every d and v.
The native reader uses the low two bits d of an occupied synthetic K byte.
It toggles them by the exchanged address v, reads the changed byte, and
repeats the toggle to undo it. The comparison with the starting byte is
only a check. The inverse recomputes v from F.

The five replies contain ten bits of information. The wire uses five ASCII
digits. In the second process the low ten bits of two dedicated K bytes
hold the replies. A third byte is the loan. The decoder tries 24 F
permutations and reconstructs G from equality and injectivity. It rejects
a missing or ambiguous solution. A public edit decodes the current bytes,
exchanges two entries, and writes a fresh transcript in place. Transient
decoded maps and verification records are ordinary classical data.

The continuous test visits all 24 assignments of G without a reset. It
applies the adjacent exchanges LM, KL, JK, LM, JK, KL, LM, JK three times.
The checker compares every step to two permutation ranks packed into
one integer. The inverse of a failed walk uses the public edits backwards.
The test injects failures after the loan changes and after the fifth edit.
It checks the host buffers by SHA-256, the occupied row, backend identities
and final sequence closure. It makes no claim about allocator rollback.
A valid code substituted for another valid code is undetectable without
separate integrity information.

## Evidence and limits

The checker uses Neo's CAT_CHAT-style bounded section compiler on the
pinned 0115 panel. The adaptive rule implements the question-selection
idea from AGS Compass and Wave 33 (`b5db94808`, `7809a4187`). It is a new
finite rule. The circular-order control specializes Eigen Buddy's
`core/phase.py` (`b54bbd2ca`) to four unit directions using integer
arithmetic. No trained AGS weights enter the experiment.

Four four-way observations have at most 256 outcomes. Five can distinguish
all 576 histories. The exhaustive fixed-schedule comparison covers all
24 possible single-exchange questions taken five at a time. Repetition
and reordering cannot make a fixed schedule more informative. This bound
applies only to this observation interface.

A direct reader can use exactly the same policy. Each relay observation
uses two logical F reads, three G reads and two loan writes, plus loan
reads and verification. Direct composition needs one F and one G read.
A classical permutation rank also fits in ten bits. There is no measured
model-memory or compute advantage. See the [checkpoint](../../lab/CHECKPOINT.md#adaptive-inference-on-four-linked-items)
for the measured scope.
