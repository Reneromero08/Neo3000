# Exact embedding updates after one image patch changes

16 December 2026 Arizona · [Plan](../tools/qwen35-small-probe/qtape/holo/increment/PLAN.md)
· [Measured record](neo-increment-v1.json) · [Prior size study](SCALE.md)

**Zero verified catalytic omissions.** An additive radial embedding updated
all 300 images bit for bit while revisiting only one of four quadrants.
It classified 285/300 correctly. Ordinary state implemented the same
update with half the patch-distance evaluations and no loan. A conventional
global radial kernel also updated exactly and scored 286/300. This closes
the claim of a dirty-memory advantage for this architecture.

## What the edit actually changed

The same 500 calibration and 300 evaluation digits as SCALE were reused
in a public diagnostic on CatCAS CPU. The lower-right 4×4 was initially
zero, then its sixteen gray levels arrived. All 300 patches contained ink.
The 800 complete images were distinct. The edit position was known in
advance. This controlled schedule tests late completion, with no live
traffic, language task, tokens, Qwen call or new blind draw.

The target for each route is its own revised full embedding. Reference
accuracy comes from a frozen readout fitted on the 500 complete examples.
The receipt includes per-image predictions before the edit, after the
update and after full evaluation. The candidate ran before its revised
reference. Labels were withheld from the encoders by the program's call
structure, without independent custody. The model definitions differ.

| Representation and update | Exact / 300 | Correct before | Correct updated | Correct full | Decisions differing from full |
|---|---:|---:|---:|---:|---:|
| MiniLM, dense attention with cached upper row | 0 | 108 | 265 | 269 | 19 |
| MiniLM, independent halves | 300 | 68 | 232 | 232 | 0 |
| Additive radial, ordinary | 300 | 254 | 285 | 285 | 0 |
| Additive radial, borrowed | 300 | 254 | 285 | 285 | 0 |
| Global radial, ordinary | 300 | 226 | 286 | 286 | 0 |

Pixel ridge got 258/300 (86%). The registered gate required every
updated embedding exact, at least one corrected decision, and full
accuracy at least equal to pixel ridge. Both radial definitions passed.
The additive readout corrected 34 old errors and introduced three.
Against pixel ridge it won 30 images and lost three. Against the global
kernel it won six and lost seven. Do not infer a quality difference
from a margin of one image. The frozen heads use different kernel and
regularization conventions. This compares complete pipelines.

## Why MiniLM failed the exact test

The [two-row encoder](../tools/qwen35-small-probe/qtape/holo/increment/attention.py)
uses all six frozen all-MiniLM-L6-v2 blocks, continuous signed pixel maps,
position and type offsets, and mean pooling. For each of the 12 heads
the lower query can use the two keys through a logistic difference. At
the first layer the original upper key and value are still valid. But
the upper query also attends to the edited lower half. At the next
layer that dependency makes cached upper information suspect.

The dense update retained six upper key/value pairs (18,432 bytes), the
1,536-byte final upper row, and 16 unchanged pixels of the lower half.
It evaluated only the lower row at each block. No-edit replay was exact.
On actual edits the full upper output changed 300/300 times. Relative
embedding error averaged 30.17%, with a maximum of 39.58%. The model
kept 281/300 decisions while missing every full embedding. The reference
route agreed with a separate FP64 head calculation on four calibration
examples within 1.65e-6 maximum absolute pooled error. Bitwise comparisons
are against the frozen F32 implementation.

Restricting attention to self makes the upper output independent of the
lower half by construction. Now only the upper output and 16 pixels are
retained (1,552 bytes). One six-block half evaluation and pooling give
the exact new answer. The restriction changed the model. It lost 37
correct full decisions against dense attention and fell below pixel
ridge. This is one particular mask and adapter, not a general impossibility
result for embedding models.

## What made the small native encoder work

The [patch model](../tools/qwen35-small-probe/qtape/holo/increment/patch.py)
uses 500 calibration images as unlabeled centers and a supervised
kernel-ridge linear head. For image x, center i and quadrant p let
d(i,p) be the sum of 16 squared integer pixel differences. Define

    f(d) = round(16383 exp(−d / 1024))
    E_i(x) = Σ_p f(d(i,p))
    δ_i = f(d(i,new)) − f(d(i,blank))
    E_i(new) = E_i(old) + δ_i

Each distance is at most 4,096. The embedding coordinates fit in
uint16 because four activations sum to at most 65,532. The radial table
is the definition on all routes. The blank distances are precomputed.
One learned readout consumes the 500 updated coordinates. The update
never uses the other three image quadrants. A general replacement would
also need the old patch or its contribution. The experiment tests the
known blank case only.

**Borrowing.** Let S be the old 500-word embedding and D arbitrary
occupied words. Execute, coordinatewise modulo 65,536,

    S ← S − D
    D ← D + δ
    S ← S + D
    D ← D − δ

The third instruction yields the desired embedding. The fourth returns
the original owner, recomputing the edit without retaining a delta vector.
The same law with the opposite sign undoes the edit. Every owner passed
the byte digest check, and every reverse edit recovered the original
embedding. Disabling writes retained the stale state in all 300 tests.
A deliberate bit flip changed the result and failed the owner check in
all 300 fault fixtures. The intact run used the original undamaged owner.
These are software arrays. Only the 1,000 bytes of owner payload were
borrowed. Fixtures, Python metadata, allocator, model, evidence and host
memory are outside that guarantee. No QEMU or physical dirty tape ran.

**The direct substitute.** Algebra cancels D. The ordinary implementation
uses S ← S + δ. Per edit it fits in the same 1,000 bytes of retained image
state. A second ordinary implementation keeps 500 total squared distances
instead, each at most 16,384, and applies exp(−d / 4096) after updating
one quadrant. Its embedding is different and its own update was exact.

| Route for 300 revised images | New patch distances | Including 600,000 initial full distances |
|---|---:|---:|
| Full recompute | 600,000 | 1,200,000 |
| Borrow and uncompute | 300,000 | 900,000 |
| Ordinary update, either kernel | 150,000 | 750,000 |

These are distance counts, excluding calibration, 500 shared blank
distances, control branches and independent verification. They are not
a timing result. The ordinary route saved 75% of follow-up distances,
or 37.5% including initialization. Each radial route still scans 500
centers and runs the 500-by-10 readout. Shared center storage is 32,000
pixel bytes, the local radial table is 8,194 bytes, the blank distances
are 1,000 bytes and each binary64 readout is 40,000 bytes. The global
route also calculates 500 exponentials. Scratch, inputs, temporary
arrays, outputs and model weights are outside the retained-state count.
The Python implementation batches and copies data for validation. No
hard limit on all clean working memory or measured speedup is claimed.

## Audit and limits

The acquisition code and protocol were frozen at
07cd3bfc8af353c735e8f400d30ca38dbf45536a. The [manifest](../tools/qwen35-small-probe/qtape/holo/increment/manifest.json)
binds the archive, weights, panel and source. One isolated 3 GiB job,
peak charge 76,718,080 bytes, no swap or OOM. The complete radial
experiment including controls took 11.12 seconds and the neural
experiment took 78.67 seconds. These are different workloads.

An independent local calculation recovered all integer distances and
radial coordinates using explicit coordinate differences instead of a
Gram matrix. All decisions agreed. One cross-machine floating-point
discrepancy deserves preservation. The pre-edit global kernel hash
differed when recomputed locally. An independent exhaustive evaluation
of the 16,385 exponentials on CatCAS found eleven one-ULP differences
(maximum absolute 1.11e-16). These affected 17 pre-edit and 23 revised
coordinates out of 150,000 each. The [sealed origin table differences](../tools/qwen35-small-probe/qtape/holo/increment/catcas-exp.json)
reproduce both source hashes exactly. The same-machine exact tests
used original outputs with no tolerance or post-hoc adjustment.

The raw captures remain in managed evidence storage and on CatCAS.
From the NEO root, verify the portable record and behavior offline.
Set DIGITS to the exact scikit-learn digits.csv.gz for input reconstruction.
The optional audit.py --raw uses the retained capture and DIGITS.

```sh
d=tools/qwen35-small-probe/qtape/holo/increment
python3 -B -W error "$d/audit.py"
python3 -B -W error "$d/test_increment.py"
```

**Stop.** This design works as incremental embedding engineering.
Ordinary storage has the same transition law, lower work and no
restoration burden. No evidence justifies porting this update to
a guest as a catalytic advantage, or claiming an eliminated Qwen pass.
