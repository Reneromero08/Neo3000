# NEO ∞ · What would eliminate a whole forward?

> [Mission gate](MISSION.md) overrides all successor instructions below.
> Check the queue before work. Whole-forward savings are a separate metric.

16 December 2026 · decision after [the MPNet key rewrite](KEY_DELTA.md)

This decision governs **efficiency credit**. For the model behavior NEO is
trying to preserve, see [CAT_CHAT](CAT_CHAT.md). A saved pass alone cannot
establish reasoning in persistent latent state.

**[Preempted session result](PARKING.md).** An entire replay disappeared
against native snapshots. Ordinary admission packing tied the loan.
The capacity proof rules out a strict win for this codec family.

**[The nonlinear four-switch test](JOINT.md) also failed.** Proper-subset
responses missed every held state. Ordinary memory can execute the same
forecast without a loan. No eligible automatic successor.

**The [full-depth CatCAS falsifier](SECANT.md) has now run.** Ordinary
interpolation matched the reversible update on every input. Both missed
all 64 targets. The proposed tangent route below is closed.

**Zero verified net catalytic whole passes.** The strongest counterexample
is ordinary reuse. A compact table already solves [the hidden chain](HIDDEN_CHAIN.md),
a 24-entry LRU used 490 fewer queries than OP166 on the [registered
stream](CERTIFIED.md), and a narrower projection leaves the model running.
We still need a useful new state that can be produced from a prior state
and a late input at lower total cost than the best applicable replacement.

[The selection rule](../AGENTS.md#before-choosing-the-next-experiment)
and [queue](../TASKS.md) supersede the old next step in
[the architecture review](ARCHITECTURE_REVIEW.md). This is a retrospective
audit and a proposal. No new draw, model run, guest, deployment or receiver
update. The existing draw guard only covers the retired families it recognizes.

## 1. Does a known input action transport model state?

I replayed the opened [Cross-167](CROSS167.md) trace. The
[generator](../tools/qwen35-small-probe/qtape/holo/chain165/draw.py)
and [challenge](../tools/qwen35-small-probe/qtape/holo/certified/challenge.py)
compose quarter turns and reflections. For each of 250 paired admitted
endpoints, reversing the two operations reversed all 16 pixel indices,
a half turn of a 4×4 square. The model saw one transformed image at a
time. This does **not** test its understanding of temporal order.

In [the live loop](../tools/qwen35-small-probe/qtape/holo/paired/catcas.py),
each of eight loans enrolls four scenes and handles proposals before
encoding that loan's terminals. I expanded the indexed trace, verified
input, hidden and J hashes, then checked every admitted endpoint and J
reply in order. The 4,578 ordinary positions include 1,024 enrollments,
2,052 proposals and 1,502 terminal calls. Eight reference calls are outside
this trace. The last column identifies a first occurrence modulo all eight
square symmetries (D4). It says nothing about output equivalence.

| In recorded order | Calls | First exact input | First D4 orbit |
|---|---:|---:|---:|
| Base | 250 | 250 | 250 |
| Exchange | 250 | 4 | 4 |
| New image | 250 | 250 | 250 |
| Reverse order | 250 | 250 | 0 |
| Disabled | 252 | 60 | 0 |
| Presentation permutation | 250 | 0 | 0 |
| Total | 1,502 | 814 | 504 |

There were 688 exact repeats. Of 814 first exact inputs, 310 had an
earlier relative under D4. The condition order is fixed, so comparisons
between rows are confounded. Ignoring order, terminals span 814 distinct
inputs and 536 orbits. Removing anything present in *any* nonterminal
leaves 814 inputs and 504 orbits. None of these counts establishes cache
capacity, actual hits, independence or saved work.

For paired row matrices A and B, center each separately and compare
‖AAᵀ − BBᵀ‖F / ‖BBᵀ‖F. An exact rigid transformation would preserve
the Gram matrix. The known input permutation gives 1.81e−16, block-four
hidden states 1.160 and J32 1.307. This rules out a single Euclidean
rigid map on these measured pairs at numerical precision. It leaves open
other metrics, nonlinear actions and the full-depth model.

## 2. Is anything conserved that could replace execution?

[Q38](INERTIA.md) retained 50.8% transverse and 32.1% parallel response
after four steps. The ratio 1.584 was close to 1.533 for an unfitted
16×16 directional overwrite. Decay under driven inputs does not establish
conservation. Tape restoration separately conserves borrowed bytes.

The needed property is predictive sufficiency. For all admissible late
edits d, a bounded state S(x) and update U must retain enough to recover
the required consequence of F(x+d). A conserved norm shared by histories
requiring different answers cannot suffice. A changing state may suffice
without any conserved scalar. Test interventions that hold a proposed
invariant fixed while changing the required answer.

## 3. Can a cheap transition predict the changed state?

Using the same 250 pairs, fit new-image → half-turn. The first 16 scenes
train and the last 16 evaluate (125 pairs each, disjoint source D4
orbits). These data were already open. The affine split uses minimum-norm
least squares. The nonlinear comparison uses one Gaussian kernel with
squared distance divided by median training pairwise squared distance,
target mean removed and diagonal ridge 1e−6. No search. Errors are
Frobenius residuals relative to predicting the training mean on the
evaluation rows. All-row fits use the all-row mean. Lower is better.

| Source → target | Augmented rank | All-row affine | Split affine | Split kernel |
|---|---:|---:|---:|---:|
| Pixels → pixels | 17 | <1e−12 | <1e−12 | 0.0819 |
| Pixels → hidden | 17 | 0.8982 | 1.0065 | 1.1201 |
| J → J | 33 | 0.8617 | 1.0983 | 1.2187 |
| J → hidden | 33 | 0.8921 | 1.1413 | 1.3017 |
| Hidden → hidden | 250 | <1e−12 | 1.0746 | 0.9827 |
| Hidden → deliberately wrong hidden | 250 | <1e−12 | 1.2219 | 1.0771 |

With 1,025 design columns and rank 250, any 250 target rows can be
interpolated. Cyclically shifting targets within each split changed
every target image and still gave 3.77e−15 all-row error, versus
3.90e−15 for correct pairing. The held-out affine failure is specific
to this estimator. The small kernel residual improvement over the mean
is descriptive, far from exact and carries no independent confidence
claim. No trace here extends beyond block four.

The earlier [Agents-A1 recurrence](CATALYTIC_INFERENCE_NORTH_STAR.md)
illustrates the cost trap on a different model. Raw promotion in 0142
fell from 4/4 to 2/4 to 1/4 to 1/4. Affine and nonlinear repairs in
0143–0144 transferred 6/16 and 7/16. Rematerialization in 0145 restored
16/16 by forwarding the actual outputs again, with 3/4 on return.
Physical copy in 0146 gave 11/16. Charge the work that creates the state.

## 4. What information did J discard?

A rank-32 linear projection from 1,024 dimensions has a 992-dimensional
nullspace. The [MPNet lift](../tools/qwen35-small-probe/qtape/holo/receiver/BRIDGE.md)
leaves 736 orthogonal dimensions unspecified in its 768-dimensional
space. Reachable task states need not fill either ambient space. All 250
source J rows here were distinct. A poor affine fit cannot establish
irrecoverable information loss. Keep full-state, pixels, J-only and
no-state controls with identical allowed side information. Seek a
reachable collision before claiming a representation limit.

## 5. What transfers from the catalytic frontier?

[V15](V15.md) preserved 32/32 final hidden vectors when replacing one
beta projection. V16 adds checked loans and rollback. I replayed the
V16 release offline (AGS path revision 46728c4ff). The operational lesson
from the newer B5 comparison is to qualify causal dependence **before**
timing and keep an external baseline in the decision.

Under AGS THOUGHT/LAB/CAT_CAS/active/c_wall_2_multitape/catalytic_2026,
the earlier geometry_climb control left 22/24 roots unchanged after
gate suppression. In geometry_causal I independently recomputed both
families at heights 6, 9 and 11, seeds 65–96 and 97–128. Muting B5
changed 384/384 roots. Individual flips changed 167,744/167,744 and
167,740/167,744 roots. Replaying both saved comparisons gave
**STOP_LOCAL_TUNING**. Internal gains survived, direct recursion won
both cohorts and used a 48-byte recursive frame versus 64 for each
variant. This is a separate workload. Its QEMU results do not update
NEO's guest or prove a Qwen shortcut.

The new directory was in progress during review. Pin by content.
Run `python3 -B run.py --verify` there, then repeat with `--cohort 1`.
The separate formal-minor result on board KBQA-20261216232328 concerns
finite polynomial classes. It supplies no neural rank certificate.

- contract.py `4c0798976059f436c8e0722fc51f41761e91d6a6346afa09951f9de47893338e`
- results.json `6eb88ffc57a4c2f11c1976beb503189dda57a19f0f9abac80318dd7eb0cecc21`
- cohort1/results.json `55c76acafff76ba587c4737938a6456ae69d058fd5be7255d090e0b90114a92d`

## 6. What would rule a mechanism out?

- **Ambiguity.** If two reachable histories yield identical permitted
  observations (including side information, randomness fixed) and the
  required outputs differ by more than 2ε in the declared norm, no single
  deterministic update can satisfy ε on both. This follows by the triangle
  inequality. Near-collisions alone require a rounding, noise or stability
  bound. An unrelated hidden fresh input cannot be inferred from old state
  alone. Reveal a real edit while withholding its new consequence.
- **Ordinary simulation.** If an ordinary buffer can hold the same state,
  it can run the same update given the same inputs. A faster predictor
  could eliminate neural work while having no catalytic advantage. Show
  a measured resource the loan actually frees, under identical owner
  obligations, or report only an ordinary reuse result. A second private
  copy of the borrowed state counts against this comparison.
- **Restoration.** An exactly restored tape cannot by itself remember a
  new fact after return. Name and charge every continuing state outside it,
  or consume the consequence within the loan. Verify against independent
  owner contents, including unrelated subsequent use.
- **Work displacement.** A saved forward paid for by another advance,
  an unpriced sensitivity matrix or a hidden verification forward gives
  no net credit. These are scoped obstructions. There is no general lower
  bound here against all possible inference algorithms.

## 7. Smallest proposal worth trying to break

**Public derivation first.** Use the isolated tokenizer-free
[Qwen3.5-0.8B worker](../tools/qwen35-small-probe/qtape/holo/latent.cpp).
It clears memory and maps one continuous embedding through 24 blocks to
a 1,024-value final hidden state before the vocabulary projection. Call
this F. A successful result here can only skip an isolated full-depth
embedding pass. A generative claim additionally needs the complete
logits and continuation state, including attention K/V, recurrent and
convolution state, checked on subsequent inputs.

| Stage | Best direct route | Proposed route |
|---|---|---|
| First useful observation | Consume F(x) | Consume F(x), retain bounded S(x) and charge its construction |
| After state commitment | Receive late d, resolve cache and cheap alternatives, otherwise compute F(x+d) | Receive the same d, use S(x) on occupied tape to produce the entire replacement state |
| Later use | Frozen downstream computation on reference state | Identical frozen computation on replacement, then exact return and unrelated owner reuse |

One candidate to falsify is local response along a fixed public edit
direction v with fresh continuous amplitude a. Try to derive a bounded
summary of the directional derivative during the already needed first
pass. Predict F(x)+a·DF(x)v. If a smooth reference has second directional
derivative bounded by M along the segment and the stored derivative
error is at most η, Taylor's theorem gives a truncation and derivative
budget of M·a²/2 + |a|η. Add base error, evaluation rounding and both
discrete implementation gaps separately. This bound on a smooth function
cannot certify a BF16 graph by itself. An additional tangent sweep through
all layers may cost a full pass. **No cheap accurate construction has
been demonstrated.** Reject it on paper if the work or error cannot fit.
A tiny edit that leaves the answer unchanged is ineligible. A finite
edit menu permits a precomputed table and fails the novelty test.

### Admission and scoring

1. Identify a real consumer that independently needs the first result
   and genuinely needs the edited result. For a public test, try paired
   changed observations with a later independent query to the same
   frozen receiver. Require a task-correct, margin-changing effect under
   intervention. Neither a fitted label nor asking for an arbitrary
   state hash establishes utility. Reject a fixture solvable from pixels,
   the query, unchanged state, partial depth, or an early exit at the
   same quality and cost. No such qualified fixture is established here.
2. Compare the strongest exact cache, orbit table, compact predictor,
   raw arithmetic, prefix reuse and the same algorithm in ordinary memory.
   Give each the same permitted history, preparation, side information,
   owner duties and resource caps. Also report unconstrained ordinary
   emulation to isolate what the tape buys. Include static tables, trained
   weights, retained activations and preparation across **all** arms.
3. Before blind work fix code and model hashes, worlds, sample count,
   precision, margin, independent scoring, failure policy and uncertainty
   analysis. Default to bitwise equality of all emitted FP32 words and
   downstream outputs for an exact claim. A bounded-error study needs
   its own prospective limits and label. An integer digest of a partial
   tap, agreement of signs or an average error cannot replace that check.
4. Commit prior state before the unpredictable edit and seal candidate
   outputs before independent scoring. Keep target activations, scores,
   addresses, branch choices and timing channels inaccessible. Withhold
   whole families of worlds, deduplicate against training and prepared
   alternatives, and report the full denominator, including abstentions.
   Run deletion, wrong-state, sham, correct-state rescue, edit reversal
   and owner-content variation before timing. A changed checksum alone
   fails. The correct carrier must restore the useful answer.
5. Reconcile the operator and memory trace with the reference graph
   across CPU, guest and device. Count weight reads, products, traffic,
   peak live bytes, borrowed and additional clean bytes, time and all
   startup, fallback, verification and restoration work. Fusion, moving
   operations to another process or executing a shortened target path
   earns no whole-pass credit. Only an isolated post-seal evaluation
   oracle can be excluded from inference costs. Report its work separately.
6. At most one event per eligible baseline call. Require a necessary
   full reference miss against the tested alternatives, no target replay,
   correct replacement, useful dependence and restored ownership. Report
   event count separately from whole-workload savings. Subtract extra
   full invocations and charge partial work at measured cost. Require
   positive aggregate savings over the strongest applicable comparator
   under the frozen resource limits, with cold and amortized results and
   uncertainty by independent world. An ordinary solver that skips the
   same pass defeats exclusivity. A precision breach, unpriced work or
   inconclusive comparison leaves the verified catalytic count at zero.

This proposal authorizes no model contact. The next task is to derive
or reject a specific update and matched replacement on public evidence.
If it fails, preserve the obstruction. Do not narrow the question to
one block, retune the diagnostic kernel or issue a new draw on the relay.

## Reproduction and independent review

From Neo3000 with NumPy, compare against [the saved output](neo-whole-forward-audit.json).
The regression uses tolerances for changes in floating-point libraries.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -W error scripts/neo_whole_forward_audit.py
python3 -B -W error scripts/test_neo_whole_forward_audit.py
python3 -B scripts/test_neo_draw_guard.py
python3 -B scripts/neo_draw_guard.py --status
python3 -B tools/qwen35-small-probe/qtape/holo/paired/custody.py verify
~~~

The pinned DeepSeek lead and AGS delegate workers reviewed excerpts
as text, without tools or descendants. Their proposals are hypotheses.
I rejected the lead's one-block criterion and the proposed recurrent
slots as evidence, checked the actual loop and captured shapes, tested
mistaken pairings, recomputed exposure without chronology, and replayed
the frontier outside the swarm. The input action was a half turn, not
the single reflection one reviewer inferred. The affine residual 0.862
is an error, not an accuracy. These reviews share a model and do not
constitute independent empirical replications.

Local review handles

- Pinned lead 94341c74f63e2d710507, round 14
- Explored 9e12c0db6f634342b08d, 8fe650912588f857de8e, 26ab857af6b2546dc1d9, fa0fb558236726383a5b, 0ccc5f1b3bb0e13acc6b, 7f4c5e03503b3257570c, 5fbcd32ad45e38f7f8ff
- Worked 197a9f7d66c1a652aaa6, cee195ed2ec4bff54fbd, 61ce0789388caa20e6a8, 97e362a5cb217f050eb8, e363671d7dea3f42448a
- Reviewed 1d9e290231422d8b8902, 4ce86f277264b5834368, e2074b0ad84f988772e1
