# CatCAS catalytic kernel roadmap

**NEO ∞ successor decision · 16 December 2026.** [Whole-forward elimination](WHOLE_FORWARD.md)
governs the next autonomous experiment. Zero qualifying passes so far.
Earlier next steps below retain their original experimental scope. The
hidden chain and MPNet projection results do not advance this count.

**Opened 2026-12-14 Arizona · NEO guest research · Qwen3.5-0.8B BF16**

**Current decision.** [The post-184 audit](ARCHITECTURE_REVIEW.md)
retires the host-selected relay. [The public chain](HIDDEN_CHAIN.md)
demonstrates internal second-read dependence in a fixed circuit.
Step 2 still needs useful model computation beyond compact lookup. Keep the 184 results for
transport and calibration controls.

## NEO ∞

**One CatCAS machine. Any finite reasoning depth. Every borrowed byte
returned.** Give the machine a stream of observations. Let one frozen
model discover a relation, let a second independently aligned model
use it in a new situation, and let the consequence become the next
operation. Keep doing this for as many steps as the problem requires.
Hold the active memory budget fixed. Make the fraction of fresh work
needed for equivalent useful inference tend to zero.

The ambition extends from Qwen to a kernel where inference, context,
the scheduler and the allocator can lend each other occupied memory.
Keep the [tokenizer-free experiment](#the-first-chain) separate from
the language and operating-system milestones below. The eventual
Agents-A1 path must preserve native precision, tool use and Pi compatibility.

### A million steps, then one more

Give CatCAS a changing world of objects, actions and consequences.
After a million latent transitions, reveal a new observation and ask
what changes if one relation is reversed. Have another model use the
answer to predict a consequence on an unseen instance. Change that
relation in a matched world and require the predicted consequence to
follow it. Change only the presentation and require the same decision.
Restore the loan and run an unrelated task on those same cells.

The million is a stress target. **The proof concerns step h + 1.**
For every finite h, the same algorithm must be able to take the next
admissible input, preserve utility, and leave the machine ready again.
No growing stack of previous states, per-step address tags, saved prompts
or hidden answer history. Specify what information a task actually
requires across steps. A finite machine can preserve a bounded summary
of a changing world. Lossless recall of every possible past would require
additional storage.

### The first chain

Start on CatCAS with Qwen3.5-0.8B, lossless HOLO weights, continuous
input and the frozen J-space receiver. Keep the evaluation blind.

1. **Remove the engineered address code.** Use fresh continuous keys,
   a fixed allowance for routing data and late queries to every address.
   Cross the number of live bindings (4, 8, 16, then 32) with history
   length (through 8,192 writes). Cover polarity and different images
   at each long delay. Charge any alignment, inverse or index. The old
   linear dual needs independent keys. In 16 dimensions it cannot
   separate 32 arbitrary bindings exactly. Use that limit as a control
   and charge any change in representation.
2. **Turn a read into the next operation.** For a hidden chain
   A → B → C → D, supply only A at query time. Let each recovered
   vector drive the next query through a real model computation. The
   host may schedule steps but cannot select B or C. Project only the
   final answer. Replace B → C with B → E and require the new endpoint.
   Disable the tape, reverse the order and test each link in isolation.
   Then keep the endpoint fixed and change the operations along the
   path. For example, rotating an asymmetric image and then reflecting
   it can give a different image than applying the operations in reverse.
   Score the transformed image against a direct composition of the maps.
3. **Make the result travel.** A second independently aligned frozen
   model must use the intermediate J vector on unseen compositions
   without retuning the receiver. Compare with the best direct mapping,
   a compact table, a recurrent solver and an explicit intermediate.
   Require useful downstream predictions and quantify error versus depth.
4. **Win back the space.** Begin with arbitrary occupied bytes unknown
   to the borrower. Compute, retain only the declared result and next
   state, and undo temporary writes. Prove exact return, exercise
   interruption and demonstrate unrelated reuse. Count every clean copy,
   including recovery, routing and verification. Beat the strongest
   matched conventional implementation on peak clean workspace at equal
   precision. Report total physical memory and time separately.

The [OP163 study](UNTAGGED.md) is the starting control. Its four-address
rule preserved all 2,048 main receiver decisions. A compact raw table
solved every choice. The backup occupied as many bytes as the borrowed
region. Both facts matter when selecting a harder task.

### What would prove infinity

Use the [NEO cost and recurrence definitions](CATALYTIC_INFERENCE_NORTH_STAR.md#2-what-unbounded-must-mean).
Declare a growing task family and a physical budget M before evaluation.
For a horizon h, measure accepted work U in baseline-equivalent units,
the candidate's complete fresh work F in the same units, and peak active
bytes P. The destination requires all three limits together.

~~~text
U(h) → ∞              useful inference has no cumulative ceiling
P(h) ≤ M for all h    the same machine suffices at every depth
F(h) / U(h) → 0       the fraction of fresh work tends to zero
~~~

**Prove continuation.** Establish an initial state and a transition
that preserves a sufficient representation, a uniform quality bound
and the memory limit. Restore the lender's exact bytes at each handoff.
Account for discarded information on irreversible updates. Show the
successor satisfies the very same conditions, including after recovery.
Test long chains end to end. Even excellent one-step accuracy can hide
accumulating errors.

**Prove increasing leverage.** If each answer earns at most b units and
costs at least c > 0 fresh units, then F/U ≥ c/b. Repeating fixed-cost
lookups forever cannot pass. The harder target is a growing composition
whose useful consequences cost progressively more to reconstruct even
with the best matched cache or compact recurrence. Give every control
the same inputs, reuse opportunities and quality target. Include failures,
preparation, transfers, output, verification, recovery and restarts.
Report time, traffic, storage and energy separately. If a conventional
summary achieves the same scaling, retain that result and retire the
claimed advantage for that family.

Track fanout, lifetime, recursive depth and task breadth independently.
Finite wins support the tested range. Extending them to every horizon
requires the invariant and cost argument above.

## Kernel contract

Run a useful inference pipeline on the CatCAS computer where each service
can temporarily lend occupied memory to another service and resume with its
original data. Make inference, context management and ultimately kernel
services participants. Keep durable changes explicit, measured and
recoverable. Preserve native model precision, tokenization, tool behavior
and the user's ability to use the machine.

A borrower must perform useful computation on the lent bytes. A test
must fail or lose the decision when the writes are disabled. Return the
bytes before the owner resumes. Count all persistent copies, temporary
clean memory, control data, loaded weights, cache, runtime and verification
costs. Distinguish restoration from discarding a process. Committing a new
KV row, a generated token or a file is an intended state transition. The
workspace used to produce it is what the kernel must return.

See the [AGS evidence map](AGS_INFERENCE.md), [V10 protocol](../tools/qwen35-small-probe/qtape/README.md)
and [broader inference objective](CATALYTIC_INFERENCE_NORTH_STAR.md).

## Current evidence

**16 December 2026 · [MPNet key projection](KEY_DELTA.md).** Compute the
two-slot key difference before projection in blocks 5–11. Both cached
arms returned the same binary32-rounded scores. The candidate saved
1.46% of learned projection products against the scalar reuse estimate.
One local dense score failed the archive tolerance. Keep the opt-in
arithmetic separate from restoration, task quality and scaling claims.

[The first NEO ∞ experiment](NATURAL.md) passed the continuous-key
and owner-return gates on V16.0. At 32 addresses, 21 of 1,536 perturbed
cues missed, all in the floating-point J geometry as well. The leaf
restored 384 loans but used more clean state than the compact table.

[The three-hop experiment](CHAIN165.md) fed the first and second
returned camera vectors directly into fresh Qwen calls. One cue
reached an edited middle record prematurely. The sealed check rejected
the chain. A clean camera table solved both paired tasks exactly.
A static table of 32 rows under these actions has at most 256 states
per lane.

[Verified addressing with live table edits](CERTIFIED.md) returned
all 128 loans on a fresh draw. The Q14 check refused every scheduled
overlap and empty neighborhood. An exact alias outside the noise
bound passed as genuine in 32/32 pairs. The frozen receiver scored
209/256 joint middle and 235/256 joint order wins. Position counts
fell from 6,066 to 3,554. A conventional cache would need 3,064 in
replay, and the witness alone solves the routes. Retire this family
as evidence for leverage.

### Realignment after Cross-167

[The blind transfer](CROSS167.md) measured an actual effect in all
496 completed signed query comparisons. The fixed MPNet functional
answered zero of 234 discordant questions correctly as a pair. Raw
endpoints solved all questions. The Q14 witness alone routed every
ordinary path, a conventional cache saved another 488 encodings on
the five-table stream, and the classical transcript remained available.
No claim of exclusive neural custody survives those checks.

[Analytic replay](ANGLES169.md) found a 7-point contribution from
adding the second decoded world. An exact single raw endpoint already
outperformed that combination. [The million-step control](HORIZON168.md)
showed why running a longer arithmetic stream cannot resolve the deficit.
The occupied and clean implementations use the same 50 clean bytes.
The validity guard repairs premature reads within this representation.
Retire length, restoration counts and checksum agreement as evidence
of inference leverage on this family.

[The public balance check](ANGLES169.md#can-either-endpoint-alone-still-win--public-realignment-171)
crossed disjoint paths and verified an exact one-sided bound. Nineteen
perfect product grids reversed both sign factors. The subsequent
[public joint neural test and two-view replication](FRAMES174.md)
separate the conclusions. Independent neural interaction failed the
directional and incremental gates. A second aligned view improved
precision on the fresh blind panel. It required another measurement.
The GPU census verified physical restoration. Exact compact counting
also recovered every score. Stop scaling this family as evidence of
declining inference work.

[**176.**](DECISIONS176.md) Decisions executed before V16 return.
Matched compact arithmetic won all 64 scenes. Localize the sign loss
on stored observations. Then isolate image discrimination
before address routing, with a frozen receiver and independent encoder.
Charge both views, compare matched raw and shallow controls and report
incremental loss through the route. A useful continuation still has to
consume the intermediate causally and beat its compact alternatives.

[The first CatCAS run](CHECKPOINT.md#v10-reciprocal-memory-on-catcas)
completed milestone 1 on 2026-12-14. Two boots used the first physical
layout and two used a second layout. The original IDs, exact arithmetic,
all native winners, both handoffs and all four byte returns passed.
The candidate's head has four outputs. The CPU still holds and runs the
whole model. The observed logit differences and external copies rule out
claims of bit-identical full inference or a measured memory reduction.

[The V11 substitution test](CHECKPOINT.md#v11-module-substitution-on-catcas)
completed the NEO side of milestone 2. The same ELF accepted two different
heads and one tokenizer. Both heads made different physical writes on
every pair while preserving the exact row sums and the resulting choices.
The [module guide](../tools/qwen35-small-probe/qtape/v11/README.md)
describes the separation between AGS operations and NEO leases.
[Native AGS registry compatibility](../tools/qwen35-small-probe/qtape/v11/native/README.md)
also passed with public operands after a draft-specific header correction.
The [released V11 run](CHECKPOINT.md#v11-full-vocabulary-generation-on-catcas)
then used the unmodified AGS core with external hooks. Qwen generated
32 unrestricted greedy tokens through a persistent guest. All 32 IDs and
all 32 complete score-vector hashes matched independent native inference.
That closes the output head and feedback part of milestone 3 for this
prompt. The tokenizer and model body stayed native. The additional GGUF
in guest RAM remains a cost.

The later [full tokenizer](CHECKPOINT.md#v11-input-tokenization-on-catcas)
matched all 117 cases. It buffers up to 4,096 valid UTF-8 bytes before
merging. The [first projection](CHECKPOINT.md#v11-first-recurrent-projection-on-catcas)
then matched 73 QKV columns and a complete 32-token continuation on a
second prompt. Disabling its writes changed downstream hidden state.
Milestone 4 remains open at the layer-zero convolution and activation.
The 2 GiB guest still holds another GGUF. Serial transfer and the
clean projection buffer count toward the cost.

## Milestones and exit conditions

1. **Two live owners on V10.** Use the guest's Q32 bus, occupied BPE
   merge triples and four actual Qwen output rows. Pass real token IDs
   to native inference. Require exact row calculations, correct
   downstream use and a complete byte return. Verify altered layouts
   and interrupted inverses. The ordinary CPU path remains the control.
2. **V11 interchangeable modules.** Treat V10 as a pinned compatibility
   target. Bind a module's ID, ABI, read ranges, exclusive loan ranges,
   maximum clean scratch, outputs, inverse and failure behavior. Keep
   admission, timers, bus and verification in the kernel. Replace only
   the V10 adapter when the V11 interface lands. Replay the same tests
   on both. Unregister either owner and require a refusal before decoding.
   Reject an overlap, wrong generation or mismatched model without writes.
3. **Wider language path.** Expand the tokenizer to original vocabulary
   coverage, Unicode boundaries, arbitrary chunk splits, special tokens
   and detokenization. Differentially check raw IDs and output bytes.
   Retain the [full-head feedback test](../tools/qwen35-small-probe/qtape/v11/decode/README.md)
   as the single-prompt reference. Repeat the unrestricted winner and
   distribution checks on broader inputs, including close scores. Keep
   the ordinary head out of the candidate graph and cost controls separately.
4. **Inside the model.** Move one projection and its downstream nonlinear
   consumer into the guest. Then tackle MLP, full attention, DeltaNet and
   recurrent/KV state, one intervention at a time. Measure host transfers,
   recomputation and peak private bytes against direct tiled kernels.
   A reversible operation that costs more remains a correctness result.
5. **Catalytic scheduling and memory management.** Give a second guest
   task an occupied private allocation. Enforce one writer and suspend
   the owner until the lease ends. Test interruption, cancellation,
   re-entry, overlap and teardown. Quarantine an unverified loan inside
   the guest. Never hand corrupted memory back. Charge rollback records.
   Prove unrelated reuse before testing concurrent owners.
6. **CatCAS kernel.** First run the allocator, scheduler and inference
   services under full-system emulation. Require bounded recovery across
   restarts, separate durable journals and independent kernel memory
   accounting. A native boot would be a later, separately controlled
   experiment with a known-good boot path and recovery image. Keep the
   running Linux kernel and unrelated applications outside early tests.

## How to judge progress

Track prompt and generated-token parity, model-facing work avoided, peak
owned and borrowed bytes, control and recovery costs, and useful work
per second. Move the same physical backing through more tasks and longer
lifetimes. Compare with a compact normal implementation at each step.
A finite successful handoff alone establishes neither unbounded recurrence
nor RAM or VRAM savings. Keep every cold failure visible.
