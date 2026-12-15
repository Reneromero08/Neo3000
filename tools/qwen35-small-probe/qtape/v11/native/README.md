# Connecting NEO to the native AGS registry

## V12 conditional projection

The public compatibility fixture `neo-ags-v12-ir-routing-2026-12-15`
uses AGS `1d1f3edca5928e23db2deb45a8793e10150f6f93` from Git,
including the unchanged router, HDC, Kuramoto, registry and compiler.
It uses no model data or neural contact. Build with
`python3 -IB link.py "$R" "$T/v12" --v12 --input`.

The NEO route hook admits OP 44 before seeding, checks every declared
leaf including untaken NEO operands, and intersects definite bus writes
at equal-depth joins up to the graph's step cap. It credits predicates
using known producers only. HDC with publication supplies slots 0, 3,
6 and 7. The NEO projection writes slot 4 only inside OP 44, after
checking the loan. Use signed 576-bit comparisons with the first row
winning a tie. The unchanged router owns final bus restoration.

Require the live OP 42 inventory and both OP 44 paths on CatCAS.
Scores come from public FP32 operands and BF16 rows. Rows below 2
choose OP 43, others choose OP 45. Check all four winners, negative
scores, ties, physical and label invariance, both direct consumer
digests, the complete IR trace and return hashes. Require a good
join, bad join refusal, disabled producer refusal, malformed untaken
leaf rejection before execution, loop cap and a dirty-node stop.
Keep the neural V11 observation separate from these engineering checks.

The [CatCAS record](../../../../../lab/ags-v12-routing.json) passed.
The driver uses the upstream compiler against the actual OP 42 registry.
Only the NEO adapter imposes the additional per-path checks. In particular,
an untaken malformed projection, a read after a join where only one path
produces the slot and a predicate using an unpublished HDC result must
all fail before node zero. The routing profile is conservative about
predicates using producers beyond those described above. The OP 44
scratch and fault-test tape are separate from the live Qwen test.

## Released V11 core

The default target is now AGS `2a3e5a4c6`. It needs no compiler-input
edits to the registry. Both control and joint images link the same
released core object. [The new entry point](../decode/guest.c) implements
the strong registration and preflight hooks and routes the reserved UART
application before tape seeding. The [generation experiment](../decode/README.md)
used that image. Use `--frozen` to read the pinned V11 Git blobs
even when the lab working directory has moved on to V12.
To reproduce the historical draft on its own reviewed input files,
pass its recorded source map with `--reviewed-sources`.

## Historical draft

This is an integration build in Neo3000. The AGS working directory stays
read-only. The [live Qwen substitution study](../README.md) used the
V10 compatibility build. This later test uses the native V11 registry
with public operands, without loading another model.

## Reproduce the build

From the parent `v11` directory with the same `LAB`, `AGS` and `OUT`
as in the [module guide](../README.md), run

```sh
python3 -IB native/link.py "$(dirname "$AGS")/v11_modular_core" "$OUT/native" --frozen
python3 -IB tests/record.py
```

The [linker driver](link.py) checks every upstream file before handing
those same bytes to GCC. The Lab draft was still uncommitted on
2026-12-15 Arizona. Its hashes are in `PINS` and the
[record](../../../../../lab/ags-v11-registry.json). A changed source
stops the build. After reviewing a compatible revision, provide the
five-entry filename to SHA-256 map via `--reviewed-sources FILE`.
The legacy V10 file remains pinned. Structural changes require updating
the bridge. Keep the old record and its source hashes intact.

| Image | Function |
|---|---|
| `control.elf` | Original V11 registry, legacy operations and Turbo plugin |
| `joint.elf` | HOLO140 compatibility, stricter admission and return checks, NEO projection, both heads and the top-level NEO route |
| `rows.elf` | Joint image with the tiled head object omitted |
| `fault.elf` | Test only. A separate object registers a leaf that leaves one word changed |

`link.json` records each input and output hash. Compare its contents to
the `link` object in the record on a matching toolchain. The entry,
runtime, tokenizer and both heads matched the live build byte for byte.
No upstream edits, branch merge or modification to the normal runtime
are required.

## Interface for Neon

[projection.c](projection.c) exports three hooks. Call `neo_install()`
after registering the AGS leaves. It uses `v11_register_module` with a
`HoloModuleDesc` and refuses an occupied ID. Before seeding memory,
check the exact payload length and call `neo_route_ok(op, data, bytes)`.
Stop on any failed check or non-return before the next stage. The
compatibility build uses `neo_refuse()` for this. The registry's opcode
42 lists 41 original leaves and one additional projection. Opcode 18
stays the pipeline container, and 41 remains available to the Lab.

- `0x4e454f0b` is the top-level NEO UART workflow. It receives the
  Multiboot record directly, before the AGS seed loop. Do not nest it.
- `0x4e454f0c` runs a head as an ordinary AGS leaf, including in
  pipelines. Its 12,300-byte little-endian payload is ABI 11, head ID
  and layout as three u32 values, 1,024 FP32 hidden values and four
  rows of 1,024 BF16 weights. Layout 1 swaps the halves of each row.
  Admission verifies availability, shape and finite inputs before
  stage zero. Inputs here reside in the packet. The dirty loan is the
  first 1,152 words of the seeded tape. It writes no bus cells.
- A successful result includes the head ID, hashes of the initial
  tape and intermediate write, and a SHA-256 of four little-endian
  72-byte signed sums. The plugin checks the entire 16 KiB tape
  before returning. The declaration describes use by trusted code,
  with no process isolation or protection against arbitrary plugins.

The header in core `f2c65bece18c` used offsets 16 and 20 for length
and seed. V10 uses 16 for flags, 20 for length, 24 for the digest and
56 for seed. The stock draft rejected the V10 1→2 pipeline as
`short_pipeline_header`. Only the identified draft receives an
in-memory header correction. Compile-time offsets enforce compatibility
after the fix. For a native upstream merge, retain the V10 offsets,
expose registration and preflight hooks, and keep the stage return
check. Then the compiler-input edits can go away.

## What ran on CatCAS

[conformance.py](conformance.py) is the CPU-only engineering driver
for the existing CatCAS deployment. It expects the JSON file map under
`checks.files` in the record, matching content-addressed images, the
pinned transport and firmware, and the same low-priority service as
the live study. It never opens a GGUF. The archived 22 boots cover
the original V10 and V11 controls, corrected route, two inventories,
three mixed pipelines, two standalone projections, eleven admission
failures and one interrupted return. A separate handshake check reached
READY for each joint-image head and refused an unlinked head. No
Turbo scaling run or live Qwen trial used this new registry.

The mixed route was legacy 1 → head 200 → head 201 → legacy 2.
Both weight layouts produced the direct integer result, with different
intermediate writes between heads and all four stages restored. The
deliberately dirty leaf stopped execution before legacy 1.

Changing hidden element zero from -0.4375 to 1.0 changed the exact score
digest from `bea76d98a1f6` to `a90da2f411f6`. The AGS chain remained
`a9237d0d3120`. It covers stage number, opcode, restored work and bus
state. For result comparisons retain the packet and output digests
separately. Both appear under `checks.logs`. A future unified receipt
can bind the existing chain, program digest and per-stage result digests
without changing the meaning of the original chain.
