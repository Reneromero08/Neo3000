# NEO 178 · Blind comparison of J-only readers

16 December 2026 · CatCAS V16 · Checkpoint 2

**Gaussian kernel ridge beat Feral in both panels.** The signed
three-neighbor rule improved on the frozen receiver in both. It
failed the registered test for superiority over the matched alternatives.
The best observed loss came from kernel ridge. Its difference from
expanded ridge remained unresolved under the registered sign test.

[Protocol](../tools/qwen35-small-probe/qtape/holo/jonly/PROTOCOL.md) ·
[Reader](../tools/qwen35-small-probe/qtape/holo/jonly/channel.py) ·
[Settings](neo-infinity-jonly-178-fit.json) ·
[Results and intervals](neo-infinity-jonly-178-results.json)

## One-shot results

Each panel contains 64 independent scenes of eight 4×4 images. The second
adds a third stroke to a camera learned from two-stroke examples. Each
image has 48 plane-sign questions and 16 sign-agreement questions. That
gives 32,768 decisions per reader per panel. All readers operate on
the same J32 observations. Study 177 had hidden reflections and paid
observations. Here we ask about the unreflected image with no reports,
so absolute losses across the two experiments measure different tasks.

| Readout | Two-stroke Brier | Three-stroke Brier | Two-stroke accuracy | Three-stroke accuracy |
|---|---:|---:|---:|---:|
| Frozen receiver alone | .200295 | .192706 | 68.74% | 70.48% |
| Permuted Feral values | .216671 | .207166 | 65.53% | 67.45% |
| Signed Feral | .185685 | .177861 | 71.84% | 73.35% |
| Affine ridge | .185271 | .178456 | 71.89% | 73.36% |
| Expanded ridge | .179342 | .172802 | 73.38% | 74.35% |
| Gaussian kernel ridge | **.175067** | **.170188** | **74.24%** | **75.10%** |

Brier is mean squared probability error, lower wins. Half credit
for exactly .5. Each comparison pairs the 512 decisions within a scene.
A gain means the first reader lowers loss. The intervals are descriptive
95% paired whole-scene bootstrap intervals across 20,000 draws. The
decision rule requires two-sided exact paired sign p adjusted across 14
tests ≤ .05, a concordant mean and majority, and absolute gain ≥ .002.
The JSON field `passes` identifies a difference in either direction.
The signed gain gives its direction. No scene ties occurred.

| First vs second | Strokes | First wins | Mean gain [95% interval] | Adjusted p |
|---|---:|---:|---:|---:|
| Kernel vs Feral | 2 | 53/64 | .010618 [.006684, .014409] | .00000141 |
| Kernel vs Feral | 3 | 48/64 | .007673 [.004532, .010846] | .001083 |
| Feral vs affine | 2 | 28/64 | −.000414 [−.003766, .002994] | 1 |
| Feral vs affine | 3 | 36/64 | .000596 [−.002983, .004066] | 1 |
| Feral vs frozen | 2 | 56/64 | .014610 [.011354, .018061] | 7.79e−9 |
| Feral vs frozen | 3 | 49/64 | .014845 [.010720, .018800] | .000341 |
| Kernel vs affine | 2 | 50/64 | .010204 [.006435, .013889] | .000099 |
| Kernel vs affine | 3 | 45/64 | .008268 [.004780, .011695] | .021879 |
| Kernel vs expanded | 2 | 42/64 | .004275 [.001587, .007021] | .236 |
| Kernel vs expanded | 3 | 37/64 | .002614 [−.000161, .005312] | 1 |

The kernel's relative Brier improvement over Feral was 5.72% and
4.31%. Feral also beat permuted memory in 61 and 60 scenes. Its
gains over the frozen readout therefore survive a fresh draw and a
value permutation control. Affine ridge remains competitive with
Feral. The failure to separate them does not establish equivalence.

A supplemental calculation on the opened data removed the common
receiver contribution without changing any bank or refitting.
Kernel alone gave 24,131 and 24,319 correct decisions, Feral alone
22,927 and 22,887. These uncalibrated hard predictions support a
difference in recovered directions. The registered estimates above
compare the deployed combinations. They cannot isolate which part of
the improvement comes from the kernel, mixing weight or calibration.

## What was held equal

Each reader got only the same 32 binary64 J coordinates per image and
the same fixed mapping from J to 16 coordinates. For each of the 248
historical J keys, Feral stores its 16 cue values. Linear and Gaussian
kernel ridge store 16 dual coefficients instead. Expanded ridge uses
744 feature rows of 16 weights. These alternatives each occupy 11,904
doubles plus two numerical settings and ten probabilities. Checks cover
the byte counts and the digests of the exact arrays consumed on CatCAS.

The **95,328 bytes per reader** count persistent numerical state after
the shared encoder and receiver. All four arms really used their tables.
This is not a lower bound on implementation size. On the same messages
the affine ridge calculation also collapses to a 33×16 matrix with 4,224
coefficient bytes, plus 80 calibration bytes and one blend scalar.
The resulting reconstruction is checked independently. Feral's historic
Q19 values could use 32-bit integers, saving 15,872 bytes. The test uses
binary64 throughout the tables. In particular it does not give kernel
ridge fewer support keys to compensate for its floating-point coefficients.
The arm budgets exclude common weights, transient work arrays, shared
runtime and evidence. All arms ran together. No inference about total
RAM or speed follows from equal table sizes.

* Study 174 supplied the same 248 key/value pairs. Selection used 512
  spent observations from 176. Separate 512-cue calibration came from
  the independent half of 177. All 1,272 training, selection and
  calibration cues were unique. No new cue reused one of these images.
* The training-only search selected the original Feral mix, equal parts
  unit direction of the three nearest signed neighbors' mean and of the
  frozen output. The affine ridge reader selected the same mix, bias
  constant 1 and penalty 1. Gaussian kernel ridge selected gamma 2 and
  penalty 0.1. Expanded ridge selected degree scale 2 and penalty 1.
  Both nonlinear controls gave 75% weight to their estimate. Every blend
  restored the frozen output norm. Each confidence table used its own
  ten historical margin bins. All reader assets were committed before
  the test images were generated.
* The 43,952-entry receiver remained read-only. Its package SHA-256 was
  `158be5eb943f82954065e78f01caae4a08cf984717e7a26a6a601af91d1c2ed1`.
  The two services shared a trusted operator. Only the encoding service
  got the fresh images. The reader service had the encoder file masked
  by systemd, checked denial at startup, and received only the committed
  J array, owner pads and fitted readers. It had no fresh labels,
  sensor reports or other activations. This is software isolation
  under an honest custodian.

## Physical scope

The four-block Qwen3.5-0.8B HOLO worker ran 1,024 observations and eight
position-zero references on CPU. The encoder committed J before the
reader service launched. Each scene split into two loans, each carrying
four epochs of 16-bit limbs plus one epoch of XOR parity. The host
reassembled each binary64 J exactly from live guest reads and ran the
receiver and the six readouts before the last null hop. The host kept
the input as a verification copy, the first half of the transfer between
loans, model assets and output evidence. OP166 provided reversible V16
storage and transport. Host code performed all ranking, inference and
numerical decoding. Ordinary arrays reproduced the forecasts. This
experiment establishes neither exclusive guest custody nor a necessary
advantage from catalytic storage.

An early public random-input pilot hit a Python tuple error in the
permuted control before the fresh draw. That pilot aborted without an
attested final return. The corrected pilot passed, as did the final
pilot with the revised feature basis. Neither used the blind draw.

### Verification and resources

* The independent projection witness differed by at most 4.32e−8, the
  frozen decoder witness by 2.23e−16. The separate offline reconstruction
  matched all 393,216 probabilities exactly. Its alternative formulas for
  affine ridge and Gaussian kernel ridge differed in reconstructed
  coordinates by at most 1.21e−14 and 2.31e−14 respectively.
* Every live seal matched the journal. The independent wire replay
  checked 1,280 epochs, 256 inner returns and 16 full 16 KiB tape
  returns. Each occupied 8 KiB owner served 16 loans. Five deliberately
  corrupted wire records and 768 single-ULP edits were detected. All 128
  cross-lane intervention checks passed. XOR parity alone would miss
  coordinated edits. The wire transcript also binds the byte order,
  intermediate hashes and original J bytes.
* The encoder service took 93.9 seconds and peaked at 1,687,621,632
  bytes. The read service took 78.3 seconds and peaked at 92,176,384
  bytes. These peaks cover separate service cgroups. Both exited with
  zero high, max, swap or OOM events. There were 20 compatibility boots
  and 16 scientific boots. The wire counter measured 11,092,992 input
  and 2,059,008 output bytes for the loans. HOLO streamed 1,537,627,008
  bytes. The nine scientific evidence files total 4,972,592 bytes.

## Custody and replay

NEO dcfedf4 protocol → b3610a7 fit → 35f1484 draw commitments → 124f2ed
J messages → af01ee8 forecasts → 8031a78 opening. The supplemental checks
are separate from the registered scorer. The trusted steward held the
opening locally outside Git until the forecast commit. Results SHA-256
`1881111dd86478c074b8486b975796fd2beb802d46d32b3cedb54b5aa74debba`.
Shared AGS handoff NEO-20261216185546, commit cdbb57479.

Use the original history and NumPy 2.3.5 for offline verification.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd tools/qwen35-small-probe/qtape/holo/jonly
python3 -B test178.py
python3 -B score178.py
python3 -B audit/verify178.py
python3 -B audit/guard178.py
python3 -B audit/cuts.py
~~~

**Next test.** Compare shorter Gaussian support dictionaries against
expanded features and the 4,312-byte affine reader at explicit byte
limits. Keep the same train-only confidence calibration discipline.
This study tests a narrow synthetic image family. General latent
communication, language, speed and unbounded computation remain open.
