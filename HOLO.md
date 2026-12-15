# HOLO weights and model-to-model inference

[**Frozen J receiver with an MPNet sender**](lab/GUARDED.md#11-frozen-receiver-with-a-different-donor)
· [Blind transfer](lab/neo-jdonor-20261215.json) passed at 81.41%.
Qwen retained a 5.16-point advantage. A separate public probe recovered
98.89% from the same delivered messages. See the
[exact sign check](lab/GUARDED.md#13-where-the-lost-accuracy-went)
and [prespecified comparisons](tools/qwen35-small-probe/qtape/holo/receiver/DONOR.md).

[**Blind J-space reconstruction**](lab/GUARDED.md#10-blind-reconstruction-results)
· The new receiver scored 86.55% against 83.12% for matched ridge
and 80.08% for the original readout. All 32,768 candidate decisions
agreed with dense J. See [why MPNet changed 16 signs](lab/GUARDED.md#8-why-mpnet-changed-16-signs),
the [registered design](tools/qwen35-small-probe/qtape/holo/receiver/PROTOCOL.md)
and the [scored record](lab/neo-jobject-20261215.json).

[**Guarded Qwen and shared J-space**](lab/GUARDED.md) · The eight-position
Qwen intervention passed 56/56 checks. The blinded study verified all
576 J programs but passed only 13/42 transfer comparisons. See the
[full scores](lab/neo-guarded-j-20261215-report.json) and
[offline audit](tools/qwen35-small-probe/qtape/holo/guarded/final_audit.py).

[**V15 on CatCAS**](lab/V15.md) · One exact Qwen gate on dirty tape,
the shared J reconstruction trial, three-way voting, real-state rollback
and the precision cost of smaller factors.

[**Shared J and private questions**](lab/JSPACE.md) · One continuous
Qwen message, two receivers, the failed hidden-state swap and the fresh
pre-attention test behind the V15 comparison.

[Bearing and image experiments](lab/RELAY.md) · The shuffled bearing test,
three disjoint image panels, isolated receivers and V14 checks.

[NEO Relay technical report](NEO_RELAY.md) · The original order permits a
64/64 position-only rule. See Sections 6-10 for the effective unit, the
control results and the prospective isolated-query design.

**Field report · 15 December 2026 · NEO baseline `8b7df3a`**

Start here to recover the old experiments. [The checkpoint ledger](lab/CHECKPOINT.md)
records new runs. [AGS inference](lab/AGS_INFERENCE.md) maps the V10–V12 kernels.

## CatCAS result · 15 December 2026

**Two fresh instances of the same frozen Qwen3.5-0.8B checkpoint exchanged
a continuous bearing through the V12 guest.** A saw a goal direction.
B had its own heading and had to give a forward/left steering vector.
The sender alone could not know the answer. Neither instance received
text, token IDs, answer choices or the other's KV cache. This is a trained
interface for one geometric task. It leaves language transfer and
communication between different checkpoints open.

[Build and audit instructions](tools/qwen35-small-probe/qtape/holo/README.md)
· [Weight gate](lab/neo-holo-v12-weights-20261215.json)
· [Embedding parity](lab/neo-holo-embeddings-20261215.json)
· [First panel](lab/neo-holo-bearing-20261215.json)
· [Fresh panel](lab/neo-holo-compass-20261215.json)
· [V13 replay](lab/neo-holo-steer-20261215.json)

### Weight recovery

- CatCAS stores the original GGUF and `models/qwen35-08b-lossless-v1.holo`
  side by side in the NEO inference deployment. The new indexed file is
  1,063,182,585 bytes versus 1,516,744,736 bytes. That saves 432.55 MiB
  per stored copy (29.90%). Both files still exist. No disk space was
  reclaimed by this experiment.
- Decoding all 1,447 blocks reproduced GGUF SHA-256
  `cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5`.
  Archive SHA-256
  `be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f`.
  Of the blocks, 1,433 used rotate-and-split, four split only and ten
  plain Zstandard. The pack and verification process peaked at 40,968 KiB.
- The archive worker supplies checked random reads to the GGUF loader.
  Across six distinct continuous inputs, all 6,144 final hidden floats
  matched the dense control bit for bit. The first input repeated exactly
  after clearing state. No vocabulary head ran. The model still loads
  dense CPU tensors. The paired loader timings were 26.7 s for the archive
  versus 1.8 s for dense, excluding archive preflight. Peak child RSS in
  that experiment was about 1.52 GiB. No inference RAM saving or speedup
  has been established.

### What V12 computed

Each message used 32 ordered similarities to training anchors plus four
measurements against real first-layer QKV rows recovered from the archive.
OP 44 ran nine four-row projections on dirty guest RAM. Each returned its
signed 576-bit sums and published one winning index for routing. The host
checked the sums against independent integer arithmetic after execution.
Only the emitted sums entered the eight-coordinate message. Procrustes
mapped A's frame into B's. A train-only linear adapter supplied continuous
B inputs. A ridge readout trained on 576 combinations interpreted B's
neural outputs. No model weights were trained.

The physical loan was 4,608 bytes of a seeded 16 KiB guest tape. Each
program restored the tape and bus. The separate weight calibration
returned identical values on two seeds. Disabling writes zeroed the sums
and changed the branch. The host kept operands and audit evidence. The
guest did not run the entire transformer or own its recurrent state.

### Blind actions

| Condition | Within 22.5° of the correct direction | Mean error |
| --- | ---: | ---: |
| First panel, single view | 35/64 | 33.05° |
| Fresh panel, same single-view rule | 29/64 | 33.26° |
| Fresh panel, rotation average | **48/64** | **18.52°** |
| Fresh panel, tape writes disabled | 8/64 | 90.00° |
| Fresh panel, no alignment | 0/64 | 117.27° |
| Fresh panel, incorrect anchor pairs | 0/64 | 89.68° |
| Fresh panel, four QKV measurements masked | 32/64 | 18.79° |
| Fresh panel, compact analytic solver on the recovered bearing | 48/64 | 17.09° |

The first panel failed. Its errors suggested asking the receiver about
eight rotations of its own heading, rotating its answers back and
averaging. The second experiment used fresh angles. It kept the same
fitted map, training observations and acceptance thresholds. Its mean
direction cosine was 0.9253 against a minimum of 0.8. It met the count
threshold of 48 exactly. Two of 40,320 whole-message permutations did
at least as well. This is an association test on **eight messages**,
each applied at eight headings. Six messages met tolerance. The other
two missed by about 23.2° and 49.9°. The eight views share work on this
grid and would cost eight forwards for an isolated request.

The analytic baseline matched the success count with less angular error.
Masking the QKV measurements reduced the success count but slightly
improved cosine. The evidence supports a causal effect of tape writes and
alignment on this task. A distinct advantage over direct geometry, or a
general benefit from adding model-weight coordinates, remains unproven.

### V13 after scoring

Stock AGS `8ee223d56` accepts a mode-1 external witness in OP 46. Its
published example uses fixed scores. NEO instead took the first heading
for each **original** message and projected those saved model outputs onto
four cardinal directions. All eight sector decisions reached the intended
OP 44 destinations, exercising all four paths. The selected HDC or
Kuramoto result matched the corresponding direct control, the tape
returned and a one-bit digest change was rejected in isolation. These
are four application scores. No vocabulary logits or live feedback were
involved. The seal checks integrity, not authorship.

**Follow-up.** [The shuffled replication](lab/RELAY.md) recovered 52/64
directions with rotation averaging and 56/64 with compact geometry.
The independent checkpoint study changed the task to handwritten digits.
The V13 steering test remains separate until its branch changes the next
neural observation.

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

## Original plan before contact

Use the pinned 0.8B GGUF on CatCAS. Verify every recovered block before use,
measure the tape while occupied and after return, and suppress only the loan
writes in a control. Feed continuous vectors directly through a frozen
Qwen graph. Fit an orthogonal alignment only on paired training anchors.
Give the receiver private information the sender lacks. Ask for a new
continuous action and compare against broken channels and a direct algorithm.
A pass would demonstrate bounded task transfer between instances of this
checkpoint. It would leave natural language, unrelated checkpoints, speed,
and reduced resident model memory open.
