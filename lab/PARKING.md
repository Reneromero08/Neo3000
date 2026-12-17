# Can a preempted Qwen session resume without a full replay?

16 December 2026, Arizona · [Frozen design](../tools/qwen35-small-probe/qtape/holo/parking/PLAN.md) · [Raw receipt](neo-parking-position.txt) · [Derived counts](neo-parking-position.json)

**One eight-position replay saved against fixed native snapshots. Zero
saved against ordinary compression. Zero fresh forward passes eliminated.**
Retire this family as evidence of a unique catalytic advantage.

## Where the work occurs

NEO's [server checkpoint routine](../tools/server/server-context.cpp#L3421)
evicts older entries. In the [hybrid cache recovery path](../tools/server/server-context.cpp#L5073)
a failed search resets both the position and past count to zero, forcing
prompt reprocessing. The [earlier related-task workload](GOAL.md#L188)
also recorded 4,185 reused prefix positions across four requests and an
extra 528 positions to close the cycle. Those are historical counts under
different conditions. They demonstrate why charging the return matters.

This pilot reproduces the scheduling problem in isolation. There is
one active context. A produces its first result, urgent request B must
finish, then A consumes two further observations in order. Sixteen other
sessions must survive exactly. No eviction, second context or checkpoint
spill. Native storage fills the bank. B destroys the only active A. Under
that policy A must run again to supply the next state. Borrowing temporarily
repacks live sessions, saves A in the gap, runs B, reloads A and returns
the bank before continuing. Ordinary storage packs each session as it arrives.

This is a public constructed interruption on CatCAS using genuine model
state. The server uses partial checkpoints in the cited path. This worker
uses full sequence snapshots. No live traffic, server, guest, tokenizer,
blind claim or production latency claim. The images are a source of
continuous inputs, with no classification or semantic score.

## What ran

One CPU context, six threads, 64 positions, Qwen3.5-0.8B BF16 with F16
K/V, all 24 blocks through the pre-vocabulary boundary. Each call returns
the last 1,024 binary32 components. The graph omits vocabulary projection
and sampling. The [input builder](../tools/qwen35-small-probe/qtape/holo/parking/contact.py)
uses unlabeled digits rows 139–277, a fixed sign projection and no labels.
The [worker](../tools/qwen35-small-probe/qtape/holo/parking/probe.inc)
requires SHA-256 equality of all five observed vectors across policies,
including B and two consecutive A continuations. The same next observation
on restored owner zero must give a different vector. All checks passed.

| Policy | Owners packed | Gap before saving A, bytes | Calls | Positions | Observed service seconds |
|---|---:|---:|---:|---:|---:|
| Native | 0 | 0 | 5 | 19 | 3.734104 |
| Borrow on demand | 8 | 21,086,216 | 4 | 11 | 8.426474 |
| Ordinary packed admission | 16 | 42,191,043 | 4 | 11 | 4.302340 |

Native runs A(8), B(1), A(8), next(1), next(1). Both alternatives skip
the second A(8). The run includes 51 model calls in total, counting three
preflight calls, two sets of 16 initial owners, 13 service calls and three
owner probes. The loan reuses the unchanged native bank. The other
compressed bank is rebuilt independently. Each service interval includes
the bank check and any required expansion. It excludes initialization,
preflight, owner creation, admission packing and the post-service owner
probe. Setup time was not isolated. Single observations in fixed order
cannot establish a speedup. Borrowing took longer here even with fewer calls.

## What the cap buys

The only checkpoint allocation is **324,808,896 bytes** for 16 full
20,300,556-byte states. Additional clean codec budget is 1 MiB. The
[codec](../tools/qwen35-small-probe/qtape/holo/parking/pack.h) occupies
695,424 bytes with page index, two 64 KiB buffers and a bounded 512 KiB
zlib allocator (268,096 bytes high water). No extra state buffer. The
loan left 785,660 bytes after saving A. Reload and reserialization
matched A's original digest. The whole restored bank matched its original
digest after every policy. The worker enforces these checks internally.
The receipt records one bank and one saved-state digest, so external
verification checks consistency and provenance, without replaying memory.

This hard storage cap excludes model, input, active context, evaluation
buffers, stack, bookkeeping, hashing and internal runtime staging. The
separate 5 GiB service limit covered the full job. Peak was 1,966,362,624
bytes with swap disabled and zero OOM events. This does not establish
a tight global clean RAM bound or a reduction in process peak.

## Why the conventional result generalizes

For each independent owner let S be raw bytes and Lᵢ packed bytes including
any per-page payload. The same fixed index is budgeted for both policies.
Each full page is shuffled into byte lanes then compressed with DEFLATE
level one. Raw fallback and verbatim tails ensure Lᵢ ≤ S. Forward packing
cannot overwrite an unread successor. Backward expansion consumes a page
before overwriting it. If borrowing k owners fits A, then

    Σ(all i) (S − Lᵢ) ≥ Σ(first k) (S − Lᵢ) ≥ S.

So packing at admission always fits A in this family whenever the loan
works, provided both can choose the initial representation and use the
same index budget. This is a capacity result, independent of model size,
throughput or perplexity. Arrival cost, deadlines and external layout
obligations would require separate evidence.

Arbitrary dirty bits are harder. At a cut after losing A, fix all later
side information and exclude rereading A. With D arbitrary owner bits and
C other available bits, each distinct required future answer profile
needs at least 2^D distinct encodings to allow exact owner return. Profiles
requiring different answers to the same later query cannot share encodings.
At most 2^C such profiles fit, even if the query arrives during the loan.
This argument assumes independent arbitrary owners and exact answers.
Here real snapshots are structured and A can be recomputed at a cost.
The observed gap exploits structure. Timing a late query alone adds no
storage capacity.

## Failed control and reproducibility

The [original control](neo-parking-v1.txt) at a91ce5f failed native replay
before any loan. With missing positions, [batch initialization](../src/llama-batch.cpp#L91)
allocates one position per row, while [embedding copy](../src/llama-batch.cpp#L713)
indexes four planes for this model. The [older continuous worker](../tools/qwen35-small-probe/qtape/holo/latent.cpp#L135)
also omits positions. Audit affected paths before relying on replay
precision. This source mismatch is a plausible cause. The disjoint panel
and new worker prevent causal attribution or retroactive validation.
No shared engine edits. Revision 7213586 binds explicit (t,t,t,0),
requires A/B/A equality before lending and stops packing at the first fit.
Both panels are spent. Pinned DeepSeek reviewed design and interpretation.

Run the offline checks from NEO. Set DIGITS to the matching scikit-learn
digits.csv.gz to include input reconstruction. Build codec tests only in
managed disk scratch. No model or remote contact is needed.

```sh
d=tools/qwen35-small-probe/qtape/holo/parking
python3 -B "$d/verify.py" | cmp - lab/neo-parking-position.json
python3 -B -W error "$d/test_verify.py"
for test in test_pack test_partial; do
  g++ -std=c++17 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer \
    "$d/$test.cpp" -lz -o "${AGS_LAB_SCRATCH:?}/$test"
  "$AGS_LAB_SCRATCH/$test"
done
```

**Stop.** Before more model contact, require an actual workload constraint
that defeats packing on admission, selective compression and direct reuse
without arbitrarily weakening their permissions. A contract requiring
native bytes between requests could motivate a temporary write study.
Even then, a win would measure the value of that permission. A fresh
input omission still requires an independent argument.
