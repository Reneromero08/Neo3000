# Guarded Qwen computation and the shared J-space test

**Neo3000 · CatCAS · 15 December 2026 · interim experimental record**

**The block-zero beta substitution passed on all 64 inputs.** The substituted
Qwen3.5-0.8B forward finished before the native comparison started. Every
pre-sigmoid gate word and every final hidden word matched the native CPU
result. Zeroing the gate changed all 64 final vectors.

**The six-step QKV chain remains unresolved.** The first guest rejected a real
operand range. A replacement passed public fixtures. CatCAS disconnected
after dispatch of the real comparison. The blinded J-space study has a frozen
protocol and unopened keys. It has no new transfer scores.

These are separate experiments. Neither the earlier J-space results nor the
gate substitution establish general communication, an autonomous decoder,
a compute or memory saving, or unbounded reuse.

## 1. Boundary and provenance

All paths below are relative to Neo3000. The experiment source directory
`G` is `tools/qwen35-small-probe/qtape/holo/guarded`. Prior work is in
`lab/V15.md` and `lab/JSPACE.md`. The historical runners remain unchanged.
The scientific records are in `lab/results.jsonl` and the files below.

| Question | Preregistration | Evidence | Decision |
|---|---|---|---|
| Does the guarded kernel preserve the V15 packets? | `7ebd791` | `3a78b0d` | All 300 matched |
| Does source-derived beta work before the native pass? | `5eb5d9c` | `7e23169` | Exact on both panels |
| Can the initial chain cover real weights? | `74980f2` | `15ac94c` | Rejected on the first call |
| Does the replacement match six native positions? | `eed6ac9` | Dispatch only | Unknown |
| Can a second implementation reproduce the guest? | `4698852` | Public fixtures only | Private replay pending |
| Can the same J frame answer new physical queries? | `775038d` | Protocol only | Unmeasured |

The port uses the Lab's V15.1 revision 2 lineage with the subsequent
guarded-feedback patch. The source snapshot includes local changes in the
Lab checkout. The upstream branch name alone cannot reproduce this build.
`G/manifest.json` binds 29 inputs, the adapter and three images to the two
Lab receipts. The OP57 source SHA-256 is
`95355d06ca2be90ccd427a4abc68656607490dfa53e73dcf39905215c858957b`.
The guest's registry reports hardening version 151. The V16 timing candidates
are outside this comparison.

The lossless HOLO archive SHA-256 is
`be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f`.
Inputs enter as continuous embeddings. There is no tokenizer, generated
text, vocabulary scoring, GPU or inference server in these trials. QEMU
uses a single TCG CPU, 128 MiB of guest memory and no display or network.
The CatCAS service runs at nice 12 with idle I/O, an 8 GiB hard limit,
6 GiB high threshold and zero swap. Admission requires more than 12 GiB
available, with repeated checks for more than 6 GiB. A unit's peak includes
the worker, verification and guest process within that cgroup. It is neither
whole-machine usage nor a memory-savings estimate.

## 2. Kernel and feedback

A registry comparison required the 57 original descriptors to be an
unchanged prefix of the 60-entry mixed registry. Addresses 155, 157 and
158 implement the NEO guard, projection and vote. Their receipt opcodes
remain 55, 57 and 58. Native OP57 uses the separate N571 interface.

For each native four-step recurrence, let D and F be the dense and
factored Q12 operators. At step t both take the same previously selected
vector. Select the complete dense row if **any** signed 32-bit word differs.
Hash each proposed and selected row as 32 little-endian signed words.
The unguarded path feeds its own output back and is checked separately.

| Fixture | Fallback mask | Selected dense steps out of four |
|---|---:|---:|
| A, hidden or exposed | 0 | 0 each |
| B and C, hidden | 0 | 0 each |
| B and C, exposed | 15 | 4 each |
| Coupled | 9 | 2 |

The seven cases reproduced 84 per-step digests and seven sequence digests.
Exposed B coordinate 7 was `790, 152, 29, 6` with selection and four zeros
without it. The coupled mask selects steps one and four. Ten of 28 steps
selected dense output. Both branches computed all 28 steps. Two additional
out-of-range packets were refused without a selected output. These fixtures
exercise numerical behavior and do not estimate a production fallback rate.

For the port, only the transport address at byte 12 changed. After checking
the new input digest the verifier substituted the old digest in the receipt
and required exact equality with its predecessor. An integer witness checked
row contents, tape snapshots, casts and endpoint commitments.

| V15 packet set | Programs | Rows | Planned refusals |
|---|---:|---:|---:|
| Controls | 11 | 35 | 2 |
| Sender | 48 | 384 | 0 |
| Receiver | 135 | 2,816 | 0 |
| Beta | 106 | 1,696 | 0 |
| Total | 300 | 4,931 | 2 |

All 311 boots, including two registries and nine native tests, matched the
expected initial and final SHA-256 of the full 16 KiB tape. These were
separate guest lifetimes. Packet replay generated no new neural predictions.

## 3. External-first Qwen beta

A 1,024-dimensional continuous camera input was normalized from the archive's
RMS parameters and rounded to BF16. The complete 1,024 by 16 beta projection
used five and four signed base-128 limbs. Twenty pairs per batch yielded
1,280 projection rows in 80 calls. The host verified partial integer products
and recombined them, with a 12 KiB classical snapshot per projection call.
The injected graph omitted the native beta multiply. It received the
reassembled FP32 tensor. Predictions and the zero-supply control were
sealed before the native worker ran.

| Input seed | Subjects | Gate differences | Final hidden differences | Hidden words changed by zero supply |
|---|---:|---:|---:|---:|
| 151557, reproduction | 32 | 0 / 512 | 0 / 32,768 | 32,768 / 32,768 |
| 15120817, fresh | 32 | 0 / 512 | 0 / 32,768 | 32,768 / 32,768 |

The old panel reproduced the earlier input, tap, gate and hidden digests.
The guard test subsequently used a native checkpoint. One-bit faults at
lanes 0, 8 and 15 produced 192 exact recoveries across the two panels.
All 64 clean rows were accepted. This measures detection and recovery
with a reference available. It does not establish recovery from mistakes
shared by the checkpoint and candidate.

| CatCAS job | Boots | Elapsed seconds | Peak bytes | Swap bytes | OOM events |
|---|---:|---:|---:|---:|---:|
| Guarded port | 311 | 130.479 | 235,094,016 | 0 | 0 |
| External beta | 98 | 152.501 | 1,681,678,336 | 0 | 0 |
| Initial chain refusal | 4 | unavailable | 184,262,656 | unavailable | unavailable |

Beta projection took 30.803 seconds including its verification path.
Each of the two worker instances requested 1,537,627,008 archive bytes
across 23,464 reads. The injected worker made 130 row calls and the native
worker made 70 including controls and checks. The 98 boots comprise two
registries, 80 projections and 16 guard calls. Restoration is included in
these times. There is no isolated restoration timer or matched speedup trial.
The recorded initial chain CPU time was 35.079 seconds, distinct from
elapsed wall time.

## 4. One guest across six positions

The private extension at address 161 preserves the 60 descriptors and
adds a single call per arm. Input comprises six known normalized BF16
positions, the complete 6,144 by 1,024 BF16 QKV matrix and 6,144 sets of
four FP32 causal coefficients. This branch runs in parallel with beta.
The projection, convolution with prior rows and SiLU share one guest
and tape across all six positions. The guest works in 96 independent
64-channel tiles. The host receives only the terminal neural tensor and
audit metadata. The Qwen continuation still runs on the CPU, including
the other projections and subsequent recurrent network.

The declared borrowed area is 1,536 words. Its original 6,144 bytes are
kept as a classical snapshot. The guest also reserves 196,608 bytes for
the maximum eight-position terminal buffer and 9,216 bytes for tile
digests. A six-position result contains 147,456 bytes before hexadecimal
serialization. Each full input packet occupies 12,693,600 bytes. There
is no claim of exclusive state custody. The endpoint is a causal sequence
of supplied observations, distinct from autoregressive decoding.

The three-bin design returned arithmetic error 1 on the first live packet.
The 16 KiB return check had passed before the controller raised. The
private packet's BF16 exponent fields reached 4 for the weights and at
most 129 for the inputs. The corresponding product scale can be at most
4 + 129 − 268 = −135 for that coefficient. The design stopped at −96.
This establishes an unsupported range. The diagnostic does not identify
the first offending instruction. The failure record is a manual transcription
of the journal, ticket and packet diagnostics. There was no emitted tensor.

The replacement emulates the scalar backend with binary32 products,
ordered binary64 additions, one final binary32 cast and gradual underflow.
It retains the original inputs, controls and exact-word criteria. The
13-boot synthetic preflight passed, with one full-width synthetic live
call and narrower controls. The offline C test additionally checks the
same 4,096-word host array after each of 48 successes and refusals under
undefined-behavior instrumentation. Neither can establish Qwen parity.

CatCAS acknowledged `neo-catcas-g-ieee` at 15:45:44 UTC on 15 December,
invocation `be8b0db7ea384e0184f3c49433d94e63`. The SSH connection then
became unavailable. The reason for the outage and the trial's result are
unknown. Inspect that invocation, the original ticket and any predictions
before further execution. Preserve a partial result. Never reissue the
same trial ID. On a sealed result, compare both six-position sequences,
all three ordered stage digests, terminal bytes, normalized taps, hidden
outputs and the registered interventions. Then use the separately
registered twelve-packet replay. A guard recomputes one corrupted tile
from source after a storage fault. A computation already wrong before the
first digest is outside this guard.

## 5. Shared J-space

The V15 reference had 197 and 202 correct signs out of 256 for the two
MiniLM encoders, versus 247 for a donor ridge and 256 for the raw sensor.
Those numbers motivate the stronger controls. They do not establish a
neural advantage.

`G/JSPACE.md` defines the seven prospective tests. Retain the original
three orthogonal maps and 32D frame. Add a 12-layer MPNet receiver with
relative attention. Give each model one pooled calibrated direction on
its final query slot. Use physical opposite questions with no axis-specific
scoring. Hold out signed single coordinates and signed two-axis mixtures
across two distributions. Protect reconstructed inputs using a second
tape seed and exact OP55 checks. Run null, rotated, swapped, crossed,
severed, late-entry, dense, donor and sensor controls. Mask the sender's
artifacts at the receiver. Commit both panels' predictions before opening
either key. Each panel has 64 matched pairs of subjects. The protocol
requires all 42 primary comparisons to pass Holm correction at 0.05 and
an eight-point minimum gap. Report 20,000 paired bootstrap intervals and
judge dense sign parity separately.

These receivers are related encoders, calibration is supervised, and
the queries are linear. An independent panel is a replication within one
laboratory and codebase. A positive result would support bounded transfer
under this protocol. The new calibration, predictions and scores remain
pending. No hidden evaluation panel has been generated.

## 6. Reproducibility

From the Neo3000 root, set `BRIDGE` to the pinned Lab knowability_bridge
directory. Use an empty managed disk payload for `TMPDIR` and one BLAS
thread. These checks invoke neither a VM nor a trained model.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
H=tools/qwen35-small-probe/qtape/holo
G="$H/guarded"
python3 -B "$G/verify.py"
python3 -B "$H/v15/verify_all.py"
for d in "$G" "$H/v15" "$H/jspace" "$H"
do
    python3 -B -m unittest discover -s "$d"
done
python3 -B "$G/check_words.py"
python3 -B "$G/check_chain.py" "$BRIDGE/v11_modular_core"
python3 -IB "$G/chain_build.py" "$BRIDGE" "$TMPDIR/guest"
python3 -IB "$G/worker_build.py" "$TMPDIR/worker"
```

The offline suite covers 93 tests across the four directories. The arithmetic
check compared 320,000 individual results and 512 BF16 dot products.
An isolated rebuild matched both archived executable hashes byte for byte.
The worker build also requires the pinned static libraries identified by
`G/worker_build.json`. The chain manifest is `G/chain_build.json`.
A digest is a custody and identity check. Public receipt verification
cannot independently reconstruct withheld raw packets. Those stay on CatCAS.

| Artifact in lab/ | SHA-256 |
|---|---|
| neo-guarded-port-20261215.json | `2143e21b8f5c0edbe906f4a18f17f9baec2f890e4830736aba2265e5e8ed43b2` |
| neo-guarded-beta-20261215-predictions.json | `d46d34398fdc4a9fe5444ebb8d408b786263e4829a888c8860384c8bed588619` |
| neo-guarded-beta-20261215.json | `fb4334fd7116a7172c43f840fadea6bfc16d60444cdacd5657a6d2edd651a3ef` |
| neo-guarded-chain-20261215.json | `b84b8730bd86d3d4c08198052a1fee0782bef01c80427029f871b3dd61256593` |

The corresponding Lab board records are `NEO-20261215153129`,
`NEO-20261215154526` and `NEO-20261215160258`.
