# HOLO weights and model-to-model inference

**Field report · 15 December 2026 · NEO baseline `8b7df3a`**

Start here to recover the old experiments. [The checkpoint ledger](lab/CHECKPOINT.md)
records new runs. [AGS inference](lab/AGS_INFERENCE.md) maps the V10–V12 kernels.

## What survived

| Source | What it establishes | Remaining question |
| --- | --- | --- |
| [V11 on CatCAS](lab/CHECKPOINT.md#v11-first-recurrent-projection-on-catcas) | Qwen3.5-0.8B, 73 first-layer columns, 32 greedy steps. The guest computed real mixed QKV and the output head. All 32 distributions matched. | The worker still takes IDs. |
| [V12 OP 44](lab/ags-v12-routing.json) | A four-row exact projection changed guest control flow and returned the tape. | The original operands were public fixtures. |
| Shizzle, `Architecture/Holo/♥ holo Model.md`, §§3d–3e | The May Eigen Buddy decoder reached 100% on training examples and 21% on 2,000 held-out synthetic samples. Tiling helped attention. Elementwise DeltaNet and the limited head still failed. | Can a receiver use new information without text or a menu? |
| Shizzle, `Architecture/Eigen/Eigen Alignment Q34.md` and `Eigen Alignment KEY.md` | The Qwen2.5 0.5B ↔ 1.5B comparison reported five of six matches with three distractors each. | The receiver ranked supplied candidates. The vector chat demos also used a shared embedder. |
| AGS, `PLATONIC_IDEALISM/experiments/vector_communication/lib/vector_channel.py` | Anchor distances, out-of-sample MDS and an orthogonal map put the message in the receiver's coordinates. | The last step explicitly requires candidate strings. |
| AGS, `EIGEN_HOLO/eigen_buddy` | `_archive/native_eigen_core_legacy.py` accepts continuous complex state. `eigen_buddy_tokenizer.py` exposes an ordered distance profile. | A learned decoder to vocabulary logits still ends at a token. |
| AGS, `EIGEN_HOLO/holo/weights/pipeline/02_wormhole/24_wormhole_alignment_key.py` | The bridge design exists. | The demo seeds a random hidden vector with a text hash. A neural state must replace it. |

**J-space.** I found no separate validated J-space wire specification.
The implementation in `alignment/benchmarks/validation/held_out_resistance.py`
defines J as mean similarity to the five nearest anchors. In its saved
`results/untrained_transformer.json`, J was 0.972 with held-out alignment
0.0016. Keep the whole ordered anchor profile. Use J as a diagnostic.
An orthogonal map transports coordinates. It does not supply their meaning.

## Where to find the evidence

- Shizzle starts at `AGI/AGS/CAT_CAS`. Read the Q34 and pipeline notes above,
  `Architecture/Holo/Holo Format History.md`, `Archive/Eigen_tokenizer.md`
  (warm-cache collapse), `Core/Journal/2026-05-23 Model Trajectories.md`
  and `Core/Canon/The Geometry of Knowability.md` (an observation must
  distinguish worlds whose answers differ). The CAT CHAT transcripts in
  `AGI/AGS/AI Chats/CAT CHAT` cover vector storage and search.
- AGS paths here start at `THOUGHT/LAB`. Start with
  `PLATONIC_IDEALISM/CATALYTIC_COMPUTING.md` and
  `EIGEN_HOLO/holo/{EVIDENCE.md,analysis/qwen_05b_rank128.json,weights/docs/LAB_HISTORY.md}`.
- On Seagate, under `Reneshizzle SG/Models`, the dense 0.5B is in
  `Qwen/Qwen2.5-0.5B`. Its historical factors are in `.holo/qwen-0.5b`.
  Under `CCC/01_AGS_ARCHIVE`, find the August 4B and 27B logs and adapters
  in `01_FULL_REPO_BACKUPS/2026-12-03_worktree_consolidation/holo-weights_output`.
  The two 27B held-out logs both chose token 220 over different native tokens.
  The 4B rank-64 run generated spaces.
- The December 0.5B comparison lives in
  `02_LAB_RESEARCH/2026-12-13_Lab_Scratch/eigen-holo-qwen.zip`.
  All 36 manifest entries verified. ZIP SHA-256
  `b19cd9714f2603d735a5bcc8fc963daf68842b352eae72f3df9dcc0065273f17`.
  Read `results.md` inside first. Use the stored inputs for historical comparison only.

## Why preserve every weight bit?

On 494 held-out next-token targets the original scored 192. Both historical
and fresh rank-128 factors scored 2. Recompression, autotuning and MTP each
scored 0. Replacing only the tied embedding also scored 0. Restricting the
change to query projections retained 179. Keys and values each kept 192 at
their full rank of 128. The initial factorization already did most of the damage.

The independent CPU audit compared the same 168 matrix products. Compressed
BF16 factors plus compressed XOR corrections cost 593.13 MiB. Directly
compressing those matrices cost 488.29 MiB. The archive alone cannot determine
the discarded bits. Always start from a verified dense original.

| Whole-file dry run | Original MiB | Framed MiB | Reduction |
| --- | ---: | ---: | ---: |
| Qwen2.5-0.5B safetensors | 942.32 | 661.43 | 29.81% |
| Qwen3.5-0.8B BF16 GGUF | 1446.48 | 1013.90 | 29.91% |

The exploratory stream chose the shortest Zstandard level 3 representation
per 1 MiB block (plain, even/odd bytes, or rotate each 16-bit word left one
bit before splitting). Both reconstructed file hashes matched. The figures
include a 56-byte header and 12 bytes per frame. An indexed reader with hashes
has different overhead. These are disk sizes. The model still needs working
storage, activations and recurrent state. Keep the new lossless envelope
separate from legacy lossy formats and from the geometric message.

## Next test

Use the pinned 0.8B GGUF on CatCAS. Verify every recovered block before use,
measure the tape while occupied and after return, and suppress only the loan
writes in a control. Feed continuous vectors directly through a frozen
Qwen graph. Fit an orthogonal alignment only on paired training anchors.
Give the receiver private information the sender lacks. Ask for a new
continuous action and compare against broken channels and a direct algorithm.
A pass would demonstrate bounded task transfer between instances of this
checkpoint. It would leave natural language, unrelated checkpoints, speed,
and reduced resident model memory open.
