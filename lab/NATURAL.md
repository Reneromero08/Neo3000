# NEO ∞ on V16 · Natural cues and reversible storage

**15 December 2026 MST · CatCAS CPU · Qwen3.5-0.8B BF16 · OP164**

**Both registered gates passed.** With 32 live bindings and 8,192 writes,
perturbed observations selected **1,515/1,536** intended addresses.
The frozen receiver made **760/768** correct polarity decisions and
**734/768** correct image matches. Across all widths and delays, exact
cues changed **0/5,760** decisions from isolated decoding. Both incoming
tapes produced identical output words. Each of the 384 loans returned
its owner’s bytes.

**No clean-memory advantage.** The leaf saved projections of the owner
instead of an entire 8 KiB copy. At 32 addresses the projections alone
are the size of a compact 4 KiB value table. The table made identical
decisions using the same routing. Direct matching of the raw camera
inputs solved every tested address. The measured benefit is exact
restoration with unstructured Qwen cues and explicit storage rules.

![Address errors and outcome accuracy at the largest width and delay](neo-infinity-164-20261215.png)

[Preregistration](../tools/qwen35-small-probe/qtape/holo/natural/PLAN.md) ·
[Algebra and space bound](../tools/qwen35-small-probe/qtape/holo/natural/PROOF.md) ·
[All scores](neo-infinity-164-20261215-results.json) ·
[Post-opening diagnostics](neo-infinity-164-20261215-diagnosis.json) ·
[Offline replay](#offline-replay)

## What actually ran

The [preceding test](UNTAGGED.md) used four specially constructed keys,
queried two, and extended only four polarity scenes beyond 512 writes.
Here the [draw](neo-infinity-164-20261215-design.json) has 48 fresh
independent scenes. A camera renders two random strokes to a centered
4×4 unit image. Each scene contains 32 independent keys, another view of
each after adding independent centered noise of length 0.10 and
renormalizing, and 32 separately generated values. One pair in each
group of four values is an image and its negative. The other pair
contains two different images. The local key randomizes orientation.
These are synthetic image pairs, separate from the earlier handwritten
digits. Scores measure two-alternative vector matching.

1. The [encoder](neo-infinity-164-20261215-encode.json) processed 4,608
   shuffled observations and eight public reference checks through four
   frozen, HOLO-loaded Qwen blocks. Two integer implementations agreed
   on the 32D J projection. No tokenizer, token IDs, generation, fitting,
   server or GPU entered this experiment.
2. The [guest](../tools/qwen35-small-probe/qtape/holo/natural/natural.c)
   enrolls normalized J vectors rounded to signed Q13. It picks the
   nearest enrolled key by squared distance. The host supplies operations
   and numerical operands. The query carries no slot or write index.
   Routing is an explicit nearest-neighbor search. Storage spreads
   32 signed Q24 words over a binary code derived from two bit planes
   of the enrolled keys. This is a new memory algorithm using real Qwen
   input. The guest does not execute a native Qwen recurrent layer.
3. At widths 4, 8, 16 and 32, each stream first fills the slots with
   distractors. Half receive target values early and remain untouched.
   At width 32 these writes occupy positions 33–48. They survive
   **8,144–8,159 intervening writes**. The other half receive distractors
   and get their target values in the last 16 writes before each read.
   The two checkpoints use the same targets. No reset intervenes.
   Of 3,145,728 total writes on the two origins, 8,640 carry encoded
   messages and 3,137,088 carry generated interference. Only the real
   messages require exact-key write lookup. Distractors use the slot
   directly. The stream is not three million independent Qwen forwards.
4. The [tape worker](neo-infinity-164-20261215-tape.json) commits the full
   live tape before receiving the shuffled exact and perturbed queries.
   It swaps adjacent bindings in the actual cells, repeats the exact
   queries, undoes the swap and checks the prior digest. At termination
   it cancels each current value, requires zero logical reads, and hashes
   the incoming owner image before the outer fixture can be undone.
5. A [separate mixer](neo-infinity-164-20261215-mix.json) permutes all
   36,097 rows. The [frozen receiver](neo-infinity-164-20261215-decode.json)
   has no layout, source, keys, raw messages or taps. All 43,952 fitted
   entries and model hashes trace to the prior receiver. Reversing row
   order preserved every prediction. A second forward calculation
   differed by at most 2.23 × 10⁻¹⁶. This was single-custodian procedural
   blinding. A privileged operator could inspect the key, and a worker
   with operands could infer pair structure.

## Matched results

The two delays produced the same counts. Each row uses one origin.
Counts within a row reflect all 48 scenes. The widths use nested subsets
and the same queries. Repeats add no independent observations.

| Live bindings | Perturbed address | Polarity, exact | Polarity, perturbed | Image, exact | Image, perturbed |
|---:|---:|---:|---:|---:|---:|
| 4 | 190/192 | 96/96 | 96/96 | 92/96 | 91/96 |
| 8 | 380/384 | 192/192 | 191/192 | 182/192 | 180/192 |
| 16 | 760/768 | 384/384 | 382/384 | 369/384 | 365/384 |
| 32 | 1,515/1,536 | 766/768 | 760/768 | 741/768 | 734/768 |

### Primary tests at 32 bindings and 8,192 writes

| Measurement | Observed | 95% interval | Required |
|---|---:|---:|---:|
| Correct address under perturbation | 98.63% | 98.11–99.15% | ≥90% |
| Polarity | 98.96% | 98.31–99.61% | ≥75% |
| Image | 95.57% | 94.14–97.01% | ≥75% |
| Polarity loss versus isolated | 0.78 pp | 0.26–1.43 pp | ≤5 pp observed |
| Image loss versus isolated | 0.91 pp | 0.39–1.56 pp | ≤5 pp observed |

Each interval resamples 48 scene means, paired for loss, with 50,000
draws and seed 164016. In both panels all 48 scene means beat 50%.
Each prespecified one-sided sign test gives p = 2⁻⁴⁸ ≈ 3.55 × 10⁻¹⁵
against the .025 threshold, with positive bootstrap lower bounds. These
tests measure performance against chance. The
secondary linear readout achieved 750 and 694 correct perturbed decisions.
The exact-cue swap reduced the nonlinear result to 2 and 27 correct.
Constant output gave 50%. A separate scalar path confirmed 80,640 votes.

### Where the 21 misses occurred

The [exploratory replay](../tools/qwen35-small-probe/qtape/holo/natural/diagnose.py)
used the same saved observations after opening. Nearest neighbors on
the raw inputs missed zero addresses. On normalized 1,024D Qwen hidden
vectors they missed one. On floating-point J they missed 21 across
19 scenes. **Every Q13 route agreed with floating-point J**, including
each error. Thirteen misroutes changed a correct isolated decision to
an incorrect one. Eight still yielded the correct two-way decision.
No incorrect isolated decision became correct. A clean table with
identical routing matched every tape decision. Every exact read was
bit-identical to its Q24 target. Peak coordinate error versus J before
storage was 2.98023224 × 10⁻⁸.

This localizes an address-selection problem in the projected geometry
on this input population. It says little about language or semantic
reasoning. The comparison with the hidden state is exploratory and
costs 32 times as many coordinates as J. A fair follow-up must budget
the address representation and test a new draw.

## Restoration, implementation and cost

The V16.0 standard image at AGS revision
`46728c4ff32d2736611d71b59f57926fb26c7c10` rebuilt to the published
SHA-256 `1a457de58060a2ede72ba190d6a72b4a7459377a198e34ef0df51d8b67b31062`.
The [NEO build](../tools/qwen35-small-probe/qtape/holo/natural/guest.json)
adds one standalone leaf. Two builds produced identical ELF bytes.
Both images and a direct interpreter agreed on the complete 4,096-stage
OP60 trace. The earlier registry of 60 entries was preserved. OP164 is
entry 61. The inherited receipt field named guest pins the older harness
base. The fields release, module and attached identify the actual V16
images. No changes were made to the AGS kernel or deployed inference runtime.

* The owner adapter XORs an independent 8 KiB pad into the seeded guest
  before lending. Two pads were used, one per seeded origin, reused
  across batches. The leaf sees arbitrary occupied bytes. Its saved
  projections suffice for return regardless of origin. Host pads,
  serial records and source banks remain classical evidence. The adapter
  receives the pad again only after checking the loan returns.
* The [offline oracle](../tools/qwen35-small-probe/qtape/holo/natural/verify.py)
  rebuilt live and exchanged states, all serial digests, 768 checkpoint
  commitments and 1,105,920 words of output. A sanitized host build
  of the C leaf ran the same inputs with full byte and guard comparisons.
  [Commissioning](neo-infinity-164-20261215-commission.json) includes
  cancellation at write 257, a bit flip with a known inverse, dependent
  keys, a bad digest, an unknown write key and an out-of-range value.
  All six refused. This covers cooperative cancellation and the listed
  faults. It does not establish arbitrary crash recovery.
* Post-opening symbolic checks prove the binary identities for every
  owner and value bit assignment at each of the 192 enrolled key sets.
  A separate host-only test made one million writes and immediate reads
  plus 978 full sweeps. It kept one binding cold for 999,999 writes.
  A final deliberate logical change yielded a wrong value even though
  return succeeded. This is a negative control for relying on a final
  hash alone. The million writes were arithmetic tests outside the model.

| Space or cost | Measurement |
|---|---:|
| Total guest tape / active loan | 16,384 / 8,192 B |
| Active projections for 4, 8, 16, 32 addresses | 512 / 1,024 / 2,048 / 4,096 B |
| Leaf static allocation at every width | 6,720 B |
| Of which keys / row and dual masks / projections / routes | 2,048 / 512 / 4,096 / 64 B |
| Compact value table with same keys and route bytes at width 32 | 6,208 B |
| V16 router snapshot still reserved in kernel | 16,384 B |
| QEMU TCG guest, one vCPU | 128 MiB |
| Loan input / response traffic excluding outer fixture | 4,541,952 / 4,534,656 B |
| Encoder time and peak group memory | 202.59 s / 1,730,670,592 B |
| Tape time and peak group memory | 106.95 s / 91,574,272 B |
| Decoder time and peak group memory | 8.34 s / 261,877,760 B |

The table space is a layout calculation. Costs above exclude stack and
shared kernel code from the leaf figure. The standalone path leaves the
router snapshot reserved. The 37 tape-stage boots include five compatibility
boots. Commissioning took 13 boots. An [archive-name error](../tools/qwen35-small-probe/qtape/holo/natural/PREFLIGHT.md)
added five compatibility boots before the challenge. Total 55 boots.
The five sealed process groups recorded no swap or OOM events, with
8 GiB limits and 6 GiB high thresholds. No speedup was tested.

The leaf erases its static state. The guest processes and CPU model contexts
exit, discarding their allocator and transient state. The HOLO archive
stays read-only. No CUDA or persistent KV state participates. Evidence
files and host operands are retained. The exact return claim covers the
borrowed bytes. Overwritten messages are discarded. This establishes a
finite memory primitive and leaves the [NEO ∞ goal](CATCAS_KERNEL.md)
open.

## Offline replay

Use this checkout with its Git history, Python and NumPy 2.3.5. No
CatCAS connection, weights, guest or server is needed to verify the
committed evidence. A replay checks the recorded hashes and data.
It cannot independently attest what hardware a remote host ran.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
I=tools/qwen35-small-probe/qtape/holo/natural
python3 -B "$I/score.py"
python3 -B "$I/diagnose.py"
python3 -B "$I/test_scores.py" -v
~~~

For sanitized C replay, use a fresh managed disk-backed TMPDIR and
set KB to the pinned AGS knowability_bridge source root. This uses
OpenSSL and the local compiler. The one-use experiment stays closed.

~~~sh
for unit in host soak
do
  gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie -fno-omit-frame-pointer \
      -fsanitize=address,undefined -fno-sanitize-recover=all \
      -I "$KB/v11_modular_core" "$I/$unit.c" -o "$TMPDIR/$unit" -lcrypto
done
python3 -B "$I/test_leaf.py" "$TMPDIR/host" -v
python3 -B -c 'import sys;sys.path.insert(0,sys.argv[1]);import wire;sys.stdout.buffer.write(wire.inputs(wire.pilots()[0],32,0)[0][0].tobytes())' "$I" | "$TMPDIR/soak"
python3 -B - "$I" "$TMPDIR/host" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import verify, custody as c
m,r,h,b=c.verify()
key=bytes.fromhex(c.read(c.d.file("opening.json"))["key"])
blobs,_=c.d.sample(key)
print(verify.audit(c.scenes(b,blobs[1]),r,b,Path(sys.argv[2]).resolve()))
PY
~~~

For the guest build only, run the [compiler wrapper](../tools/qwen35-small-probe/qtape/holo/natural/build16.py)
with the AGS Linux Python, -IB, KB and a fresh immediate child of TMPDIR.
Compare its pins.json to the checked-in guest.json. Neither build wrapper
nor offline verifier launches a VM.

| Stage | Neo3000 commit |
|---|---|
| Plan, input hashes, encoder and V16 builder | a8a04a9 |
| Physical leaf, arbitrary pads and pilot | 142370e |
| Precontact archive binding | 42a8e91 |
| Tape records and frozen receiver service | 7a1b56c |
| Sealed predictions, oracle and analysis | a073719 |
| [Key opening](neo-infinity-164-20261215-opening.json) and primary results | 805cdc6 |
