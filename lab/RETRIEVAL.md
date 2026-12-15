# Can Qwen retrieve a value from a persistent state?

**Neo3000 • CatCAS • 15 December 2026 • Qwen3.5-0.8B BF16 • Frozen J receiver**

**Direct retrieval failed.** The original [Q38 experiment](INERTIA.md)
measured how long a disturbance lasted. This study asked for the
specific value associated with one of two addresses. Qwen and its
unchanged receiver selected the right polarity on **268/512** queries
and the right handwritten image on **246/512**. Neither result clears
chance with the registered tests. Exchanging only the first recurrent
state changed all 1,536 downstream hidden vectors, without a reliable
accuracy benefit.

The earlier 16×16 directional update loses polarity by construction.
A different 16×16 update with explicit keys and values solved every
addressed trial. The choice of update matters even at a fixed matrix
size. This study gives no basis for a neural advantage over that control.

![Access at write and query time, plus uncertainty on the delayed task](neo-q38-recall-20261215.png)

[Registration](../tools/qwen35-small-probe/qtape/holo/retrieval/PLAN.md)
· [Blind predictions](neo-q38-recall-20261215-outputs.npz)
· [Per-frame results](neo-q38-recall-20261215-results.json)
· [Separate trace test](#can-the-isolated-state-carry-a-matchable-trace)
· [Offline verification](#offline-verification)

## Which value belongs to this address?

A frame contained two new random orthonormal addresses A and B, two
values X and Y, and a third orthogonal probe N. The eight continuous
observations were A, X, B, Y, three interfering observations, then
one of A, B or N. For the other history we exchanged only X and Y.
The two histories require opposite answers to the same query.
A cue-independent output cannot satisfy both addresses. A function of
the current observation alone cannot satisfy both histories.

The two *panels* had 64 independent frames each. The polarity panel
used an image and its sign reversal. The image panel used two images
with different digit labels. An image was reduced to sixteen 2×2 block
means, centered by its own mean, then unit-normalized. The task was
choosing one of the two possible values. No digit label or token ID
entered Qwen. Recognizing the correct image of a pair is a narrower
test than classifying ten digits or recovering language.

Each history had two interference conditions. The three intervening
unit vectors shared a component of magnitude 0.6 either along the
randomly oriented image difference or perpendicular to it, with
matched 0.8 components in orthogonal directions. Their Gram matrices
matched. The final probe and the entire continuation were identical
across assignment swaps within a condition. Energy and the relative
frequency of each answer were fixed.

We used the [UCI optical handwritten digit collection](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)
by E. Alpaydin and C. Kaynak, distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
in the same scikit-learn copy as the [earlier Lab study](RELAY.md).
The two main panels used 192 distinct source images. The new bindings,
interference, queries and scoring split were sampled for this trial.
The receiver's historical calibration used synthetic anchors. No
claim of new writers or a previously unseen public dataset.

## How the readout was kept blind

1. Commit [design and input digests](neo-q38-recall-20261215-design.json)
   with the criteria in revision 9e67cde. Retain the key, image IDs
   and scoring labels at the local custodian.
2. On CatCAS, pass the continuous camera through four blocks of the
   same lossless HOLO model. The capture process could see the inputs,
   including their structure, and had no access to the receiver weights.
   Project the 1,024-dimensional hidden stream into 32-dimensional J
   with [one scale per position](neo-q38-20261215-row.json). Randomly
   permute the 4,608 vectors before delivery.
3. A [separate masked service](neo-q38-recall-20261215-decode.json)
   received the anonymous vectors. It could not open the model, stimulus
   file, sender calibration, native history, hidden arrays or permutation.
   All 43,952 stored entries of the [original receiver](neo-janchors-20261215-fit.json)
   stayed read-only. Digests were checked before and after. No fitting,
   label-dependent centering, query-specific weights or search.
4. Commit the evidence and scoring code in 4bc791c before
   [opening the key](neo-q38-recall-20261215-opening.json). Both
   histories and both interference conditions are scored for every
   frame. No best-of selection. The capture and scoring code have a
   common author. This is a procedural blind, not an independently
   administered trial.

The scorer picks the unit candidate with higher dot product against
the reconstructed 16-vector. An absolute margin at most $10^{-10}$
counts half. Single-example answers use no comparison to another trial.
The second implementation recomputed dot products by exact rational
conversion of all stored floats. It agreed on every reported frame
total across 18,432 scored predictions. Arithmetic checks cover the
saved quantities, without claiming exactness for the network itself.

## Results at the fixed decision boundary

| Measurement | Polarity | Handwritten image |
|---|---:|---:|
| Isolated value, no history | 256/256 (100%) | 230/256 (89.84%) |
| At the write itself | 474/512 (92.58%) | 406/512 (79.30%) |
| A or B queried after interference | 268/512 (52.34%) | 246/512 (48.05%) |
| Both addresses right in the same history | 68/256 (26.56%) | 48/256 (18.75%) |
| First recurrent matrix exchanged | 253/512 (49.41%) | 262/512 (51.17%) |
| Frozen linear J readout | 265/512 (51.76%) | 251/512 (49.02%) |
| Most recent value, neutral probe N | 124/256 (48.44%) | 132/256 (51.56%) |
| Original 16×16 overwrite times the cue | 256/512 (50%) | 265/512 (51.76%) |
| Signed 16×16 key–value memory | 512/512 (100%) | 512/512 (100%) |
| Raw camera inverse plus key lookup | 512/512 (100%) | 512/512 (100%) |

A single independent unit was a frame, not one of its eight keyed
answers. Use the paired accuracy difference in percentage points,
99.1667% percentile intervals from 60,000 frame resamples, and exact
one-sided sign tails omitting ties. The prospectively required accuracy
was 55% plus positive interval lower bounds and $p<.05/6$ for each
of the following contrasts. Singletons also had to exceed 75%.

| Panel and comparison | Difference [interval], points | Positive / negative / tied | p |
|---|---:|---:|---:|
| Polarity vs chance | +2.34 [−1.17, +6.05] | 18 / 11 / 35 | .1325 |
| Polarity vs overwrite | +2.34 [−1.17, +6.05] | 18 / 11 / 35 | .1325 |
| Polarity vs exchanged state | +2.93 [−4.10, +9.77] | 23 / 16 / 25 | .1684 |
| Image vs chance | −1.95 [−5.47, +1.37] | 14 / 20 / 30 | .8853 |
| Image vs overwrite | −3.71 [−8.40, +0.98] | 14 / 27 / 23 | .9862 |
| Image vs exchanged state | −3.13 [−7.62, +1.17] | 12 / 19 / 33 | .9252 |

The neutral-probe recency test also failed in both panels. The
polarity interval admits some positive benefit. Failure to establish
the effect does not establish that every possible benefit is zero.

## The state changed. Did that help?

The [worker](../tools/qwen35-small-probe/qtape/holo/retrieval/branch_build.py)
saved both full seven-step prefix caches. Before each probe it restored
a prefix and serialized it again for exact comparison. For the intervention
it replaced only the 262,144 FP32 entries of the first gated delta memory
with the opposite assignment's memory. The rest of the recipient state,
later layers, probe and three-row convolution history were held fixed.
The [capture](neo-q38-recall-20261215-native.json) also checked eight
public reference positions and 16 unbranched, restored and self-swap
triples. At every fork, first-state bytes matched the donor's
corresponding natural result and final convolution bytes were identical.
No off-manifold transplant is guaranteed to preserve downstream
compatibility. The contrast tests this specific substitution.

For polarity, perpendicular interference left a **1.308×** larger
angular separation between assignments at the last step [1.199, 1.422].
Accuracy changed by −0.78 percentage points [−6.25, +4.69]. For images
the angular ratio was 1.013 [0.928, 1.101], with accuracy change +1.56
points [−3.91, +7.03]. These are secondary paired 95% intervals.
This comparison separates sensitivity to the past from using it correctly.

## What the small memory can and cannot know

The earlier rule is
$$
M_t=0.8M_{t-1}(I-0.5k_t k_t^T)+0.5k_t k_t^T.
$$
Replacing any observation $k$ with $-k$ leaves the entire update
unchanged. By induction, the polarity histories are indistinguishable
from **all** 256 final entries. Every one of the 128 matched contexts
collided. With a balanced swap and no side channel the ceiling is 50%.
On the image panel all 128 pairs gave distinct matrices. An observer
given both possible histories can simulate them and identify the correct
assignment exactly. The 51.76% result for the simple read is not a limit
on the information retained in those matrices.

A stronger control takes the same input with explicit address/write
boundaries. On each pair it applies
$$
K'=0.8K+0.5(v-0.8Kk)k^T.
$$
With orthogonal keys, querying $Kk$ yields the associated value times
a positive scalar. This control costs 256 stored numbers, plus a
temporary address and knowledge of the write protocol. It does not
overwrite on unmarked distractors. A separate control inverts the raw
camera linearly, then uses the address to select a stored value. Both
are protocol-aware positive controls. Neither received the answer label.
Qwen was given the stream alone and no training on this convention.
The 100% scores establish solvability, not equal prior knowledge.

## Can the isolated state carry a matchable trace?

After the first opening we checked whether output differences pointed in
the same direction across interference conditions. Concatenating all three
probe outputs, the two-assignment matching rule agreed on 40/64 polarity
and 44/64 image frames. Subtracting the state-swapped result gave 41/64
and 40/64. We also inspected per-probe and J variants. These were
exploratory comparisons on spent data. The recipient history itself still
contained the two original writes.

A [separate registration](../tools/qwen35-small-probe/qtape/holo/retrieval/TRACE.md)
fixed one controlled follow-up before a fresh capture. It used 96 source
images disjoint from the first 192. For each polarity frame we created a
third recipient cache containing unrelated random writes. We restored
that identical cache before each probe, transplanted only the first GDN
state from one donor at step seven, then queried the original receiver.
The recipient uses the corresponding interference condition. Within
condition, donor order can affect the readout only through the transplanted
matrix. The [audit](neo-q38-trace-20261215-audit.json) reprojected all 1,728
hidden vectors. On 48 scheduled spot checks the post-query first state
matched the actual donor exactly. All 576 paired frozen probe outputs
changed when donor assignment changed. The unchanged recipient contributes
one common null per probe, duplicated for scoring.

The custodian randomized the assignment order separately for each
condition. For each frame take the difference of the two 48-dimensional
vectors formed by concatenating the three readouts in the same probe order.
Choose the pairing across interference conditions by the sign of the
inner product of those two differences. This minimizes the sum of paired
squared distances. Both alternatives are present on **both** sides.
That is more information than a single delayed query has. Commit 148f03b
sealed the predictions before the [second opening](neo-q38-trace-20261215-opening.json).

| Method | Correct matches | Accuracy [95% interval] | Exact one-sided p |
|---|---:|---:|---:|
| Registered frozen nonlinear readout | 48/96 | 50.00% [39.58, 59.38] | .5406 |
| Frozen linear comparator | 59/96 | 61.46% [52.08, 70.83] | .0158 |
| J before readout | 57/96 | 59.38% [48.96, 68.75] | .0411 |
| Unchanged recipient or original matrix | 96 ties | 50% | 1 |
| Signed key–value or raw lookup | 96/96 | 100% | $2^{-96}$ |

The [registered primary test](neo-q38-trace-20261215-results.json) failed
its 60% threshold, interval and sign criteria. The linear result is a
lead only. We did not designate it as the primary endpoint. Among 27
discordant assignments the linear head alone won 19 and the nonlinear
head alone won 8 (post hoc two-sided exact McNemar $p=.05224$). Matching
**one** test item at a time to two references reached 51.56% with the
nonlinear head and 54.17% with the linear head. Reversing the
reference direction gave 54.17% and 51.56%, respectively. These checks
give no supported claim of independent value recovery.

## Precision, resources and boundaries

| Check | Direct retrieval | Isolated trace |
|---|---:|---:|
| Qwen positions, including controls | 7,208 | 5,816 |
| Decoded vectors per numerical path | 4,608 | 1,728 |
| Independently reproduced integer J coordinates | 147,456 | 55,296 |
| Maximum absolute integer vs dense J error | 2.091 × 10⁻⁷ | 1.371 × 10⁻⁷ |
| Maximum independent decoder discrepancy | 5.56 × 10⁻¹⁶ | 3.34 × 10⁻¹⁶ |
| Integer vs dense decision changes | 0 | 0 |
| Peak capture service memory | 1,886,531,584 B | 1,772,367,872 B |
| Capture wall time | 429.2 s | 306.0 s |

The [first replay](neo-q38-recall-20261215-audit.json) checked 3,072
terminal hidden digests, all message projections and their permutation.
Both studies used a second decoder with a different SiLU arithmetic path,
plus reversed message order. Output order checks were byte-exact.
The trace matching decisions were independently checked in exact
rational arithmetic. The 26-step [engineering pilot](neo-q38-recall-20261215-engineering.json)
was separate. An SSH interruption during the first capture required
no restart, substitution or new sample.

The model was Qwen3.5-0.8B, lossless HOLO BF16 archive
**be347e453843b63d8674d81a49689db5d53bd9b5e3773940a1f2357bb57a7f9f**.
The frozen receiver package was
**158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1**.
All services ran on CatCAS under the restricted CPU account with
6 GiB high, 8 GiB hard, zero swap, reduced priority and no network in
the worker namespace. No recorded memory-limit event or OOM. No GPU,
server, tokenizer, generated tokens, vocabulary projection or QEMU
guest. Caches, interventions and host arrays were ordinary memory.
Full prefix restore was checked by serialization. Working buffers and
model instances closed at process exit. The receipts are evidence of
this instrumented program's observations, not independent hardware
attestation. No memory savings or new catalytic-resource claim follows.

## Offline verification

Use Python 3 with NumPy 2.3.5 on the recorded Linux environment. From
the Neo3000 root point DIGITS at the original compressed scikit-learn
file with SHA-256 **09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22**.
The location below uses the local Lab environment. No service, model
load, guest or network is needed.

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
R=tools/qwen35-small-probe/qtape/holo/retrieval
DIGITS=../agent-governance-system/.venv-linux/lib/python3.14/site-packages/sklearn/datasets/data/digits.csv.gz
python3 -IB "$R/test_retrieval.py" "$DIGITS"
python3 -IB "$R/check_decisions.py" "$DIGITS"
python3 -IB "$R/test_trace.py" "$DIGITS"
~~~

Both openings are now public and all scored samples are spent. Replay
reconstructs the inputs, tests collision and evidence constraints, and
scores the committed predictions. The private hidden banks remain on
CatCAS. Exact fresh neural replication would need another registration.

**Next discriminating test.** Use a fresh split with a fixed, explicit
write/read protocol. Compare a query-conditioned representation
against the already frozen singleton decoder and protocol-aware 16×16
signed memory. Require successful single-query selection on unseen
addresses and payloads. The exploratory linear comparator warrants a
separate confirmation if reference-assisted matching is itself useful.
