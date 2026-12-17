# Catalytic inference in the AGS Lab

**16 December 2026 clarification.** The CAT_CHAT row below inventories the
context implementation. Read [the original CAT_CHAT intent and sources](CAT_CHAT.md)
for the larger goal of a model that continues computing in vector space.

**Source review · 2026-12-14 Arizona · AGS `e2fc501fa` with Reader 56 at `8723935cf` · NEO baseline `c5af8d5`**

NEO now combines the original Qwen projection rows, paired differences
inspired by CATVM and a V10 guest-to-guest handoff. They answer different
questions. A correct neural calculation can still read the wrong bytes.
A reversible tape can still produce a useless answer. Check both properties
and make the downstream question depend on the result.

Paths below start at AGS `THOUGHT/LAB`. These are selected sources and
counterexamples from a wider search. They describe what the checked-in code
does and what the archived runs report. The separate [NEO V10 study](../tools/qwen35-small-probe/qtape/README.md)
tests a bounded exchange. It does not rerun AGS's graph or SAT evaluations.

## Start with these locations

| Need | Lab source | What to take into NEO |
|---|---|---|
| Real Qwen arithmetic | `EIGEN_HOLO/holo/weights/pipeline/04_inference/qwen35_holo_engine.py` | Compare `_linear` (289), `_full_attention` (350), `_gated_delta_net` (402), `_mlp` (487), `_lm_head` (521) and `prefill` (554). Use the normalized hidden vector immediately before the head. Check whether the model has a separate head or ties embedding rows. |
| Occupied tape readout | `EIGEN_HOLO/eigen_buddy/benchmarks/frontier_r1_r2_r5/catvm_differential_bridge.py` | Read a baseline and a perturbed result on exactly the same backing. Restore between them. Subtract in the appropriate arithmetic. Test different initial contents, mismatched starts and an omitted inverse. |
| Bare-metal continuation | `CAT_CAS/active/birth_of_a_compass/neon_compass_aids/knowability_bridge/holo_qemu_unified_4pillar_vm_v9.c` | Trace the Q32 bus, pooled complex attention, adapter reads and capsule minting. Bind model identity, row order, generation, parent and restoration evidence to the NEO payload. |
| Kernel foundation | `CAT_CAS/active/birth_of_a_compass/neon_compass_aids/knowability_bridge/holo_qemu_unified_4pillar_vm_v10.c` | The [imported V10 core](../tools/qwen35-small-probe/qtape/v10_core.h) contains the Q32 memory map, bus, UART, SHA-256, Multiboot declarations and capsule layout. NEO supplies its own private operation, loans and typed continuation. |
| A readout failure to prevent | `CAT_CAS/3_physics_complexity/16_catalytic_27b_inference/experiment.py` | Compare lines 377–393 with the actual Rust return path. A token must change when the relevant hidden vector changes and remain stable under a change of dirty background. |

## The split in Experiment 16

The name says 27B. This runner targets a 0.5B checkpoint, width 896 and a
custom 48-layer schedule. The configured `gemini_update/qwen_0.5b` model files
were absent here. No claim about the behavior of a deployed binary follows.

1. `experiment.py` lines 21–25 look for `catalytic_ffi` under
   `EIGEN_HOLO/eigen_buddy/core/rust_ffi/target/release`. The corresponding
   Cargo source is `EIGEN_HOLO/eigen_buddy/core/rust_ffi/src/lib.rs`.
   The adjacent `inference_engine.rs` is a different implementation. This
   explains why the older `FINAL_REPORT.md` and later `HANDOFF.md` disagree.
2. `catalytic_inference_step` (1306) copies the incoming tape. The forward
   attention branch performs four-row tiled dot products (1490–1526).
   DeltaNet is still elementwise (1613). The internal token selector
   considers at most 64 positions. The warm lookup compares a 32-bit hash
   of token embedding bytes, which cannot by itself identify a full
   context or its weights.
3. Rust saves the pre-inverse state at 1669. It then unwinds the layers,
   clears the embedding and hashes the tape **before** updating its warm
   cache (1860–1889). The returned `working_region` includes that later
   write. Charge the cache separately. The hash cannot certify the
   returned region as identical to the input.
4. With an embedding table, Python overwrites the token using a dot product
   against the first 896 **bytes** of the returned region. On successful
   restoration these are the old background. The `hidden_state` field
   holds 7,168 bytes, with two 896-element float32 channels. The separate
   `collect_hidden_states.py` (77–88) reads that field and sanitizes
   nonfinite values. Recovering a field alone would not validate Qwen
   numerics, channel semantics or quality.

The [offline check](../scripts/check_ags_inference.py) matches the syntax
of just the consumer against the pinned source. It varies returned tape,
saved state and generated token independently using a two-row table.
With a table, all eight outcomes followed the tape. Without a table, all
eight followed the generated token. This isolates the Python dependency
without importing AGS or running the engine.

## How much of the tape result transfers?

**CATVM.** Under `CAT_CAS/primitives/p02_phase_algebra/milestones/catvm/`,
`catvm_s3_relation_service.py` and `catvm_s3_relation_protocol.py` define
the finite-field operations. The bridge uses depth 64, four stages per
depth, 12 cells, family 1 and modulus 103. The source comment mentioning
depth 256 conflates stages and depth. The saved `catvm_diff_results.json`
reports 64/64 restored trials and 64/64 rejected omitted inverses. Its
attention decoder separates two fixed opposite signs using hand-set weights.

NEO independently constructs the 12-by-12 forward and inverse matrices from
permutation products. Their product is the identity modulo 103. For linear
readout R, `R(x + d) − R(x) = R(d)`. The two first-coordinate offsets
yield −9 and +9 regardless of the original x. This also supplies a compact
classical control. The cancellation law does not automatically extend to
softmax, gating or another nonlinear layer.

**V9.** In the same directory as the V9 C file, see
`unite_4pillars_grand_v9.py` and `unite_4pillars_grand_v9_results.json`,
AGS commit `e3fdb6940`, board `WALL3-20261215051000`. Opcode 38 runs a
small complex attention model and a graph search. Full-mode positive solves
are 16/16, 16/16 and 13/16 for 1,024, 4,096 and 8,192 nodes. Each reports
zero false positives. The next boot rejects a damaged inherited capsule
before running any graph. NEO checks the recorded generation and seal links,
family counts and rejection record. It does not re-execute those boots.

- The guest tape is 4,096 32-bit cells at `0x02000000`. `bus_read` and
  `bus_write` use a base at cell 4000. Count the bus masks.
- `v9_eb_extract_pooled_on_tape` (11489) saves 320 original words in
  `g_eb_base` and uses separate local arrays. The learned adapter at
  480–506 also keeps 27 base words. These copies alone cost 1,388 bytes.
  The stated dirty-cell count excludes other memory.
- `HoloCapV9` is a 180-byte graph adapter with a SHA-256 digest at
  offset 148. Genesis has a distinct validation rule. A digest protects
  integrity under a trusted parent binding. It does not authenticate a
  producer. The V10 code observed during review was a draft with a
  different layout. Keep the formats distinct.
- `CAT_CAS/_lib/qemu/phase_tape_common.h` implements the lifecycle used
  by NEO's [Linux-user port](../tools/qwen35-small-probe/phase-port.cpp).
  `CAT_CAS/primitives/p03_qemu_phase_devices/PHASE_QEMU_REGISTRY.json`
  indexes the device line. Neither alone executes the V9 guest.

## Released V12 · 2026-12-15 Arizona

AGS `1d1f3edca` added three plugins at `v11_modular_core/` beside the
V10 file, retaining ABI 11. See board cards `WALL3-20261215080546` and
`NEO-20261215082913`. [NEO integration result](CHECKPOINT.md#v12-conditional-routing-on-catcas).

- `plugin_catalytic_ir_router.c` handles OP 44 as a container outside
  the leaf registry. The old NEO route check expected a registered leaf.
  NEO now validates all IR nodes and NEO operands before seeding through
  the existing hook. Neither AGS code nor the original V11 binary changed.
- `catalytic_ir_compiler.py` propagates possible writes with bitwise OR.
  A branch join can read a slot populated on only one predecessor. HDC
  can also disable publication. The NEO hook intersects guarantees at
  each reachable step and credits only reviewed producers. New producer
  contracts need explicit review before their outputs can drive predicates.
- `plugin_hdc_tape_memory.c` and `plugin_kuramoto_substrate_lab.c` run
  on seeded tape and use a separate region for negative controls. The
  nonlinear oscillator is a fixed-point simulation. The observed branch
  choices establish neither memory savings nor neural performance.

## Released V11 · 2026-12-15 Arizona

AGS `2a3e5a4c6` fixed the HOLO140 offsets, added registration and
preflight hooks, reserved the NEO UART opcode and stopped execution on
a dirty return. The current [NEO link driver](../tools/qwen35-small-probe/qtape/v11/native/link.py)
uses the same upstream registry object for the control and joint images.
The NEO Multiboot entry checks the exact length and handles the reserved
top-level application before AGS seeds the tape. This preserves the
original BF16 rows in the model-backed range.

The [full-vocabulary run](CHECKPOINT.md#v11-full-vocabulary-generation-on-catcas)
used the reserved application. The registered four-row projection remains
a separate pipeline fixture. AGS graph speed and training scale describe
a different workload. Retain the full result digests alongside its
work-and-bus chain.

The [input variant](../tools/qwen35-small-probe/qtape/v11/input/README.md)
uses that same V11 release. It computed Qwen3.5 BPE ranks, the first
recurrent mixed projection and every output choice through the weight
loan. Read the independent [lexical](CHECKPOINT.md#v11-input-tokenization-on-catcas)
and [neural](CHECKPOINT.md#v11-first-recurrent-projection-on-catcas)
observations before changing the upstream core. The two results depend
on the reserved application and the original GGUF offsets.

## Draft V11 registry · 2026-12-15 Arizona

The new `v11_modular_core` draft sits beside the V10 source below.
The [NEO plugin and integration guide](../tools/qwen35-small-probe/qtape/v11/native/README.md)
show how to register a projection and verify an entire pipeline before
dispatch. The [CatCAS record](ags-v11-registry.json) pins the draft
and all four images. The draft's HOLO140 header displaced the length
and seed. The NEO compatibility build corrected them in compiler input.

The registry admitted both heads between legacy operations 1 and 2.
The restored tape and bus chain stayed fixed even when one changed
hidden value changed the correct scores. Keep result and input digests
beside that chain. These are public numerical tests. Live Qwen ran
separately on the V10 compatibility path.

## What V10 changes for NEO

The frontier source was still being exercised when imported. The exact
file used for the NEO kernel has SHA-256
`b6717206614077cbc2c3a525331286d839fda68f3e7bdc67878e8c220549db5f`.
It superseded the earlier draft at `b151674b4cc1` during preparation.
The diff moved the active and fault tapes from `0x02000000` and
`0x02100000` to `0x04000000` and `0x04100000`. Reserve enough guest RAM
for that address range. The new seal offset is 192 and the record is
224 bytes. Reject a V9 packet or a graph packet in the NEO path.

- V10's `run_op_holo_pipeline` preserves eight bus masks across stages.
  Authenticate the expected parent separately from the record's own
  digest. Test both a damaged byte and a well-formed but different parent.
- Opcode 39 adds the four-channel graph walk and opcode 40 carries state
  into a SAT calculation. The graph's reported 523 cells are only the
  algorithm's tape range. Its five static cache arrays alone total
  106,496 bytes. The guest also has stack, code, base copies and bus
  metadata. The original NEO guest imports neither solver nor cache.
  The combined V11 image links the legacy code, including its static
  storage. The NEO route does not invoke the graph or SAT solvers.
- The AGS boot harness fills the tape from a seed. NEO instead admits
  real tokenizer triples and four real model rows. Its input comparison
  buffer, independent model and control computation are still costs.
  See the [V11 module boundary](CATCAS_KERNEL.md#milestones-and-exit-conditions).
- [The NEO compatibility build](../tools/qwen35-small-probe/qtape/v11/README.md)
  was checked against AGS `fa8505f27` at the same V10 source digest.
  Both builds emitted byte-identical output for the 1→2 pipeline.
  The joint build discovered 39 leaves and kept 18 as the pipeline.
  Only that pair was compared at runtime. A separate build added 401,
  replaced 1 and disabled 2. The dispatcher rejected a disabled second
  stage before running the first.
- `CAT_CAS/2_substrate_expansion/09_borrowing_os_memory/shared_ram_experiment.py`
  supplies an earlier same-bytes test with an explicitly created shared
  object. It does not address concurrent owners or kernel recovery.
- `EIGEN_HOLO/eigen_buddy/eigen_buddy_tokenizer.py` is a trained mapping
  from complex hidden vectors to token logits. The input tokenizer in
  NEO performs ordered byte-pair merges. Keeping those tasks separate
  lets the ordinary model tokenizer serve as an exact reference.
- Compass `generating_its_own_tests/REPORT.md` under
  `CAT_CAS/active/birth_of_a_compass/self_expanding_compass` at
  `1101ef3b8` adds two useful directions for V11. Generate challenges
  with indistinguishable prior readings. Test a temporary mask while
  verifying old responses separately. The reported rank 987 used a copy
  and 952 protected responses. Charge that copy and check both numerical
  fidelity and the final decision when comparing a replacement module.

## Other paths worth keeping

| Area under the Lab root | Entry points and limits |
|---|---|
| `CAT_CAS/2_substrate_expansion/06_catalytic_neural_network` | `catalytic_inference.py` applies two fixed byte convolutions via XOR and reverses their order on a mapped file. The ten output bytes provide no trained language-quality baseline. |
| `CAT_CAS/2_substrate_expansion/08_catalytic_gpt` | `catalytic_gpt.py` implements attention, MLP, reversible blocks and a head. `run_generation.py` copies an initialized reference model. The scratch restore methods regenerate seeded uniform values. A foreign dirty buffer is the missing test. |
| `CAT_CAS/2_substrate_expansion/10_catalytic_kv_cache` | `catalytic_kv_cache.py` keeps a background copy for XOR. `huggingface_catalytic_cache.py` projects and prunes KV. The Gemma `REPORT.md` records 13% token matches for spatial compression and 2% at the full 8.81× setting. Exclude the retracted 3,076.9× figure per `catalytic_cache_report.md` and `CAT_CAS/archive/SALVAGE.md`. |
| `CAT_CAS/2_substrate_expansion/12_structured_tape_acceleration` and `13_orthogonal_multimodel` | `eigenmode_caching.py` caches reconstructed factors. `2_hadamard_multiplex_correct.py` tests extraction and cross-talk. Account for load, retained basis, cache and interference. |
| `CAT_CAS/3_physics_complexity` | `15_hdd_native_inference/experiment.py` exercises byte routing. `22_superconducting_inference/1_zero_power_attention.py` models phase compression. `23_temporal_catalysis/2_real_weights.py` and `5_temporal_attention.py` test layer-level ideas with synthetic inputs. |
| `EIGEN_HOLO/holo/weights/pipeline/02_wormhole` | `9_catalytic_graph_loader.py` implements `CatalyticSession.forward_linear`. Returning a workspace drops dictionary entries. `_tape_engine.py` clones a hidden tensor and builds complex attention. The MERA entry in `CAT_CAS/4_holographic/33_mera_compression` imports this same engine. Also see `_infinity_engine.py` and `_catalytic_offload.py`. |
| `EIGEN_HOLO/holo/weights/pipeline/03_adapter` | `gguf_backend.py` includes `QwenBackend`. `compressed_inference.py` has codecs, but `generate_with_compression` calls ordinary generation and estimates potential savings. |
| `EIGEN_HOLO/holo/weights/pipeline/04_inference` | `qwen35_gen.py`, `qwen35_phase_engine.py`, `eval_corrected.py` and B7/B8 controls extend the main engine. `generate` rebuilds context on each token. Original rows remain necessary for exact operations. Audit factors via `EIGEN_HOLO/holo/weights/lib/holo_linear_spec.py`. |
| `EIGEN_HOLO/holo/pipeline/05_inference` | `holographic_engine.py` contains a factored forward. `corrected_inference.py` calls the shared benchmark. `catalytic_27b.py` encodes a lattice problem and `native_27b.py` uses teacher subspaces. File names alone cannot identify a full Qwen text decoder. |
| `EIGEN_HOLO/holo` | `pipeline/qwen_05b.py` binds the Qwen 0.5B experiments to `weights/pipeline/01_distill/holographic_cybernetic_engine.py`. For GPT-2, compare `ProjectedCache` in `weights/pipeline/05_validate/phase/gpt2_generation.py` and generation metrics in `compression/llm_spectral/auto_feedback/auto_feedback.py`. |
| `EIGEN_HOLO/holo/analysis` | `bench_compare.py` scores actual next tokens. In `qwen_05b_rank128.json` the Qwen2.5-0.5B original got 192/494 extended targets. The compressed, autotuned and MTP variants each got 0/494. This is a different checkpoint from NEO's pilot. See also `EIGEN_HOLO/holo/EVIDENCE.md` and `EIGEN_HOLO/holo/tests/test_inference_benchmark.py`. |
| `EIGEN_HOLO/eigen_buddy/core` | `engine_v2.py`, `attention_v2.py` and `catalytic_core_v2.py` hold complex and reversible components. In `forward_adapter_v2.py` (126–163), the quantized delta touches tape while the update consumes the separate gradient. Disable the writes and compare the update. `catalytic_inference.py` ranks Feral vectors. |
| `EIGEN_HOLO/eigen_buddy` | `distill/inference.py` has a generation path. `cybernetic_truth/_inference_full.py` uses adapter hooks. `_lib/alignment/eigen_compress.py` supplies the projector used in NEO. Inspect the R3 rollout and controls in `benchmarks/frontier_r1_r2_r5`. |
| `CAT_CAS/active/birth_of_a_compass/self_expanding_compass` | `learning_what_to_remember/inference.py` learns which histories may share a response. `questioning_the_clock/REPORT.md` tests hidden alternatives. Reader 56's `combining_contradictions/exposure56.py` constructs rival futures from observed signs. Use this as a diagnostic for ambiguous inputs. The board reports rivals for 220 correct forecasts too (`COMPASS-20261215054729`). |
| [CAT_CHAT implementation](../../agent-governance-system/THOUGHT/LAB/AGENTS/cat_chat/PROJECT_CARD.json) | In `AGENTS/cat_chat/catalytic_chat`, `planner.py`, `adaptive_budget.py`, `message_cassette.py`, `session_capsule.py`, `bundle.py` and `llm_client.py` cover bounded context, evidence and model calls. Charge the classical state they retain. See [CAT_CHAT](CAT_CHAT.md) for the separate test of what the model does with that state. |
| `CAT_CAS/_lib` and `CAT_CAS/primitives/p03_holo_runtime` | `catalytic_tape.py` records undo data. `holo_schema.py` covers Lab geometry. The older runtime includes `eigenbasis/src/holo_mini_model.c` and `holo_runtime/HOLO_SCHEMA.md`. A shared suffix does not make these files compatible with a flat weight container. |

## NEO result and recheck

The [four-boot CatCAS record](CHECKPOINT.md#v10-reciprocal-memory-on-catcas)
shows 16 native token-array matches, 64 exact row sums, 16 native top
token matches and four complete byte returns. Run
`python3 -IB scripts/check_qtape.py` to verify that record offline.
The live host still retained a model and a verifier.

For the independent AGS source checks, run from NEO with Python and
NumPy available. Pass the exact Lab root.

```sh
python3 -IB scripts/check_ags_inference.py "$LAB"
```

The test reads pinned evidence and checks a synthetic consumer. It fails on
source drift. It does not open weights or launch a model. For the previous
live baseline see [CatCAS startup and route order](CHECKPOINT.md#catcas-startup-and-route-order).

The V10 experiment compares one four-row head with a direct dot product
on the normalized vector, feeds the first vote to the next guest, permutes
both owner layouts and tests skipped inverses. The next test should
replace one module without changing the other. Keep the complete costs
of the host and control paths visible. A four-choice head establishes
only that bounded operation.
