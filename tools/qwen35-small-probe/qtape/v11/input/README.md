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
