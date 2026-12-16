# NEO 177 · What the Feral compass recovered

16 December 2026 · CatCAS · One blind draw · Checkpoint 2

**Signed neighborhood retrieval replicated.** The frozen J reader made
881 more correct plane-sign decisions on independent images when combined
with three historical neighbors. On paid decisions the same change
lowered mean Brier loss by 5.36%. The tests for directional time order
and for superiority over arithmetic both failed. Keep the retrieval
result as calibration evidence. No deployment or catalytic promotion.

[Registered protocol](../tools/qwen35-small-probe/qtape/holo/feral/PROTOCOL.md)
· [All metrics](neo-infinity-feral-177-results.json)
· [Code](../tools/qwen35-small-probe/qtape/holo/feral/reader.py)
· [Previous decision experiment](DECISIONS176.md)

## What the result measures

Predict signs and agreements about an image whose orientation is hidden.
Every cue has four possible orientations. Buy one or two imperfect
reports before giving an answer probability for each of 64 questions.
Brier loss is the mean squared error of those probabilities, lower is
better. Each panel has 512 unique cues and 32,768 decisions. The sampling
unit is a scene of eight cues. Each policy spent 640 requests per panel,
including erasures. Neighbor lookup used only 248 previously answered,
unreflected calibration examples from 174. No held-out cue matched a bank row.

| Readout | Independent cues | Smooth trajectories |
|---|---:|---:|
| Frozen J | .212520 | .211423 |
| Frozen linear head | .223670 | .225554 |
| Same-bank affine ridge | .203229 | .199857 |
| Three neighbors alone, retaining frozen norm | .211017 | .200850 |
| Frozen plus global centroid | .209876 | .203593 |
| Frozen plus signed neighbors | **.201128** | **.196022** |
| Squared search | .202051 | .196190 |
| Permuted memory values | .222170 | .212093 |
| Adaptive gate without history | .202164 | .196548 |
| Full reader with recency | .202244 | .194828 |
| Full with wrong values | .220142 | .209263 |
| Reversed recency | .202353 | .195090 |
| Equal history weights | .202332 | .194820 |
| No gate, with history | .201213 | .193894 |
| Q14 arithmetic on matched reports | .067457 | .063488 |
| Exact arithmetic on matched reports | .067465 | .063457 |
| Exact arithmetic buying its own reports | **.065212** | **.062155** |

The J methods and matched controls all used the frozen J buyer's reports.
Each received only the allowed reports by code. The two policies shared
a trusted paid service. Removing either policy's readings left the other
unchanged. The exact reader has direct access to the raw cue and the
known observation law. Its optimal policy enumerates the same feasible
menu under the same price. Given the evidence, the true conditional mean
minimizes expected squared loss. Variance decomposition and separate
enumeration over all four worlds and four potential erasure patterns
agree to within 1e-12. The tiny sample win for Q14 on independent matched
reports does not overturn that expectation. Q14 and raw differed on
three paid predictions across both panels.

## Which claims survived

Three prespecified conjunctions used one-sided paired exact sign tests
at .05/3 with ties excluded. Intervals below are descriptive 95% paired
scene bootstrap intervals, 20,000 resamples. Gains are baseline minus
candidate loss. Scene signs and mean differences answer distinct questions.

1. **Replication passed.** On independent cues the signed mix beat
   frozen J in 50/64 scenes, gain .011392 [.008568, .014251],
   p=3.53e-6. Against the permuted bank it won 57/64, gain .021043
   [.017482, .024604], p=3.82e-11. Both cleared .005. The wrong bank
   uses a Q19-rounded mean. This contrast also includes that rounding.
   First-view plane signs improved from 17,654 to 18,535 of 24,576,
   correcting 2,245 and breaking 1,364. Paid accuracy rose from 65.35%
   to 68.08%. Ten-bin calibration error worsened from .0108 to .0295.
   The 174 probability calibration stayed frozen throughout.
2. **Temporal order failed.** On trajectories, full beat gated with
   no frame by .001720 [.001010, .002466], 47/64 wins. Its gain over
   reversed weights was .000262 [−.000087, .000596], p=.030. Against
   flat weights it was −.000008 [−.000214, .000188], p=.084. Neither met
   the .001 mean threshold. Nearby context was useful. This experiment
   cannot distinguish the proposed directional weighting from smoothing.
3. **Arithmetic superiority failed.** Full lost every scene against
   both exact readers in each panel. Optimized arithmetic certified
   23,881 and 24,422 unanimous decisions with zero errors. Averaging
   over all worlds and erasures gives independent-panel expected loss
   .201648 full, .067600 matched and .065455 optimized. On trajectories
   the corresponding risks are .196779, .065139 and .063812. Changing
   purchases alone cannot close this gap.

### What the controls add

The fixed .159 third-cosine test admitted every cue. The adaptive gate
calibrated on leave-one-out bank neighborhoods admitted 425/512 and
446/512 at cosine .427701 and concentration .621582. It rejected some
reads without improving average loss. The .159 arm tests a threshold
analogy in J32. The original daemon used a different memory-update process.
Signed search beat squared search by .000923 in the independent panel
with 35 tied scenes. The difference shrank to .000168 on trajectories.
These secondary comparisons do not establish a universal direction law.

The simpler ridge map shares the same 248 pairs. The independent signed
advantage over ridge was .002101 [−.001800, .006152], 34/64 wins.
The current evidence isolates useful information relative to the frozen
receiver and to shuffled values. It leaves open whether the retrieval
table is worth its storage over compact arithmetic on J alone.

## Live V16 evidence and costs

The four-block CPU Qwen3.5-0.8B HOLO path ran 1,024 cues and eight
reference calls without tokens, vocabulary, server or receiver updates.
The frozen projection and 43,952-entry receiver witnesses had maximum
absolute differences 3.82e-8 and 2.23e-16 or less. Each scene started
without earlier scene history. The only temporal state used at a position was
up to three earlier unit directions and their J keys.

The first service used five OP166 epochs inside each loan. The guest
returned the cue, then three selected Q19 memories and a wrong mean.
The host ranked bank keys, prepared the tables, encoded and decoded.
The signed arm consumed the three returned rows. The control changed
hypotheses on all 1,024 cues. Each response was sealed before the last
null hop. The paid stage used one epoch per loan. System journals
matched all 256 scene seals. The independent wire replay checked all
768 epochs, intermediate occupied-state hashes, 256 inner returns and
32 whole 16 KiB tape returns. Each 8 KiB occupied owner served eight
loans. Both services exited without high, max, swap or OOM events.

| Resource | First stage | Paid stage |
|---|---:|---:|
| Service wall time, seconds | 159.8 | 18.2 |
| Peak cgroup bytes | 1,773,641,728 | 120,209,408 |
| Scientific boots plus compatibility boots | 16 + 10 | 16 + 10 |
| Serial input bytes in loans | 5,546,496 | 1,434,112 |
| Serial output bytes in loans | 1,029,504 | 209,280 |

The keys and values alone cost 79,360 bytes in host arrays, before
normalization, model weights, staging, the ridge control or bookkeeping.
Five staged 32×32 int32 tables take 20,480 bytes. HOLO streamed
1,537,627,008 bytes in 23,464 requests. Forward replies including
diagnostics carried 1,166,676,000 bytes. Encoding took 53.654 s in
the timed callbacks. Reader, ranking, controls and planning sections
took 2.071 s and an extra exact planning pass took .065 s. These partial
timings exclude setup and transport. The seven durable evidence files
occupy 8,348,788 bytes. Host payloads, predictions and activations
were retained. Ordinary dictionary replay matched the guest. No speedup,
memory saving, exclusive tape custody, general language transfer or
unbounded computation follows.

## Custody and independent replay

Protocol ca35c98 → design 2619aa1 → first 44dfd2d → paid 26fda8c →
opening e439167. The trusted local steward withheld opening keys from Git
and the remote prediction services until the two seals were committed.
Supplemental recount and mutation tests are outside the frozen scorer.
The scorer regenerates the committed results byte for byte. A separate
implementation verifies nearest distances, gating, temporal directions,
all paid forecasts and integrated losses. Five altered records and 256
single-ULP forecast changes failed verification. The sealed results hash
is `7e108f5495ba91a3f4ec1ee81d299ce287ebfdf47399da687d9bf8debe272d19`.

With the Git history and NumPy 2.3.5, run offline from the repository root.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd tools/qwen35-small-probe/qtape/holo/feral
python3 -B test177.py
python3 -B judge177.py
python3 -B audit/recount.py
python3 -B audit/tamper.py
~~~

**Next test.** Freeze training-only calibration for each candidate and
compare signed retrieval with storage-matched ridge and kernel regression
on an independent J-only transfer. Retain the exact raw ceiling. Test
temporal order on pairs sharing a history multiset with different
predictive order before attributing gains to direction.
