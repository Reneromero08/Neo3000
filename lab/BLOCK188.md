# Qwen block 0 ran inside V16 on CatCAS

16 December 2026 Arizona · 17 December UTC · OP188 closed

**One complete Qwen3.5-0.8B decoder block ran in the guest.** Its
recurrent state on borrowed tape affected the next model computation.
The other 23 blocks and the feedback bridge still run on the host.
The ordinary implementation produced identical results. Zero whole
forwards were eliminated. No memory or speed advantage was measured.

## What crossed the boundary

The [contract](MISSION.md) fixed the public test before qualification.
Commit `7b89d01f12c57b7f0210464b55054dd38545f437` binds the artifacts,
sources, audit and machine-readable plan. The
[guest](../tools/qwen35-small-probe/qtape/holo/block/guest.c) receives
43,164,288 bytes of block weights from BF16 GGUF, owner data and controls
at boot. The model SHA-256 is
`cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5`.
Each step takes 1,024 FP32 inputs and returns 1,024 FP32 outputs plus
integrity witnesses. No tokenizer calls, text, token IDs, labels,
classifier, vocabulary projection or teacher output participate.

1. Guest software arithmetic performs RMS normalization, BF16 projections,
   four-tap causal convolution, SiLU, Q/K normalization, gated delta
   recurrence, gated normalization, output projection, residuals and SwiGLU.
2. The [CPU continuation](../tools/qwen35-small-probe/qtape/holo/block/build_cpu.py)
   builds its loop from layer 1. It receives the complete guest residual.
   Full model weights remain loaded. Omitting a host computation does
   not evict its weights. The native reference starts at layer 0 and
   independently runs only after the four candidate arms.
3. The [host](../tools/qwen35-small-probe/qtape/holo/block/catcas.py)
   starts each arm with the same public Gaussian input, seed 18803,
   divided by 64. It sends the preceding final normalized hidden vector
   divided by 256 back to the same guest for positions 1 and 2. The CPU
   model context and guest stay live for the three positions. No persistence
   across reboots or self-directed choice of the next operation was tested.

## What lived on tape

For each value row the guest decays state, reads its dot product with
the key, applies the beta-scaled prediction error along the key and reads
the updated row against the query. Both dot products read the volatile
loan. All 2,048 rows pass through that bank per step. In-place exchanges
alternate direction between steps. At the boundary exactly **16 rows**
remain there, one per head, with 128 FP32 entries per row. The guest
retains no second decoded copy of those rows in its spill array.

| State | Bytes | Location |
| --- | ---: | --- |
| Full GDN matrix | 1,048,576 | Sum of the next two rows |
| Live segment | 8,192 | First 2,048 words of the 16 KiB V16 tape |
| Remaining 127 segments | 1,040,384 | Ordinary guest RAM |
| Clean owner backup | 8,192 | Ordinary guest RAM |
| Convolution history | 73,728 | Ordinary guest RAM |

The owner is synthetic, seeded and padded. The guest XOR-encodes live
words against the original dirty bank, copies the backup back on exit
and removes the pad. Both SHA-256 checks cover the entire 16 KiB tape.
This uses clean restoration storage equal to the loan. The table excludes
weights, pad, working arrays, VM and host runtime allocations. The native
path is a working conventional substitute. A memory advantage would need
a separate workload and full accounting.

## Causal result

The live and different-owner trajectories each matched all 6,144 FP32
values of the native trajectory byte for byte across the two measured
boundaries and three positions. These are deterministic comparisons on
one qualification input. The coordinates are correlated. Avoid counting them as independent
trials. Position zero matched across arms. At position one every arm
received byte-identical input. Only the resident bank was perturbed.

| Position 1 versus live | Changed block outputs | Max absolute difference | Changed final values | Max absolute difference |
| --- | ---: | ---: | ---: | ---: |
| Erase logical bank | 1,024 | 0.00269923 | 1,024 | 0.161748 |
| Flip FP32 sign bits | 1,024 | 0.00550285 | 1,024 | 0.392104 |
| Different owner, clean replay | 0 | 0 | 0 | 0 |

Position two includes changed feedback after the intervention and cannot
isolate the bank alone. Recovery here means replay from the start with
a different owner. There was no in-place repair of corrupted state.
All four runs restored both owner and base tape. The service took 116.57 s
including the registry boot, four guest runs and native reference.
The cgroup peaked at 2,060,992,512 bytes under an 8 GiB limit with zero
swap, OOM or high-memory events. This is public numerical and causal
evidence. Meaningful task performance and general latent reasoning remain open.

## Failures retained

- V16 refused the first registry attempt before model execution. The
  original 4,096-word declaration crossed the reserved bus at word 4,000.
  The revised bank ends at 2,047.
- The [implicit-position run](neo-block-188-implicit.json.gz) at
  `d82e219` matched block 0 twice but diverged at the second final
  vector by up to 0.184210. The implicit allocator sizes positions by
  token count. The embedding path reads a separate position per rotary
  axis. See [batch construction](../src/llama-batch.cpp) and
  [the four-axis convention](../src/llama-graph.cpp).
  Both graphs now supply (step, step, step, 0) explicitly. The
  [same-input repeat](neo-block-188-explicit.json.gz) at `b6aafeb`
  matched exactly with the same guest. This identifies a concrete defect
  in the earlier interface. Treat earlier multi-position Qwen embedding
  results with implicit positions as provisional until independently
  replayed. No retrospective claim that every prior result changed.

## Offline verification

The [qualification receipt](neo-block-188-qualify.json.gz) contains
raw vectors, tape hashes and resource counters. Its decompressed SHA-256
is `28905360b19b5dad910f55c69234b1c9c4320f30ee393481158cf3042ccbcec6`.
From the NEO root run

```sh
python3 -IB -W error scripts/test_neo_mission.py
python3 -B -W error scripts/test_neo_draw_guard.py
python3 -IB scripts/neo_draw_guard.py --status
python3 -IB scripts/neo_mission.py status
```

The last command must refuse launch. The tests recover the frozen
contract directly from Git and reject tampered evidence. The audit checks
receipt consistency. It cannot independently attest a compromised host.
The CAT_CHAT architecture gap is the remaining host-dependent model path.
No successor is authorized by this record.
