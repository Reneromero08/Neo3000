# Dense Qwen3.5 CPU calibration

The [CatCAS vector input study](CATCAS.md) has a separate opt-in target,
emulated transducer, service and offline scorer. The normal executable
continues to require the original CPU-only profile and memory limits.
On the CatCAS fixture the first scored fork could miss a decision.
An unrelated 21-position practice fork preserved all 32 matched records
in both orders on a fresh pair. See [the four-process results](../../lab/CHECKPOINT.md#catcas-startup-and-route-order)
and the original cold failure before drawing conclusions.

This Linux target tests whether a final attention row and the recurrent state
preserve a two-step lookup. It runs once on the CPU and exits. It shares
Neo's hybrid memory implementation. It has no server or GPU backend.
The Agents-A1 experiment, evidence locks and attempt ledger stay separate.

The launcher selects one pinned BF16 text GGUF. Each profile binds the
file size, SHA-256, embedding width and effective memory limits.

| Variant | GGUF | Bytes | Width | SHA-256 |
|---|---|---:|---:|---|
| `0.8b` | [Pilot](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/blob/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-BF16.gguf) | 1,516,744,736 | 1,024 | `cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5` |
| `2b` (default) | [Reference](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/blob/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-BF16.gguf) | 3,775,709,216 | 2,048 | `dc11be2ca4519954a3e4b013ef59497b5522209987d67891851113eda89619f1` |

The executable hashes the file in 1 MiB blocks and keeps the same descriptor
for loading. Set `MODEL` to the absolute path of the 0.8B file below.

## Offline checks

From the Neo root, with CMake, Ninja, a C++17 compiler, OpenSSL development
headers, Python 3 and a systemd user manager with cgroup v2 memory accounting,
run the following. Use a disk-backed build and temporary directory.

```sh
cmake -S tools/qwen35-small-probe -B build/qwen35-small-cpu -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG" \
  -DCMAKE_C_FLAGS_RELEASE="-O2 -DNDEBUG"
cmake --build build/qwen35-small-cpu --target neo-qwen35-small -j 2
python3 -IB scripts/test_qwen35_small.py
build/qwen35-small-cpu/neo-qwen35-small --self-test
python3 -IB scripts/qwen35_small.py --variant 0.8b --guard-test
python3 -IB scripts/qwen35_small.py --variant 0.8b --check --model "$MODEL"
```

The self-test exercises tiny synthetic CPU tensors through Neo's actual
hybrid sequence operations. The guard test repeats it in a bounded transient
job. Only the final check reads the GGUF. All three leave weights unloaded.

## Resource policy

The launcher checks available RAM and memory pressure before starting a
file check or inference. It repeats those checks inside a fresh user service.
It verifies the effective limits and monitors the child every 200 ms.

- Start with at least 14 GiB available. Stop below 8 GiB, at 3% memory
  pressure for some tasks or 1% for all tasks over 10 seconds, or if an
  ancestor lacks budget for the remaining allocation.
- The pilot throttles at 2.5 GiB, requests termination at a recorded 2.75 GiB
  peak and caps the job at 3 GiB. The 2B thresholds are 5, 5.5 and 6 GiB.
  Both profiles allow zero swap. Missing counters, a limit
  hit or an OOM event invalidate the run. A sudden allocation can still
  trigger a cgroup kill between samples. These limits govern this job only.
- Allow two CPU threads, 200% CPU quota, 48 tasks, a supervisor timeout of
  870 seconds and a service timeout of 900 seconds. The launcher never
  falls back to an unrestricted process or retries a failed run.
- The kernel peak includes file cache charged to this job. Sampled maxima
  for anonymous memory and file cache can occur at different times. Cache
  already charged elsewhere can make a repeated file check look much smaller.
  Retained tensor bytes describe logical storage. The cache allocation stays
  live through all arms.

## Neural transfer from adaptive state

`neo-qwen35-08b-adaptive-2026-12-14` completed once on CPU. The
[observations](../../lab/qwen35-08b-adaptive.json) are sealed. Use the
offline scorer below for verification.
It uses the pinned 0.8B weights and the pilot guard above. The earlier
calibration and visibility runs stay closed. The opt-in launcher action
is `--adaptive lab/qwen35-08b-adaptive.json --variant 0.8b` with the
absolute path to the pinned file supplied via `--model`.

The [five-question reader](ADAPTIVE.md) borrows one byte of a real key
tensor from the synchronized example prefix. It returns the byte before
any neural forward. The prefix contains only two unrelated examples. The
ten-bit transcript lives in a host word. Each projection recovers the
two tables, presents all four rows of F to Qwen and feeds its predicted
vault to a second Qwen lookup on all four rows of G. This is explicit
symbolic reconstruction and neural retrieval. No composed answer or
reference output is supplied to the worker. The control uses the same
two-stage neural procedure from ordinary source tables.

The fixed sequence starts with F = LJMK and G = BCAD in EFGH and JKLM
order. Reverse the F values, undo, exchange G slots JK, KM and LM,
undo in reverse order, present both tables in reverse row order, then
repeat the original. Run four matched direct controls last. Rotate
predicted vaults by one for four additional probes on the original G.
Check prefix slots, cache hashes and recurrence across forks. Refuse a
disabled relay that still yields a usable transcript.

The offline scorer requires 16/16 correct intermediate and final choices
on both paths, identical complete logit hashes for all 32 paired decisions
and eight return decisions, and four changed final choices with wrong
feedback. The model chooses among four single-token alternatives per hop.
Also report unrestricted top-token matches separately. No prompt retries.
No claim about one-row neural compression, general inference, or speed.
Grade closed evidence with `python3 -IB scripts/check_qwen35_adaptive.py`.

## Model run

The single 0.8B pilot `neo-calibration-qwen35-08b-cpu-2026-12-14` tests whether the
smaller model can qualify on the unchanged full-history panel and then
preserve its decisions using only the final row and recurrent state.
The prior 2B run stopped without scores. Neither model can qualify the
other. The following command identifies this pilot's one contact.

```sh
python3 -IB scripts/qwen35_small.py --variant 0.8b --run lab/qwen35-08b-calibration.json --model "$MODEL"
```

The run uses the original BF16/F32 weights, F16 K/V, a unified 1,536-token
context, three sequence IDs and batches of at most 256 tokens. It scores
only the four single-token labels A through D. This measures constrained
decisions. It does not test free generation or chat quality.

1. Qualify full history first. Four questions must all pass on the original
   tables, each independent table change and the reordered presentation.
   Replacing either set of lookup keys must leave at most one match per
   control. A failed baseline ends the run with `capability_failed`.
2. Run each source again, verify its full K/V and recurrent state against
   the reference, then keep the recurrent state and only the final token's
   K/V. Compare against zeroing that row at the same position and dropping
   all K/V on the original input. Each ablation must leave at most one match.
3. Fork each query from the retained sequence, close the fork, rehash the
   retained bytes and repeat the first query. Reject a changed repeat, a
   tied decision or any nonfinite logit across the vocabulary.
4. Inspect `decision_parity` and `full_logit_bit_parity` separately.
   `last_row_signal` records the bounded task and ablation gates only.
   Exact output preservation requires the bit comparison. This experiment
   cannot establish physical memory savings, speedup or general catalysis.

The outer launcher writes a new result only after successful supervision
and service exit. A zero process exit means the measurement completed.
Check the recorded status for its scientific outcome.

## Answer-free state fidelity

The separate contact `neo-qwen35-08b-state-fidelity-2026-12-14` asks whether
keeping just the final attention row and recurrent state reproduces the
0.8B model's own full-history logits. It measures fidelity, including
reproduction of mistakes. It cannot pass the failed reasoning test.

The parent verifies the SHA-256 of the [previous observations](../../lab/qwen35-08b-calibration.json)
before starting. The native job receives the original six inputs and four
queries per input. It never computes a solution key or sees the previous
predictions. It records full-vocabulary SHA-256 fingerprints after a finite
scan and the four raw label scores. Only the offline comparison selects
labels. There is no fresh full-history query run.

For each source, retain the last row, fork four queries and close each fork.
Exchange the row in place with the preceding source's last row, preserving
position and recurrence. Ask all four again. Invert the exchange, verify
both byte strings, repeat all four, then remove the row and query recurrence
alone. Use the original six-source order with wraparound. One extra prefill
of the final source starts the donor cycle. Charge the 12,288-byte host
loan, seven prefills and 96 queries. Record output evidence outside the
model. The full KV allocation stays in place throughout.

Require original state hashes to match the earlier source states, fixed
backing, stable retained bytes on all queries and complete sequence closure.
Exact reuse requires 24/24 full-vocabulary hash matches against the sealed
reference, 24/24 after inverse exchange against the intact row, and a
changed fingerprint under each control on at least one query. Report
four-choice agreement, best constant agreement and total variation between
the four-way softmax distributions separately. Any effect from row content
alone is insufficient to establish correctness or inference savings.

The first command identifies the single pilot contact. The second audits
the saved result without model execution.

```sh
python3 -IB scripts/qwen35_small.py --variant 0.8b --fidelity lab/qwen35-08b-state-fidelity.json --model "$MODEL"
python3 -IB scripts/check_qwen35_fidelity.py
```

This donor exchange stopped under host pressure during source three.
There is no completed report to audit. Preserve the stop without retry.

## Reversible attention visibility

The separate `neo-qwen35-08b-reversible-visibility-2026-12-14` contact asks whether
the original K/V rows must remain visible to reproduce the frozen logits,
and whether restoring access recovers the full-history boundary. It changes
sequence membership only. There is no donor, row swap or new content.
The native worker uses no solution keys or reference predictions.

For each of the same six sources, move the first 88 attention positions to
an isolated sequence without recurrence, retaining the original physical
slots. The four independent query forks can see only position 88 and the
unchanged recurrent state. Return all positions to the active sequence,
verify every slot and both state digests, then ask the first fixed query
again. Close all sequences. Count 89 resident attention rows throughout
this intervention, even when 88 are inaccessible to the query.

Require 6/6 post-return full-logit hashes to match the frozen first-query
observations before interpreting 24 restricted comparisons. Exact fidelity
requires all 24 masked hashes to match. Report label agreement, a constant
predictor and four-label total variation separately. No accuracy, storage
saving or general catalytic inference claim follows from this test.

```sh
python3 -IB scripts/qwen35_small.py --variant 0.8b --visibility lab/qwen35-08b-reversible-visibility.json --model "$MODEL"
python3 -IB scripts/check_qwen35_fidelity.py --visibility
```
