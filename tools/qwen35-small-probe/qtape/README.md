# Reciprocal memory on CatCAS

## Frozen experiment · 2026-12-14 Arizona

`neo-qwen35-08b-v10-loan-2026-12-14` asks whether two useful modules can
alternate on one occupied V10 tape, feed a second boot from the actual
first vote, and retain the original token IDs and four-option decisions.
NEO baseline `ea45bd3`. The [roadmap](../../../lab/CATCAS_KERNEL.md)
sets the limits of this claim. This lane leaves Agents-A1, the Vulkan
startup problem, and previous scientific IDs alone.

The intervention replaces both modules' temporary reductions with sums
of differences on the other module's active data. Compare the tokenizer
against llama.cpp and the head against a direct integer dot product and
native Qwen logits on the same guest IDs. Run exactly one CPU process on
the pinned [0.8B pilot](../README.md), six threads, F16 KV, 256 positions,
fresh context contents each query. No practice, answer-key injection,
training, sampling, server, device offload or automatic retry.

- In F, ask E through H about the table `KLJM`. In G, the same four
  positions use the guest's actual J through M choices to query `BDAC`.
  The host sends two source tables and no final answer. It forwards the
  224-byte F record verbatim. G selects its own questions using the Q32
  bus. The host checks the resulting keys and each digest independently.
- Repeat both stages with the two halves of the rule table exchanged,
  the halves of each physical weight row exchanged, and different bus
  and tail bytes. Each layout has an independent F root. The logical
  parameters, prompt, sequence and direct rule stay fixed.
- Require 16/16 exact token arrays against native tokenization, 64/64
  signed 576-bit dot products against a Python arbitrary-precision sum,
  16/16 native constrained choices, 16/16 correct lookups, the correct
  composed answers and identical IDs, hidden states, scores and decisions
  across layouts. Report full-vocabulary winners and observed numerical
  differences separately. A restricted winner alone cannot establish
  full-vocabulary equivalence.
- Each query must access both owners and independently restore the
  16,000-byte work prefix under SHA-256 after each lease. Require all
  16,384 bytes to compare directly at each of the four final returns,
  including the bus. Zero omitted-inverse acceptances, zero bad parents
  accepted, no swap or OOM, no fallback. A numerical or quality miss
  stays visible. An integrity failure aborts. Do not replay a live ID.

## Kernel interface

The [V10 import](import_v10.py) takes reviewed source regions by exact
SHA-256. The guest links its own Multiboot entry and private opcode
`0x4e454f0a`. The full AGS graph and SAT engines stay outside this image.
[Kernel services](kernel.h) provide exclusive, synchronous leases, a
dirty-word bus, UART framing and sealed handoff. There is no physical
address translation, preemption or general process isolation. The packet
is a private 64-byte binding. Its digest field holds the GGUF identity.
`NEO10BPE` and `HOLOCP10` have equal sizes and seal offsets but incompatible
semantics. A SHA-256 digest requires an independently trusted parent.

| V10 words from `0x04000000` | Contents | Use during the other module's lease |
|---|---|---|
| 0–1151 | 384 real merge triples, ordered by priority | 16 lanes × 4 scores × 18 words |
| 1152–3199 | Four BF16 output rows of width 1,024 | Interleaved sums for adjacent merge ranks |
| 3200–3327 | ASCII byte IDs | Read-only |
| 3328–3999 | Test data | Untouched guard |
| 4000–4007 | V10 bus | Parent choices and new votes, then XOR return |
| 4008–4095 | Test data | Untouched guard |

[BPE](bpe.h) handles the frozen ASCII grammar only. The host extracts
132 rules covering every split of the allowed lexemes and fills the rest
with early model merges. Replayed matching contributions remove each rank
vote after the tokenizer reads the vector of lane differences. Disabled
writes must leave one ID per input byte. [The head](head.h) evaluates
signed F32 × BF16 products in units of 2^-282 and folds the occupied table
before and after adding them. Reversing the scatter removes every addition.
Disabled writes must leave four zeros and no vote. The two modules never
regenerate their owners from a seed. The ordinary [NEO worker](qwen.cpp)
still holds the GGUF, tokenizer and context, computes all 248,320 logits,
and passes the normalized hidden vector to the guest. It releases native
reference scores only after the guest decides. It checks every native
logit for finiteness before argmax. The controller retains the input tape
for direct comparison. This is an explicit classical copy outside QEMU.

## Verification and deployment

From NEO, with the standalone CatCAS CPU build and managed disk scratch,
run the following. The build uses the existing CPU archives for Phenom II,
with no CUDA, Vulkan or server. On the trial build, the two in-progress
graph and context files were excluded by the original CPU build's
Git-object compiler launcher at `7029e64`. The committed core is unchanged
between that revision and this study.

```sh
Q=tools/qwen35-small-probe/qtape
python3 -IB "$Q/import_v10.py" "$LAB"
bash "$Q/build.sh" build/catcas-cpu "$SCRATCH"
```

The CatCAS deployment uses hashed binaries in the existing private bin
directory. The runner checks the guest, worker, model packet, runner,
`scripts/catcas_job.py`, QEMU 10.0.13 and firmware. The manifest contains
the source commit and a map from component names to relative paths and
SHA-256 hashes. It contains no private connection data. Run only via
the dedicated unprivileged systemd service on CatCAS, CPUAffinity 0–5,
Nice 10, idle I/O, no new privileges, core dumps disabled. QEMU has 128
MiB of guest RAM, one TCG CPU, serial only, no networking and no drive.
Reject below 6 GiB available before launch, stop the job below 2 GiB.
Use the existing host memory policy. Keep the time limit scoped to the job.

`run.py --preflight` takes the JSON manifest. It uses vocabulary-only
mode and synthetic scores, tests both layouts, rejects a flipped seal
payload, an independently resealed alternate parent and stale generation,
and omits each inverse once. An explicitly authorized changed parent must
change only G's first query. `--live` reruns those gates and exclusively
claims the result before model contact. The claim is consumed once. The
record is durably published through the CatCAS service. Use the offline
checker on the copied result instead of repeating a consumed study.

## Offline checks

The controller compared the full arrays, exact products and final bytes
during the run. The packet retains their digests and numerical summaries.
The offline scorer verifies the packet hash, reconstructs both transcript
chains from those digests, checks feedback and regrades the decisions.
It cannot regenerate hidden vectors from hashes. The separate C harness
compares the same guest arithmetic against arbitrary-precision integers
for 108 combinations of values, layouts and occupied memory, including
subnormal, maximum finite, cancellation and tied cases.

```sh
Q=tools/qwen35-small-probe/qtape
gcc -std=c11 -O2 -Wall -Wextra -Werror "$Q/test_head.c" -o "$SCRATCH/test-head"
python3 -IB scripts/test_qtape.py --native "$SCRATCH/test-head"
python3 -IB scripts/check_qtape.py
```
