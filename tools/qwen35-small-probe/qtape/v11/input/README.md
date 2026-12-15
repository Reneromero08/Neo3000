# V11 full vocabulary and first recurrent projection

## Tokenizer registration

`neo-qwen35-08b-v11-lexicon-2026-12-15` on CatCAS, 2026-12-15.
Base `a07117e394e8154eed6705815a2e3902341237f8`. Verify the pinned
[32-token study](../decode/README.md) and its sealed bytes before contact.
Use the same CPU-only, fixed BF16 GGUF and frozen V11 release. One live
lexical run, then an independent vocabulary-only llama.cpp process.
No model forward, server, answer inputs, generated merge tables or retries.
Use only the lexical route for this ID. The projection code in the same
private binary is reserved for a separately registered experiment.

The guest builds its dictionary and 247,587 pair rules from the original
GGUF. It reassembles length-prefixed chunks (up to 4,096 bytes total)
before splitting well-formed UTF-8. It uses llama.cpp's Unicode classes,
Qwen3.5 pretokenization, GPT-2 bytes and special-token handling. No auto
BOS. The immutable GGUF is the only merge source. Each eligible rank plus
one is scattered onto a word of a 512-position tile in the live tied
embedding/output weights at 0x04000000. Select the leftmost minimum
nonzero **observed difference** of two words from their initial sum.
Recompute undo from unchanged symbols, then merge. Repeat, with no stale
queue. Suppressing writes disables all ordinary merges. Ordinary symbols,
indices, segmentation, rank lookup, the clean aggregate baseline, winning
pair, output IDs and detokenization are classical. The test concerns
causality of rank selection on occupied memory. A classical scan is simpler.

Require all of the following on the cases frozen in [study.py](study.py).

- Exact IDs and byte round trips on all 117 cases including both special
  modes, NUL, combining marks, code points split across chunks, every
  interior byte split of the probe, repeated ranks, tile boundaries and
  the byte cap. Match the length-prefixed piece SHA-256 over all 248,320
  token IDs in order, including unused entries.
- Live write disablement changes the IDs of every case that merged,
  including the future generation prompt. Require at least one changed
  and one unchanged case. Check a mutation witness when enabled and
  return SHA-256 after each arm. Rehash the entire 508,559,360-byte
  weight tensor and directly compare the final 16,384 tape bytes against
  the original file. Report any mismatch even on a partial pass.
- Keep earlier registry, synthetic score and dirty-fault controls.
  Exercise the private graph callback on public values and require rejection
  of stale, short, nonfinite and wrong-shaped replies. Require zero OOM
  and swap with 12 GiB initial available RAM, 2 GiB reserve and the
  unprivileged CatCAS service supervisor. Each ID is consumed once.
- Charge the full GGUF in the 2 GiB guest, clean dictionary, pair index,
  buffers, receipts, host copies and native oracle. Discard allocator
  metadata, graph, guest RAM and scratch at closure. No CUDA. No KV state
  in this study. No speed, memory advantage or unbounded claim.

## Build

Use managed disk outputs. From this directory, with `R` the AGS
`v11_modular_core` directory and `T` the output root, run

```sh
python3 -IB ../native/link.py "$R" "$T/kernel" --frozen --input
python3 -IB ../decode/worker.py ../../../../../build/catcas-cpu "$T/cpu" --input
python3 -IB ../decode/verify.py
```

The builder reads AGS release `2a3e5a4c6` directly from Git and checks
file hashes before compilation. The optional input path is isolated
from normal builds. The CPU library archives belong to the preceding
CatCAS calibration. The driver verifies their linked worker, firmware,
kernel variants and helpers by content hash. Preserve consumed records.

## First projection registration

`neo-qwen35-08b-v11-qkv32-2026-12-15` on CatCAS, 2026-12-15.
The [tokenizer record](../../../../../lab/qwen35-08b-v11-lexicon.json)
passed the above gates. Pin its SHA-256 before contact. Reuse its exact
ELFs and worker. Freeze the literal café prompt in study.py, sent as
one-byte chunks, the previous 256-position context, 6 CPU threads,
F16 KV, BF16 weights, flash attention, no sampling, no server, no GPU.
One attempt. Preserve a partial or early termination as a failed gate.

Only the layer-zero fused QKV projection is the new neural intervention.
The private Qwen graph branch omits its native 1,024 by 6,144 matmul.
The first normalized embedding batch goes to the guest via the same
round-to-nearest-even BF16 conversion as the head. Read the original
weights at byte 508,727,424 relative to the tied tensor. For every row
scatter, fold and undo on the same 4 KiB weight loan used by BPE and
the output projection. Reject nonfinite values. Feed those guest values
into the actual reshape and recurrent convolution. Keep the separate
gate, normalization, all other neural operations, KV and recurrence
native. The guest computes the prompt IDs, all 32 output choices and
piece bytes. It receives no reference IDs, QKV, scores or top-k list.

Run three fresh, sequential processes. First generate with the guest.
Then repeat prefill in a second guest with only QKV writes disabled.
Finally run an independent native-tokenized, self-fed CPU trajectory
with a numeric identity tap at the original projection. Never realign
or feed control values into generation.

Require identical input IDs, pre-projection FP32 and BF16 operands,
all 6,144 projected components per position by digest, all 32 final
hidden vectors, greedy IDs, token bytes and all 7,946,240 output
scores by digest. Record any weaker agreement separately. The disabled
arm must match the input and weights, return zero QKV and change the
final normalized prefill hidden state. Require the head-off first
winner to differ. Require the lexical study's owner, piece and head
checks, digest after every projection column, distinct mutation
witnesses, chained frames, full final tape comparison and tied-tensor
hash for each guest. Apply the earlier memory, fault and compatibility
gates. Charge the full extra GGUF, CPU mapping, native state, index
tables, 42,829,636-byte guest BSS including projection buffers, host
copies, and verification. No claim about memory reduction, runtime
advantage, full-model catalysis or the unbounded frontier.

## Recorded results

Both IDs are consumed. See the [tokenizer](../../../../../lab/CHECKPOINT.md#v11-input-tokenization-on-catcas)
and [projection](../../../../../lab/CHECKPOINT.md#v11-first-recurrent-projection-on-catcas)
observations. The current driver only exposes the projection protocol.
The lexical driver is archived at `702dc45`. Offline verification checks
the sealed files, input plans, IDs, witness invariants, numeric digests,
and output bytes. Requests containing transient operands were verified
against the prior seal live. Raw vectors are absent from the archive, so
offline checks cannot independently recompute those products or requests.

```sh
python3 -IB verify.py
python3 -IB test_input.py
# After the build above, also check the binary hashes and rank selector.
python3 -IB verify.py --rebuild "$T"
gcc -O2 -I"$T/kernel" -fsanitize=undefined -fno-sanitize-recover=all test_tokenizer.c -lcrypto -o "$T/test-lexer"
"$T/test-lexer"
```
