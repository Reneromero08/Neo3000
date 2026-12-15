# One persistent full-vocabulary decode on CatCAS

## Preregistration · 2026-12-15 Arizona

ID `neo-qwen35-08b-v11-greedy32-2026-12-15`. Baseline NEO
`6256124fa9650ec1d312f6232c0b3b77cf4484a2`. The [prior live trial](../../../../../lab/qwen35-08b-v11-modules.json)
selected one of four rows. The [draft registry](../../../../../lab/ags-v11-registry.json)
consumed public vectors. This successor asks whether a single released V11
image can make **all** greedy decisions for 32 consecutive tokens using
borrowed active model weights, with no native logits on its generation path.

Use AGS `2a3e5a4c6`, one Qwen3.5-0.8B BF16 GGUF, CPU-only, six native
threads, flash attention, F16 KV, 256 positions and the literal story
prompt in [cycle.py](cycle.py). No candidate list, answer, practice,
logit filters, fallback, retries, sampling randomness or server. A natural
early end is recorded and misses the length gate. Verify both predecessor
records offline. Keep other active work outside the build and stage only
this experiment. Run the live ID once after the source commit and use
a separate native process **after** the guest closes.

## Intervention

- [worker.py](worker.py) compiles the pinned Qwen graph with a private
  cut immediately before the output projection. Both processes use the
  same binary. In guest mode the model graph has a normalized hidden
  output and no logits tensor. [worker.cpp](worker.cpp) clears state
  once before prefill, keeps the 24-layer model's recurrent and attention
  state, checks sequence positions and accepts exactly the returned
  guest ID as its next input. The native process feeds itself independently.
  Tokenization, detokenization and the transformer stay on the CPU.
- The [release build](../native/link.py) links the same unchanged AGS
  core object in the control and joint images. Strong hooks register
  NEO and validate routes. [guest.c](guest.c) checks the exact packet
  size, dispatches the reserved top-level UART program before seeding
  and preserves both the old one-module application and the mixed
  registry. Live control is a 144-byte packet plus the existing read-only
  GGUF as a second Multiboot module. The V11 address 0x04000000 must
  fall inside the original tied BF16 embedding/output tensor. Check the
  whole 508,559,360-byte tensor hash on both sides before use.
- The guest scans all 248,320 rows of 1,024 weights. Two disjoint
  4,096-byte regions of the same tensor lend their words alternately
  to avoid ever reading an active loan as an operand. The first loan
  is returned before its own weights are consumed. Each product updates
  one of two arbitrary Q32 words per exponent. Read both stripes, subtract
  their initial modular sum, assemble an exact signed sum in units of
  2^-266 and reverse the scatter. Only the 512 aggregate baselines per
  region are retained, with no original word snapshot in the guest.
- Match the CPU BF16 dot operands, including the existing native
  round-to-nearest-even conversion of the FP32 hidden state. Reject
  nonfinite operands and scan the entire output before hashing or greedy
  selection. [bins.h](bins.h) rounds an exact integer sum once to
  binary32. Native Phenom uses scalar double accumulation. Test both
  full vector identity and token identity. No precision reduction of
  model weights or cache.

## Gates and accounting

1. Require legacy stage and chain parity, the 41 to 42 leaf registration,
   mixed projections on two layouts, changed output under operand
   mutation, missing leaf refusal, malformed routes refused before
   stage zero, and immediate stop on dirty return. Synthetic live-protocol
   preflight must match all 64 oracle scores, reject stale parents,
   bad model binding, nonfinite input and missing undo.
2. Require 32/32 greedy IDs, input histories, hidden-state and converted
   operand digests, and decoded bytes equal to the independent reference.
   No alternate input after disagreement. Separately score the stricter
   gate of 32/32 full binary32 logit SHA-256 matches (7,946,240 entries).
   Report an agreement failure explicitly even if tokens match.
3. Require the first live matched write-disable intervention to reduce
   every score to zero and change the winning token. Require distinct
   intermediate tape witnesses for both loans, initial digest on every
   switch and return, an unbroken request/response chain, a direct final
   16,384-byte comparison and full tensor hash equality before closure.
   The controller checks the actual bytes. The saved record preserves the
   digests and per-step metadata.
4. Require no OOM or swap. Dedicated unprivileged, low-priority service
   with temporary access to KVM, one isolated 2 GiB guest with no disk,
   network or display. Require 12 GiB initial system headroom, stop on
   system pressure via the CatCAS supervisor. Charge the extra GGUF
   image in guest memory, native mapping, 993,280-byte score array,
   factor table, folded baselines, stacks, host evidence and KV. Model
   state evolves intentionally and closes on exit. Only the loans and
   tensor are checked for return. This is a finite correctness and
   dependence experiment. No speed, RAM reduction or full transformer
   catalysis claim.

## Offline build

From this directory, set `OUT` to managed disk scratch, `REGISTRY` to
the released AGS `knowability_bridge/v11_modular_core` directory and
`CPU` to the existing `build/catcas-cpu` directory.

```sh
python3 -IB ../native/link.py "$REGISTRY" "$OUT/kernel" --frozen
python3 -IB worker.py "$CPU" "$OUT/cpu"
gcc -std=c11 -O2 -Wall -Wextra -Werror test.c -o "$OUT/check"
python3 -IB test.py "$OUT/check"
```

The pinned source, object and image hashes identify the building
blocks. The CatCAS-only controller takes a manifest of relative binary
paths and SHA-256 hashes inside the private installation. Preflight
uses public fixture operands. Live contact claims a unique path before
opening the model worker, checks all files in the child again, and
seals the result even on a worker error.

## Outcome and offline review

Both gates passed. The [sealed record](../../../../../lab/qwen35-08b-v11-greedy32.json)
contains the full prompt, generated pieces, per-position score hashes,
loan witnesses, controls and process measurements. See [the checkpoint](../../../../../lab/CHECKPOINT.md#v11-full-vocabulary-generation-on-catcas)
for the generated text, costs and scope. The ID has been consumed.
For offline review from this directory use

```sh
python3 -IB verify.py
python3 -IB test_record.py
python3 -IB verify.py --rebuild "$OUT"
```

The last command also compares the four rebuilt ELFs and worker with
the deployed bytes. The verifier checks the observation hash, guest
seals, feedback sequence and native comparisons. Request checks, raw
score scans, the full tensor rehash and the direct tape comparison ran
live. The record contains digests of those large inputs and outputs.
Replaying their arithmetic from the archived hashes alone is impossible.
