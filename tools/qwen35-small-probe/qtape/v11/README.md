# V11 modular kernel for NEO

The [released V11 decode](decode/README.md) exercised a 32-token
continuation across all 248,320 rows. It uses the native AGS link
hooks and the original model weights at the tape address. The
four-row substitution test below remains the compatibility baseline.

Keep the inference modules in NEO and the scaling work in AGS. A single
guest can run a normal Lab program or accept a NEO plan. It can run the
same tokenizer with either of two separately compiled output heads.
Changing the head between runs takes a different 116-byte `.holo`
packet. The kernel, tokenizer, original AGS file and model stay fixed.

## Build and choose a pair

Run in this directory with Python 3.11+, GCC with i386 support and GNU
binutils. Set `OUT` to managed disk scratch and `LAB` to the AGS Lab root.
These commands do not start a VM, a model or a server.

```sh
AGS="$LAB/CAT_CAS/active/birth_of_a_compass/neon_compass_aids/knowability_bridge/holo_qemu_unified_4pillar_vm_v10.c"
python3 -IB ../import_v10.py "$LAB"
python3 -IB tests/check.py "$OUT/matrix" --ags "$AGS"
python3 -IB build.py "$OUT/pair" --modules modules/lex.c modules/tiles.c
python3 -IB build.py "$OUT/joint" --ags "$AGS"
domain=$(printf 'offline example' | sha256sum | cut -d' ' -f1)
python3 -IB lab.py packet "$OUT/tiles.holo" --domain "$domain" --head 201 --stage 1
```

Without AGS, omit the import, the joint build and the test's `--ags`
argument. Each build emits `kernel.elf` and `build.json` with the linked
objects, their digests and active Lab operations. The matrix also tests
unlinked roles and the stock reference. It runs the native admission
tests and compares both heads with a Python integer oracle on 108 vectors.
A packet only selects code already linked. Model input is a separate
serial exchange after the guest signals readiness.

## Write an inference module

1. Implement `unsigned apply(const neo_call *)` in its own C file.
   See [the interface](module.h), [tokenizer](modules/lex.c),
   [interleaved rows](modules/rows.c) and [tiles](modules/tiles.c).
   Register one immutable descriptor with a fresh nonzero ID via
   `NEO_REGISTER`. No edits to the kernel or a central ID switch.
2. Use `NEO_LEX_SPEC(id, scratch_words)` for bounded ASCII to token IDs
   or `NEO_HEAD_SPEC(id, scratch_words)` for 1,024 FP32 inputs to
   four signed 576-bit sums, in units of 2^-282. Report the output word
   count. Return zero on failure. Do not keep pointers or perform I/O.
3. The tokenizer (100) owns words [0,1152) and borrows [1152,3200).
   Both heads (200, 201) reverse that lease. The ASCII map occupies
   [3200,3328). Words [4000,4096) are reserved for the bus. Spans use
   32-bit words. [Admission](admission.h) checks all linked descriptors
   and both selected IDs before loading tenant data.
4. Compute through the loan, call `mark` while the prefix is changed,
   then undo every write. Support the no-write and interrupted-inverse
   controls. The [runtime](runtime.c) serializes leases, checks prefix
   and bus hashes on return, and clears the shared scratch area
   (at most 64 declared words plus a sentinel). Stack, inputs, outputs,
   metadata and host copies are separate costs. A failure stops the
   guest before publishing that result. The failed guest is discarded.
5. Add the file to `--modules` and select its ID in the packet. A new
   geometry or type requires a reviewed ABI change. Modules are trusted
   linked code in one address space. Hashes detect drift and the
   sentinel catches some overruns. Neither enforces memory isolation.

Opcode `0x4e454f0b` uses the 64-byte HOLO140 header with the GGUF hash
and a little-endian payload of five u32 values (11, generation, layout,
tokenizer, head) and a 32-byte application domain. Hash this payload
with generation zero to obtain the panel. The V10 224-byte continuation
binds the panel and model. Only a pinned generation-one parent of the
same plan can feed generation two. A module swap starts a fresh chain.
The packet contains no executable code or expected vote.

## Merge with Neon's frontier

For the AGS `v11_modular_core` draft, use the [native registry guide](native/README.md).
It describes the tested plugin, the HOLO140 header correction and the
separate output digest needed for leaves that restore all of their work.
The following compatibility path supports the single-file V10 kernel.

[bridge.py](bridge.py) reads a reviewed source by hash, inventories
the existing 39 leaf functions and retains opcode 18 for the upstream
pipeline. It replaces the dispatch ladder in the compiler input only.
The legacy implementations still share one translation unit. Additional
leaves compile separately against [ags_leaf.h](ags_leaf.h).

```sh
python3 -IB build.py "$OUT/example" --ags "$AGS" \
  --add 401=examples/sum.c --replace 1=examples/sum.c --disable 2
```

Both single and pipeline dispatch use one table. Before seeding the
tape, the adapter checks that the entire route is available and fits
the packet, including all padded lengths and the 1–16 stage bound.
Leaf-specific payload validation stays in the leaf. The NEO plan is
a distinct top-level application, never a nested pipeline stage.

For a reviewed successor, pass `--ags NEW.c --reviewed-sha HASH`.
Additional opcodes with the same signature and dispatch format can
enter automatically. Reassigned V10 wire IDs, a changed dispatcher,
incompatible geometry or a larger image colliding with the tape
require explicit review and a bridge update. Compare stock and joint
transcripts again, including the new operations. No change to Neon's
working tree is required. Keep [the frozen study](../README.md) intact.

## Preregistered CatCAS substitution test · 2026-12-14

One bounded calibration, `neo-qwen35-08b-v11-modules-2026-12-14`.
Baseline NEO `93835200df66d422c7792a19c9eb20379f9a3d34`. Verify the
[V10 record](../../../../lab/qwen35-08b-v10-loan.json) using
`scripts/check_qtape.py` before contact. AGS V10 and the native host
worker, transport, firmware and CPU supervisor remain pinned.
Combined image SHA-256
`031efbf6ee601b499aa0dab7ec86ed05dd1e2494aab86a8147405ec612bef923`.

**Hypothesis.** Change only the selected head from 200 (columns striped
modulo 16) to 201 (contiguous groups of 64). Hold tokenizer 100, layout
zero, joint ELF, model, inputs and per-stage initial tape fixed. The
occupied rule words should differ during the loan, while all three
logical digests and the useful answers stay identical.

**Before contact.** Compare the original and joint AGS 1→2 pipeline
bytes. Test add, replace, disable, seven rejected routes and eleven
rejected plans. Require standalone-pair equality for both heads,
interrupted inverse rejection for each module, three damaged or stale
parent refusals and a valid parent refused across plans. These controls
use the vocabulary, synthetic states and synthetic weights. Abort on
a preflight miss. The single-use live job repeats them before claiming
the ID. Do not replay a consumed ID.

**Live gates.** Use one CatCAS CPU worker, Qwen3.5-0.8B BF16, six threads,
F16 KV, 256 positions, fresh context per prompt. Two independent
two-boot chains, first 200 then 201. F maps EFGH to LMKJ, G maps JKLM
to BCDA. Require the eight G queries to come from the sealed F votes
and both compositions to be DACB. No practice, fallback or training.

- Require 16/16 complete token arrays equal to llama.cpp, 64/64 exact
  signed row sums equal to direct integer arithmetic, 16/16 native
  four-way winners and 16/16 correct table lookups. Report unrestricted
  winners and numerical deviations separately.
- Require 8/8 equal keys, token, hidden and score hashes, votes and BPE
  write witnesses with distinct head write witnesses. Require matching
  initial tapes per stage, different plan bindings, 4/4 full 16,384-byte
  returns, per-lease checks and no swap or OOM.
- The full native model, controls and host copies are charged. The guest
  holds the bounded grammar and four rows. This tests substitutability,
  with no claim of full catalytic inference, generality, speed or lower
  memory. Record any failures under this identity.

## Offline replay of the evidence

The [observation](../../../../lab/qwen35-08b-v11-modules.json) passed.
Run `python3 -IB verify.py` and `python3 -IB tests/record.py` here.
Add `--matrix "$OUT/matrix"` to the verifier to compare all eight rebuilt
images with the actual deployment. The verifier recomputes the bindings,
transcripts and decisions. Raw hidden vectors, token arrays, signed sums
and tape bytes were compared at execution time. The packet retains their
digests or return counts. See [the checkpoint](../../../../lab/CHECKPOINT.md#v11-module-substitution-on-catcas)
for the accounting and limits.
