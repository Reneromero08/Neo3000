# Q38 · Direction-dependent persistence in a Qwen recurrent state

**CatCAS · 15 December 2026 · Neo3000 · Synthetic continuous observations**

A perturbation transverse to a straight input trajectory retained **50.8%**
of its initial angular displacement after four more observations. Along
the trajectory, **32.1%** remained. The ratio was **1.584** on 24 new
independent frames, with a paired 98.33% interval of **1.301–1.908**.
Raw state distance gave **1.474** [1.268, 1.711]. Both the path leading
to the perturbation and the continuation contributed.

The initial hypothesis predicted *weaker immediate response* across the
path. It failed. A delayed difference emerged during exploration and
then passed a separately registered experiment. A small memory rule
without learned parameters also produced a similar difference. The
observations establish path-dependent retention in this recurrent block.
Semantic meaning, a conserved quantity, cross-model invariance and a
physical law remain unestablished.

![Angular retention and corrected confidence intervals](neo-q38-cross-20261215.png)

[Original registration](../tools/qwen35-small-probe/qtape/holo/inertia/PLAN.md)
· [Original results](neo-q38-20261215-results.json)
· [Follow-up registration](../tools/qwen35-small-probe/qtape/holo/inertia/PERSISTENCE.md)
· [New results](neo-q38-cross-20261215-results.json)
· [Compact controls](neo-q38-cross-20261215-controls.json)
· [Replay](#replay)

## 1. Observed paths and Q38

The FORMULA reference is `baselines/v2/q38_noether/README.md` and its
v1 review `baselines/v1/verification/phase_3/verdict_3_Q38.md`. Building
a great circle and verifying its geometry checks the construction. Here
we imposed the path only at the **input**. We measured the internal
trajectory without interpolating or smoothing its states.

The [worker](../tools/qwen35-small-probe/qtape/holo/inertia/build.py)
reads the live, synchronized 262,144 FP32 entries of the first gated
delta state and the 1,024-wide hidden stream after four Qwen3.5-0.8B
blocks. Input consists of 16-dimensional unit observations mapped by
the existing continuous A camera. We loaded lossless HOLO BF16 weights on
the CatCAS CPU. No token IDs, tokenizer calls, language head, sampling,
inference server or GPU. The state resets between sequences. Eight public
positions matched the reference exactly and four complete sequence
repeats matched byte for byte. All three pre-pulse steps agreed across
arms. Post-convolution SiLU returned to the exact clean bytes at position
eight. The recurrent state could still differ there.

For normalized states $a,b$, define $t=\arccos(a^Tb)$,
$s(t)=t/\sin t$ with $s(0)=1$, and
$L(a,b)=s(t)(ab^T-ba^T)$. A constant speed can hide a changing
plane. We therefore measured
$\|L(b,c)-L(a,b)\|_F/\sqrt{2}$. Its square is
$t_{ab}^2+t_{bc}^2-2s_{ab}s_{bc}[(a^Tb)(b^Tc)-a^Tc]$.
A matched-speed small-circle test distinguishes it from speed change.

| First recurrent state | Mean speed | Mean change in L | Mean absolute speed change | Change in L after shuffling |
|---|---:|---:|---:|---:|
| Primary | 0.24163 | 0.17682 | 0.08638 | 1.42593 |
| Half scale | 0.19771 | 0.15747 | 0.09069 | 1.10344 |

Shuffling also changes speed. This is a descriptive temporal control.
The clean trajectories bend while being driven. There is no observation
of free motion. The input camera and the network need not preserve angles.

## 2. Matched perturbations

The [design receipt](neo-q38-20261215-design.json) predates model contact.
Each isotropic frame supplies an orthonormal triple $x,u,v$ and two
eight-position trajectories crossing at $x$ on step four. Use a clean
arm and the same four pulses $x\cos\delta\pm w\sin\delta$ with
$w=u,v$ in both histories. The same pulse switches roles between
histories. All future observations within each history are identical
across arms. Twelve discovery frames were followed by 24 primary frames
(step 0.20 rad, pulse 0.12 rad) and 24 half-scale frames (0.10, 0.06).
The two scales also differ in frame draws. This comparison does not
isolate dose. We kept labels and keys local, randomized delivery and
locked all roles in commit `66f06d6` before [opening](neo-q38-20261215-opening.json).
The numerical inputs make some geometry inferable. Concealment was procedural.

## 3. Directional response at onset

Use $p$, the normalized clean state at step three, as the velocity
origin. For a state $y$, define
$v_p(y)=s(\arccos(p^Ty))(y-(p^Ty)p)$. Gain is the mean over signs of
$\|v_p(y_\pm)-v_p(y_0)\|/\delta$ at step four. Its reciprocal is
an operational resistance in input radians per radian of response.
Within each frame average the two histories' log parallel/transverse
gain ratios. The hypothesis requires a geometric ratio **above one**.
A second measurement uses the direct clean-to-pulse angle.

| Panel | Parallel gain | Transverse gain | Resistance, parallel / transverse | Gain ratio [95% interval] | Positive frames | One-sided p | Direct ratio [95% interval] |
|---|---:|---:|---|---|---|---:|---|
| Primary | .37078 | .37638 | 2.697 / 2.657 | .9851 [.9591, 1.0119] | 9/24 | .9242 | .9875 [.9614, 1.0142] |
| Half scale | .36800 | .37708 | 2.717 / 2.652 | .9759 [.9650, .9864] | 6/24 | .9967 | .9766 [.9658, .9870] |

The gates required positive lower limits on log effects and p below .025
on both measures in both panels. Neither panel passed. The smaller
experiment leaned the other way. We did not reverse the registered test.
Frames are the independent units throughout. Intervals use 30,000 paired
frame resamples per panel. Sign tails use exact binomial probabilities,
omitting ties. An independent PSD square-root reconstruction from the
[Gram records](neo-q38-20261215-qwen.json) reproduced every frame log
effect within $2.3\times10^{-12}$. The memoryless input control
returns an exact direct ratio of one even when the choice of log origin
introduces a small apparent velocity difference.

## 4. Recovery and the new factorial test

Mean transverse angles in radians, relative to the clean arm at each step,
were as follows. The final column is a geometric mean of paired ratios.

| Panel | 4 | 5 | 6 | 7 | 8 | Final / initial [95% interval] |
|---|---:|---:|---:|---:|---:|---|
| Primary | .04958 | .04831 | .03443 | .03267 | .02505 | .506 [.467, .550] |
| Half scale | .02407 | .02400 | .01693 | .01581 | .01165 | .454 [.401, .509] |

The registered upper limit below .50 failed in both. After opening we
found greater transverse fractional retention in 23/24 and 22/24 frames
([diagnostic](neo-q38-20261215-diagnostic.json)). The ratios were 1.511
and 1.103. This was exploratory. These trajectories coupled past and
future directions.

### Fresh confirmation

Commit `c449577` fixed the successor before the new capture. The
[24 new frames](neo-q38-cross-20261215-design.json) shared no crossing
with the original 60. Hold the pulse axis $u$ fixed, use both signs
and clean, and independently choose the incoming and outgoing axes
$u$ or $v$. The step and pulse sizes are 0.20 and 0.12 radians.
This gives 96 histories, 288 sequences and 2,304 steps. Commit `4c1d091`
sealed the [receipt](neo-q38-cross-20261215.json) before [opening](neo-q38-cross-20261215-opening.json).
After undoing the randomized signs, all 144 paired comparisons of
through-pulse state, hidden and SiLU hashes matched across later paths.

For a frame define $R(p,f)$ as the mean displacement over the two
signs at step eight divided by the corresponding mean at step four.
All cells use their own clean continuation. Values below are geometric
means across the independent frames, first angular then raw Euclidean.

| Direction of pulse relative to incoming path | Along outgoing path | Across outgoing path |
|---|---:|---:|
| Along incoming path | .3208 / .4500 | .4517 / .5633 |
| Across incoming path | .4178 / .5494 | .5081 / .6635 |

Straight compares $R(v,v)/R(u,u)$. Incoming compares $v$ to $u$
at each fixed future and averages the two log ratios. Outgoing exchanges
the roles. The three contrasts are correlated by construction. Straight
equals incoming times outgoing on the ratio scale. They are not three
independent replications.

| Contrast | Angular ratio [98.33% interval] | Positive | Exact p | Raw ratio [98.33% interval] | Positive | Exact p |
|---|---|---:|---:|---|---:|---:|
| Straight | 1.584 [1.301, 1.908] | 21/24 | .000139 | 1.474 [1.268, 1.711] | 23/24 | .00000149 |
| Incoming | 1.210 [1.135, 1.303] | 23/24 | .00000149 | 1.199 [1.117, 1.294] | 23/24 | .00000149 |
| Outgoing | 1.308 [1.106, 1.519] | 19/24 | .00331 | 1.230 [1.083, 1.378] | 21/24 | .000139 |

Each contrast required an exact one-sided p below .05/3 and a lower
percentile bound above one on **both** metrics. All passed using 60,000
paired resamples. The sign test concerns frequency, the interval concerns
the geometric mean, and the bootstrap coverage is nominal. Reconstructing
angles by dot products rather than chords gave maximum error
$2.54\times10^{-12}$ rad. Raw distances agreed to relative
$1.72\times10^{-10}$. As additional checks, every leave-one-frame-out
ratio exceeded one, and the final-distance straight ratios without
division by onset were 1.625 angular and 1.512 raw.

### A compact counterexample to semantic specificity

After opening we ran two unfitted 16×16 matrix updates on the same
inputs $k$. Both start at zero. Additive decay
$M'=0.8M+0.5kk^T$ has raw retention ratio exactly one because the
difference decays identically after the pulse. The second update is

$$
M'=0.8M(I-0.5kk^T)+0.5kk^T.
$$

After the perturbation, shared observations successively shrink differences
along the directions they revisit. Specifically
$\Delta M_8=0.8^4\Delta M_4\prod_{s=5}^{8}(I-0.5k_s k_s^T)$
in chronological order. This predicts direction-sensitive forgetting
without training or a semantic interpretation.

| Unfitted or measured system | Straight angular | Straight raw | Incoming raw | Outgoing raw |
|---|---:|---:|---:|---:|
| Additive decay | 1.023 | 1.000 | 1.000 | 1.000 |
| Directional overwrite | 1.533 | 1.509 | 1.150 | 1.312 |
| Qwen | 1.584 | 1.474 | 1.199 | 1.230 |

These are descriptive controls on spent data. The ratio match is
insufficient to identify Qwen's mechanism. The isotropic rule also gives
the same answer for each rotated copy of a frame, unlike Qwen.

## 5. Clamping a co-responsive channel group

We used the idea of testing groups of co-responsive units by intervention.
This is a dedicated test on Q, K and V channels, with no trained
dictionary or assumed semantic feature. The
[selector](../tools/qwen35-small-probe/qtape/holo/inertia/mechanism.py)
uses only 24 discovery histories. For each third of 2,048 channels it
builds an absolute response profile over the four pulses and positions
four through seven. A high-RMS seed and its 63 cosine neighbors give
192 channels in total, 3.125% of the signal. The [frozen group](neo-q38-20261215-groups.json)
kept 192/192 under one 1% multiplicative noise draw. That is a local
stability check only.

On each held-out frame take the first delivered history and first pulse.
Hold input fixed to clean for all six arms. Feed the post-SiLU signal
from the clean sequence, full pulse, pulse with the group removed, or
clean with only the group, RMS comparator or seeded random group
replaced. These are interventions on a measured activation pathway.
Other input-dependent paths remain clamped. The reference contrast is
the full **signal** transplant minus clean at the last raw state.

| Quantity | Primary mean [95% interval] | Half scale mean [95% interval] |
|---|---:|---:|
| Response norm lost on group removal | .161 [.115, .210] | .203 [.144, .263] |
| Reconstruction error with group alone | .843 [.794, .889] | .797 [.738, .856] |
| Error with nearest-RMS group | .972 [.947, .999] | .949 [.933, .966] |
| Error with random group | 1.000 [1.000, 1.001] | .999 [.998, .999] |

Errors are Euclidean distances to the full transplant divided by the
norm of its contrast. The [interventions](neo-q38-20261215-community.json)
show causal contribution. The group fails the sufficiency limit of .50.
The disjoint nearest-RMS selection captured only 18.7% of discovery
energy versus 35.5% for the selected group and 0.99% for random. This
imbalance prevents attribution to coordination alone. The experiments
did not isolate the cause of the fresh retention effect.

## 6. Shared J and the frozen receiver

The [MPNet donor](neo-q38-20261215-mpnet.json) ran four FP64 CPU blocks
with a causal mask. This changes its context from the singleton
calibration. Its independent growing-prefix reference agreed within
$4.4\times10^{-14}$. We retained the [prior alignment](neo-jdonor-20261215-alignment.json)
and [receiver](neo-janchors-20261215-fit.json). The [decoder process](neo-q38-20261215-decode.json)
could access neither raw inputs, native states, donor weights nor the
alignment. Its 43,952 stored values were read-only. Array and file
hashes matched before and after. The independent readout differed by at
most $7.11\times10^{-15}$. No fitting or selection using these outcomes.

| Parallel / transverse onset gain | Primary | Half scale |
|---|---:|---:|
| Qwen hidden after four blocks | 1.033 | .997 |
| Qwen J | 1.037 | .959 |
| MPNet J | 1.011 | 1.000 |
| Frozen linear, Qwen / MPNet | 1.029 / 1.020 | .968 / 1.001 |
| Frozen nonlinear, Qwen / MPNet | 1.050 / 1.017 | .957 / 1.008 |

The original shared directional prediction failed. The paired log-ratio
difference intervals in J were [−.104, .148] and [−.083, .0002], compared
with the interval ±log(1.10). The J effect correlations were .300
[−.168, .690] and .321 [.058, .584]. The nonlinear intervals for the
correlation both included zero. The new retention test concerns Qwen
only. Cross-model retention remains an open question.

**Digital timing check.** Native prehistories were exact. The original
integer J implementation used the largest magnitude in an eight-position
block to select its input exponent. Nine of 120 Qwen histories changed
exponent across arms. Those same nine, including five held-out histories,
had nonidentical digital prehistories, maximum difference
$1.1921\times10^{-7}$ in J. No MPNet prefix changed. The defect violates
the timing requirement even though its numerical size is small.

The [rowwise diagnostic](neo-q38-20261215-row.json) regenerated the old
wire exactly from sealed hidden states, scaled each position on its
own, and passed the result through the unchanged decoder. All prehistories
became identical. The largest change to the six Qwen gain-ratio estimates
was $1.79\times10^{-7}$ or less. This check changes no original verdict.
Use independent row scaling for future causal streams. The diagnostic
implements it separately so historical receipts remain reproducible.

## 7. Reversible channel replacement and tensor arithmetic

[OP162](../tools/qwen35-small-probe/qtape/holo/inertia/motion.c) extends
the checked mixed registry by one module. On the first two held-out
frames per panel it selects the frozen 192-channel update from the full
clean and pulsed signals. It XORs 1,536 difference words into a dirty
16 KiB tape, checks integrity before reuse, reads the difference back
and restores the cells. The host scatters that returned update into
the clean signal and feeds it to the actual Qwen continuation.

The same cells subsequently carry 496 signed 64-bit components of
$b\wedge(s_{ab}a+s_{bc}c)$ on the pulsed Qwen J triple at steps 3–5.
The host supplies the three scaled Q20 operands. Each absolute integer
is below $2^{28}$, bounding each signed difference of products below
$2^{58}$. For $d=s_{ab}a+s_{bc}c$ and $e=\sqrt{32}\,2^{-21}$, operand
rounding changes the upper-triangle vector by at most
$e(\|d\|+2\|b_q\|)$ plus a $10^{-12}$ floating allowance. This follows
by expanding the product difference as $(b-b_q)\wedge d+b_q\wedge(d-d_q)$. The largest measured norm of the error was
$4.611\times10^{-6}$, below each case's bound. Every component matched
the integer oracle.

* Eight live executions across two seeds reproduced the full CPU group
  trajectory, hidden output and final states byte for byte.
* Four write-disabled executions returned zero deltas and recovered the
  exact clean continuation. Each live final state differed from clean.
* Four deliberate one-bit faults triggered error 7, no returned payload
  and no downstream call. This is a narrow fault test for the activation
  stage. It gives no guarantee about arbitrary faults.
* All 16 data boots and three registry boots passed the full tape SHA-256
  check. The [independent audit](neo-q38-20261215-attest.json) parsed the
  16 private input packets, recomputed each receipt and reconstructed
  all 288 CPU intervention signals. Hidden Gram discrepancy was at most
  $4.45\times10^{-15}$.

[The tape receipt](neo-q38-20261215-tape.json) establishes a causal path
through the returned update. The geometry result was a separate check.
The model, source signals, frozen indices, 6 KiB restoration copy,
6 KiB extracted delta, 3,968-byte tensor output and serial transport
remain classical. An ordinary indexed copy can implement the patch.
The test provides no speed, memory, exclusive custody or full-model
catalysis result.

## Replay

At the Neo3000 root, the following commands verify the stored evidence
without starting a server, model or guest. Use Python with NumPy 2.3.5
and single-threaded BLAS, matching the scoring environment. The two
openings are public now. Both samples are spent.

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
H=tools/qwen35-small-probe/qtape/holo
Q="$H/inertia"
python3 -IB "$Q/review.py"
python3 -IB "$Q/cross_score.py"
python3 -IB "$Q/diagnostic.py"
python3 -IB "$Q/controls.py"
python3 -IB "$Q/test_inertia.py"
python3 -B -m unittest discover -s "$H/receiver"
python3 -B -m unittest discover -s "$H/guarded"
~~~

The [opening](neo-q38-cross-20261215-opening.json) binds the follow-up
code, capture and input generator. The original prediction arrays and
Gram summaries permit offline recomputation. The native state vectors
were hashed as observed and then discarded. Hidden and activation
banks plus the tape inputs remain on CatCAS. Recomputing native states
would require a new authorized experiment. Local replay verifies the
recorded numbers, lineage and internal consistency. It cannot authenticate
the remote machine against a malicious operator.

Each model service used six allowed CPU cores, nice 12, idle I/O, a
private network namespace, 6 GiB high and 8 GiB maximum memory, zero
swap. Highest individual peak was 2,048,417,792 bytes. Minimum sampled
system availability exceeded 28 GiB. No recorded memory limit, swap or OOM
events. QEMU used headless TCG in the existing isolated CatCAS path.
The Qwen worker executed 9,544 positions including reference checks,
repeats and interventions. MPNet processed 4,800 observations in its
main pass. The CPU projections used the integer emulator. Only the
declared OP162 cases used the guest in this experiment.

**Next discriminating experiment.** On fresh frames hold the key history
and observation geometry fixed while swapping which values must be
retained for a later continuous query. Cross repeat versus orthogonal
overwrites at matched energy. Require useful query accuracy above the
compact directional memory, the raw camera and a matched linear probe.
A stronger semantic claim needs independently grounded targets and a
replication with a second sender.
