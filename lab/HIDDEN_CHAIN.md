# One continuous read supplies the next · public feasibility

16 December 2026 · local CPU · [decision before implementation](../tools/qwen35-small-probe/qtape/holo/hidden_chain/PLAN.md) · [measurements](neo-infinity-hidden-chain-result.json)

**The compact table wins.** It returned all 7,200 exact endpoints before
the candidate was built. At 64 bindings the precomposed table used
7,845–9,477 bytes of persistent data versus 32,768 for the reader. Even
the reusable one-hop table with full precision on every key used only
16,437 bytes. Stop this family as an accuracy or resource experiment.

**The reader works.** One native call returns the endpoint. Its first
32-double result is the sole query for the second application of the
same function. The circuit scans every row twice. Its *logical* selection
depends on the intermediate, while the physical scan order is fixed.
The host CPU executes the code. No host callback, operation selector,
intermediate output or token processing occurs between reads.

## What was hidden

The [fixture](../tools/qwen35-small-probe/qtape/holo/hidden_chain/fixture.py)
uses 256 previously opened Qwen J32 vectors from [184](SWAP184.md).
It constructs 12 public worlds at each of 8, 16, 32 and 64 bindings.
Each has two controlled branches, cycles, a self-loop and, at larger
widths, random additional edges. The binding stream consists of shuffled
continuous key/value pairs. An ambiguous midpoint and a late noisy offset
specify a starting observation. The reader receives the bindings and
observation. It receives no correct path, row IDs, generator or labels.
The evaluator knows the graphs. This is a public deterministic test,
with no statistical independence claim for the 7,200 comparisons.

All 1,440 starting queries were tested in five versions each. We changed
the first edge, changed an interior edge, changed an off-path edge for
the designated start, reversed presentation and retained the original.
Every version is scored against its own graph at every start.

## Why the compact shortcut is decisive

[The encoder](../tools/qwen35-small-probe/qtape/holo/hidden_chain/compact.py)
constructs F or F² before receiving any cue. Both require just one
nearest-key scan, followed by two packed index reads or one respectively.
The composed cache can be rebuilt after an edit. It cannot reveal the true
intermediate in general. Both tables retain exact binary64 targets, which
also serve as routing keys. We tested storing all remaining keys exactly
and compressing only non-targets to six bits per coordinate. No external
pool is needed for lookup.

| Bindings | Cases per reader | F exact bytes | F compressed bytes | F² compressed bytes | Radial bytes |
|---:|---:|---:|---:|---:|---:|
| 8 | 480 | 2,056 | 1,824 | 1,592 | 4,096 |
| 16 | 960 | 4,109 | 2,485–3,413 | 2,251–2,717 | 8,192 |
| 32 | 1,920 | 8,217 | 5,201–6,129 | 4,037–5,201 | 16,384 |
| 64 | 3,840 | 16,437 | 10,173–11,797 | 7,845–9,477 | 32,768 |

Data bytes for original worlds. Tables include a five-byte header,
dictionary, packed links and any routing-only keys. Radial data are two
binary64 vectors per row with n passed separately. All readers take the
same 512 B query and return 256 B. The radial path also materializes
a 256 B intermediate. The baseline visits n keys, the candidate 2n.
Both exclude executable code, scalar constants, ABI, stack, compilation,
encoder temporaries and evaluation copies from data sizes. The Python
harness retains the worlds. No measured peak-space or timing claim.

The pool minimum Euclidean gap is 0.175294. The cue perturbation has norm
0.025. Rounding to the nearest 1/50 moves a key at most √32/100. Twice
the sum of those errors is below the gap. Thus six-bit routing preserves
the nearest center here. We selected the operating margin on opened data.

## Evidence for dependence inside this circuit

[Live implementation](../tools/qwen35-small-probe/qtape/holo/hidden_chain/reader.cpp#L41).
Each read sums row values weighted by a gate on squared Euclidean distance.
The gate is one through radius .04, zero from .12 and linear in squared
distance between. The gap exceeds .12 + .025. Exactly one value passes
on the supported cues. That value is itself a key. Repeating the identical
read returns F(F(start)). This is explicit associative lookup.

- The live endpoint and both diagnostic read boundaries matched the
  graph in all 7,200 cases. Restarting from the initial query instead
  of the intermediate missed all 96 designated twin endpoints.
- The separate diagnostic binary erased the first result 96 times,
  producing silence every time. All 96 donor swaps followed the other
  branch. Restoring the original intermediate rescued all 48 first-edge
  edits. Removing the required second binding silenced all 48 live probes.
- [Additional live tests](../tools/qwen35-small-probe/qtape/holo/hidden_chain/test_chain.py)
  followed the first replay. Opposite four-cycles had identical F² blobs
  and endpoints at every tested start, but different first reads. Editing
  either interior binding affected only its visited route in all 48
  matched worlds. Equivalence is restricted to saturated starts.
- In all 48 live crossed controls, changing the source output alone or
  exchanging just the destination keys flipped the answer. Applying both
  restored it without changing either destination value. Perturbing only
  the first value by .08 also produced the predicted .625 second gate
  within absolute endpoint tolerance 1e-15. This last test deliberately
  leaves the discrete graph domain. It is a circuit diagnostic.
- The optimized live binary exposes no diagnostic entry point. Disassembly
  shows two calls to the same read function. The pinned AGS reviewer
  (worker_ref 94341c74f63e2d710507, helper_count 0) flagged the difference
  between an instrumented circuit and its live counterpart. The live
  interventions address that objection.

## Decision and replay

No Qwen forward, tokenizer, receiver fit, blind draw, guest, loan or
restoration took place. Frozen J32 data are the input, not evidence
of neural routing. Do not add hops or scale this graph family. Before
another model experiment, identify a useful downstream model evaluation
that can be omitted even against a compact cache with the same information.
Count update and miss costs. A link that always maps to a stored value
admits the existing index shortcut.

From Neo3000 at 8fc0e47 or later, set TMPDIR to a new managed disk
payload. GCC 15.2, Python 3.14.4, NumPy 2.3.5 and GNU objdump were used.

```sh
cd tools/qwen35-small-probe/qtape/holo/hidden_chain
sh build.sh "$TMPDIR"
python3 -B -W error replay.py "$TMPDIR" | cmp - ../../../../../lab/neo-infinity-hidden-chain-result.json
python3 -B -W error test_chain.py
```

Repeat with CHECK_UNDEFINED=1 in a separate managed build directory.
Both builds passed seven tests and reproduced the same report, SHA-256
`b2a0b8d647dfd695b5e9781dbdfc3f8ebf6f54b9279107f1adf6de6532abdd00`.
