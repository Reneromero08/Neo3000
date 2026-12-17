# Two tokenizer-free Qwen passes inside the V16 guest

CatCAS · 16 December 2026 Arizona / 17 December UTC · OP189

**Passed the [precommitted placement test](LOOP189.md).** In one guest
boot, Qwen3.5-0.8B executed all 24 blocks, normalized, returned its state
to itself through borrowed tape and executed the full stack again. The
host provided no model output or intermediate input. Both the live run
and clean replay under a second owner matched native Qwen at all 50 SHA-256
checkpoints. All 4,096 final bytes also matched directly. The common
qualification output digest was
`8c0638b45717758635b408441bd4a0e15aaf79e5704e7713a7e59441cd06c261`.

| Qualification receipt | First differing block in pass two, predicted / measured | Changed final FP32 words | Relative L2 difference | VM seconds |
|---|---|---:|---:|---:|
| [Live](neo-loop-189-live.json) | none / none | 0 | 0 | 372.75 |
| [Invert feedback signs](neo-loop-189-feedback.json) | 0 / 0 | 1,024 | 118.8683% | 375.86 |
| [Erase previous keys](neo-loop-189-keys.json) | 3 / 3 | 1,024 | 27.0959% | 375.84 |
| [Erase recurrent tile](neo-loop-189-recurrent.json) | 22 / 22 | 1,024 | 0.3692% | 371.62 |
| [Different owner](neo-loop-189-rescue.json) | none / none | 0 | 0 | 370.80 |

Relative L2 is the norm of the change divided by the norm of the native
final vector. All first-pass traces agreed. Every same-owner arm had the
same physical tape digest immediately before intervention. All five arms
returned the padded and base tape exactly by SHA-256. The different-owner
control was an independent clean replay. It did not repair corruption in
place. The three effects have different magnitudes even though all output
coordinates changed in each case.

The conclusion is causal reuse in this implementation on a public input.
No semantic quality, general reasoning or computational advantage follows
from this test. Both passes were executed. Zero passes were eliminated.

The five qualification jobs ran concurrently at nice 12 with idle I/O
priority. CatCAS isolated CPUs 2–5. After observing contention on CPUs 0
and 1, the operator assigned each active QEMU compute thread one CPU within
its existing allowed set. Live used 1, recurrent 2, keys 3, feedback 4 and
replay 5. This scheduling adjustment changed no guest data or control flow.
Only those threads were affected. All jobs exited. Per-service peaks were
2,249,613,312 to 2,262,949,888 bytes, with zero swap, high-memory events
or OOM kills. Timings include VM startup and weight hashing. These were
concurrent, differently scheduled jobs and are unsuitable for speed claims.

## Question and experimental boundary

Can the guest execute every block and produce its own next input while
the host provides no intermediate activation, decision or model service?
The [OP188 run](BLOCK188.md) still needed a separate host continuation
from layer 1 and a host feedback bridge at every step.

Here a pass starts with 1,024 continuous FP32 coordinates. It ends after
24 Qwen3.5-0.8B decoder blocks and final RMS normalization. Its endpoint
is the hidden vector used by NEO. There is no vocabulary head, text
generation, tokenizer, sample or token embedding lookup. The number of
passes and the feedback rule are fixed. The second pass consumes
the first normalized output divided by 256, the same rule as OP188.
It shares attention and recurrent history with the first pass.

## Five changes on the live path

1. **Weight access.** The host verifies the pinned BF16 GGUF and stages
   the exact 997,223,680-byte decoder and output-norm region starting
   at file offset 519,521,056. The guest hashes this range before
   computation. The model stores layer names in lexicographic order.
   The guest reads the tensor ranges in numerical layer order using
   [fixed offsets](../tools/qwen35-small-probe/qtape/holo/loop/loop.h).
   A single preloaded module fits in the 1,200 MiB VM. The 72 MiB unused
   prefix keeps weight bytes above the physical tape and kill area.
   There is no host page server. This consumes the entire weight region
   in guest memory and demonstrates no reduction in weight residency.
2. **Attention.** Blocks 3, 7, 11, 15, 19 and 23 have eight 256-wide
   query heads sharing two KV heads. The [guest implementation](../tools/qwen35-small-probe/qtape/holo/loop/attention.h)
   uses the two fixed four-axis positions (0,0,0,0) and (1,1,1,0).
   The sine and cosine constants are computed at build time from the
   frequency base and rotary dimensions. Keys and values use the native
   FP16 cache convention. The two-position specialization retains only
   the first position for reuse. The other 18 blocks use independent
   convolution histories and gated delta state.
3. **Complete stack.** The [recurrent kernel](../tools/qwen35-small-probe/qtape/holo/loop/model.h)
   and attention implementation use the same residual and SwiGLU path.
   Integer routines emulate the native floating-point operations. The
   [native reference](../tools/qwen35-small-probe/qtape/holo/loop/reference.py)
   retains each decoder output, uses explicit positions and has no
   dependency on guest output. Its model is loaded after the guest exits
   for qualification. A separate scalar compilation of the guest algorithm
   was used only for debugging the first public input.
4. **Feedback.** The [loop](../tools/qwen35-small-probe/qtape/holo/loop/loop.h)
   writes all 1,024 scaled coordinates to the occupied tape, clears the
   working vector and reloads the input from the loan. A 32-byte hash
   of each layer and normalized output stays inside until completion.
   No per-layer vector, score, weight request or action returns to the host.
5. **Verification.** The [controller](../tools/qwen35-small-probe/qtape/holo/loop/catcas.py)
   launches a headless, single-vCPU TCG guest with standard input closed,
   no NIC, monitor or default devices. The only inputs are the verified
   kernel and two boot modules. The request contains one vector,
   operator and intervention IDs, owner pad, seed and integrity metadata.
   After computation and tape restoration the guest returns digests,
   the second final vector and a receipt. The independent [offline check](../tools/qwen35-small-probe/qtape/holo/loop/audit.py)
   reconstructs the complete request and expected serial transcript,
   including byte counts and SHA-256, without importing the controller.

## Why the three interventions have different predictions

Between positions the guest has 18 logical recurrent tiles. Exactly one
is on the loan. The others are in a 17-slot ring. For recurrent visit
`t > 0`, the exchange slot is `(t - 1) mod 17`. A tile parked on changing
layers reappears 17 exchanges later. This preserves the active tile from
the preceding visit to that layer. Layer 22 is the last recurrent layer
before the feedback boundary. Its surviving tile covers value row 127
for heads 8 through 15. Clearing only this tile can first matter at
layer 22 of pass two. The first attention read of the saved keys occurs
at layer 3. Perturbing the feedback input can matter immediately at layer 0.
The [plan](LOOP189.md) fixes these predictions before the measurements.

## Working storage

| Component | Bytes | Backing |
|---|---:|---|
| Recurrent tile | 4,096 | Loan words 0–1,023 |
| First-position keys for all six attention blocks | 6,144 | Loan words 1,024–2,559 |
| One complete feedback vector | 4,096 | Loan words 2,560–3,583 |
| Clean owner copy | 14,336 | Ordinary guest RAM |
| Remaining 255 tiles per recurrent layer | 18,800,640 | Ordinary guest RAM |
| 17 parked tiles | 69,632 | Ordinary guest RAM |
| 18 convolution histories | 1,327,104 | Ordinary guest RAM |
| First-position values | 6,144 | Ordinary guest RAM |

The full V16 tape is 16,384 bytes. The 14,336 borrowed bytes are
XOR-encoded against the saved owner, a deterministic seeded and padded
test fixture. Return copies the clean owner back and removes the pad.
Two full-tape SHA-256 comparisons test these separate returns. Additional
storage includes the input pad, weights, temporary arrays, trace hashes,
kernel, virtual machine and native verification process. The clean copy
alone equals the loan. A conventional machine can execute this algorithm.
The study does not establish catalytic space complexity or a cost advantage.

## Reproducibility

The [artifact manifest](../tools/qwen35-small-probe/qtape/holo/loop/build_receipt.json)
records the pinned standard V16 build, extension, CPU graph, libraries
and inspected I/O sites. Two independent builds in managed scratch
reproduced both the guest ELF and CPU worker byte for byte. The
[linked-image inspection](../tools/qwen35-small-probe/qtape/holo/loop/inspect_guest.py)
follows direct calls and branches from the OP189 entry. All five reachable
port read sites poll the UART line-status register for transmitter readiness.
The other five sites transmit bytes. This check covers the inspected image
and entry path, with no claim of host attestation or general noninterference.

The [C self-test](../tools/qwen35-small-probe/qtape/holo/loop/test_math.c)
compares every finite half pattern with compiler conversion, checks a
deterministic binary32 sample and tests all 4,718,592 recurrent word
addresses across two passes. These checks supplement the model comparisons.
Two inputs cannot certify exact rounding at all possible activations.

* Bring-up contract `a98f157e515a3dad1d596afcf3e493e3b5baaee2`.
* Qualification contract `f95a5940f93c508d342ba7a4bf1ad9ebd1bbc2bf`.
* The [public bring-up](neo-loop-189-bringup.json) used seed 18900.
  The scalar algorithm, V16 execution and native reference agreed on
  all 50 checkpoints. The guest took 332.51 seconds including boot.
* Qualification uses a separate public seed 18903. No secret split or
  held-out task labels are involved. Checkpoints and coordinates are
  correlated measurements of a trajectory.

From the NEO root, verify the saved evidence without starting a model,
opening a connection or launching QEMU.

```sh
study=tools/qwen35-small-probe/qtape/holo/loop
python3 -IB -W error "$study/test_loop.py"
python3 -IB -W error "$study/audit.py" a98f157e515a3dad1d596afcf3e493e3b5baaee2 f95a5940f93c508d342ba7a4bf1ad9ebd1bbc2bf
python3 -IB -W error scripts/test_neo_mission.py
python3 -B -W error scripts/test_neo_draw_guard.py
```
