# NEO ∞ architecture review · 16 December 2026

> [Mission gate](MISSION.md) overrides all successor instructions below.
> Check the queue before work. Whole-forward savings are a separate metric.

**Later diagnostic.** [OP187](RESIDENT.md) feeds one guest result back into
the same Qwen sequence before selecting a second read. The two questions
and their ordering are supplied. A two-bit solver suffices.

**NEO ∞ successor decision · 16 December 2026.** [Whole-forward elimination](WHOLE_FORWARD.md)
governs the next autonomous experiment. Zero qualifying passes so far.
Earlier next steps below retain their original experimental scope. The
hidden chain and MPNet projection results do not advance this count.

**Decision.** Retire the 182–184 host-directed affine relay as a candidate for
autonomous composition. Keep it as a regression for calibration, dependence
and byte transport. Drop the proposed camera sweep from the frontier queue.
The next missing operation is a *second read selected by the first result*.
No fresh data, model, server, guest or receiver change in this review.

The scheduling error was mine. I kept following the nearest unresolved
experimental difference after arithmetic had already won. The automatic
successor rule and first unchecked task rewarded that choice. Even perfect
attribution of MiniLM's lower loss would leave the host choosing the law,
carrying the message and supplying the next call. The existing
[goal](CATCAS_KERNEL.md#the-first-chain) already asks for more.

## Reproduce the counterexamples

From Neo3000 at or after `6725d3d`, with the study Python environment:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B -W error scripts/neo_relay_counterexample.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B scripts/test_neo_draw_guard.py
```

The [replay](../scripts/neo_relay_counterexample.py) checks the opened
[184 result](neo-infinity-swap-184-result.json) against SHA-256
`03508f551363a661da139cf3c86140dec64f02201ba77d0d8354ed44f7504984`
and its listed files. Evidence base `8778f902caab12b41bd334096b185b3131a93ea2`.
Same 256 subjects in 128 pairs, two orders. These are post-opening
counterexamples, with no new confirmatory significance claim.

| Recipient | Message | MSE in both orders | Rank fractions | Dependence |
|---|---|---:|---|---|
| Arithmetic | Same decoded z | 0.0074588161 | 78.61%, 76.37% | Pass |
| Arithmetic | Zero instead of z | 0.0167138622 | 0%, 0% | Fail |
| Arithmetic | Direct Q19 buffer | 0 | 100%, 100% | Pass |

The first replacement gets the same private operands and decoded message.
It computes shift or reversal plus the appropriate private operand, divided
by √2. It implements both cuts and the partner swap. It reduces MSE 55.37%
relative to private only. The [scorer](../tools/qwen35-small-probe/qtape/holo/swap184/score184.py#L48)
excludes the arithmetic comparison from dependence and requires it separately
for advantage. That distinction worked. The original neural routes lost
124–128 of 128 pairs each to arithmetic. Substituting arithmetic **after**
decoding says nothing about removing the upstream Qwen encoder.
The direct row has access to the original input. Use it only to price a
whole-system alternative. Never compare it as if restricted to z.

**Second replacement.** Send each released frame through the original
split, lease, callback and join functions with ordinary host table reads.
All 320 frames matched bit for bit (32 batches × five payloads × two
assignments). This uses the recorded outgoing frames. It regenerates
neither their neural source nor a restoration certificate. [Study 184](SWAP184.md)
still reports 704 loans and 72 occupied returns. Identical payloads alone
cannot tell whether the guest ran. The two replacements answer separate
questions. They do not constitute an end-to-end model-free reconstruction.

## Seven architecture tests

Source paths below start at [qtape/holo](../tools/qwen35-small-probe/qtape/holo/).

1. **Model-native state.** Real frozen features enter the pipeline.
   [The factorization](SWAP184.md) reproduces all 20 heads to within
   2.83e-12 by fitting message and private operands and applying the law.
   Intervene on the proposed internal state before readout, retain all
   other inputs and transplant the matched state to rescue the changed
   endpoint. Require a later model operation to consume the change.
2. **Information accounting.** Q19 carries 16 int32 values (64 B), J32
   carries 32 binary64 values (256 B). Archive arrays occupy 10,059,776 B
   uncompressed per assignment including controls and evidence. Neither
   archive size nor wire width measures live workspace. Track simultaneous
   clean bytes across host and guest including maps, copies, stack, routing,
   recovery and verifier. Report borrowed bytes, immutable tables, weights,
   traffic, fresh evaluations and elapsed time separately.
3. **Unknown computation.** The sealed examples hid values. The evaluator
   and implementation knew both laws. No evidence here of a leaked key.
   Hold out world structure and compositions. Provide enough observations
   to identify the answer, withhold the route and answer from the caller.
4. **Endogenous selection.** [relay](../tools/qwen35-small-probe/qtape/holo/neutral182/experiment.py#L82)
   explicitly iterates DB and BD, chooses the weights and retains decoded
   intermediates. A late instruction selecting a precomputed head would
   repeat this problem. Intervene on the first result and observe the
   second address change inside one fixed reader.
5. **Tape necessity.** [lease](../tools/qwen35-small-probe/qtape/holo/compact179/compact.py#L113)
   has the payload in host rows 1–8 and requests those keys in order.
   Compare an ordinary buffer and compact table with the same public
   inputs, allowed precision and total budget. Remove the loan and every
   shadow copy. A correct ordinary implementation defeats a necessity
   claim at that budget. A cheaper exact return can still earn a resource result.
6. **Recursive closure.** The two-step loop explicitly projects 16 values
   alongside a cut control before re-entry. Test a third hop without a
   new head, host decoding, history replay or per-depth metadata. Prove
   preservation of the state interface, error bound, ownership and
   restoration at h + 1. A finite success alone cannot establish induction.
7. **Scaling separation.** Charge initialization, recomputation, retained
   state and recovery. Vary useful depth independently of live bindings.
   Compare against the best compact algorithm including caching under
   matched utility, precision and residency. Count only correct additional
   work. A fixed saving per step leaves a constant fresh-work fraction.
   The goal needs a mechanism that can drive that fraction toward zero.

## What transfers from the current catalytic frontier

I verified saved evidence offline in AGS under `THOUGHT/LAB/CAT_CAS/active`.
The local OP166 harness has its own conditional address contract. These
results do not upgrade its guarantees automatically.

- `birth_of_a_compass/neon_compass_aids/knowability_bridge/v16` at
  `46728c4ff`, `python3 -B v16.py --verify`. Borrow the integer reversible
  chain and verify rollback of all 16,384 bytes. The 96 B recovery option
  depends on reproducible inputs or the limited fault model in TRANSFER.md.
  OP56's 25.085× computation improvement became 1.1085× end to end.
- Under `c_wall_2_multitape/catalytic_2026` I ran
  `python3 -B -W error run.py --verify` in both directories.
  `geometry_tree` (KBQA-20261216221041, 18 receipts) reuses one 17-word
  slice in postorder when child lifetimes permit. At depth ten the random
  workload activated zero of 1,023 nodes. Charge the remaining stack
  separately and measure useful activity before importing any speedup.
- `geometry_fixed` (KBQA-20261216222808, 31 receipts, results SHA-256
  `4cbf3c525f63e3e3c40957e89c63ea74ed31d7c711e50e4160ad14fbe2714f81`)
  reduces timing spread to at most 1.057× on two workloads. It spends
  46,976 read-only bytes and retains data-dependent addresses. Compare
  fixed work and shared lifetimes only after the computation is useful.
- GRAPH-20261216221224 (Study 252, `e55592caf`) motivates perturbing
  a shared anchor across readers. Multiple readers can share one error.
  Its numerical threshold has no demonstrated interpretation in NEO.

## Next decision and enforcement

Build the public full-information reference first. Supply a continuous
binding stream once. Then seal the history and reveal a start and late
cue. Construct two distinguishable branches with different endpoints.
The cue changes an input to the first read. The returned value alone
selects the second address. Expose neither an operation ID nor a path
to the scheduler. Change an interior edge, permute presentation and
perturb a shared nuisance independently. Require the predicted endpoint
to change only for the causal edits. If a full reference cannot solve
the worlds, reject the fixture. Keep the compact table as a competing
solver. Its success defeats claims that the neural path is required for
task accuracy. Price its storage and time before claiming an advantage.

Before fresh data, a changed mechanism must survive public state deletion,
wrong-state substitution and rescue, and beat the relevant replacement
on its declared capability or measured resource axis. Fix the independent
world as the sampling unit. Freeze code, receiver, controls, precision,
margin, failure rule and uncertainty analysis before opening new worlds.
A precision failure or unexpected shortcut stops promotion even if the
aggregate improves. No new experiment ID to rehabilitate the same claim.

- [AGENTS.md](../AGENTS.md#before-choosing-the-next-experiment) takes
  precedence over automatic continuation. [TASKS.md](../TASKS.md)
  records the replacement task. Lead with the strongest rejection when
  reporting. Preserve prior evidence and separate diagnostics.
- From the repository root run `python3 -B scripts/neo_draw_guard.py --status`.
  Before a legacy draw run it with `--preflight`. Exit 1 intentionally
  closes this lane before key creation. A genuinely different mechanism
  needs a separate tested admission rule tied to its public evidence.
- The local pre-commit hook checks the effective staged index at the
  design commitment required by the old study controllers. It rejects
  edits to neutral/cal/swap/relay designs and late seals in the
  `lab/**/neo-infinity-` namespace, plus legacy key/packet shapes in
  staged `lab/**/neo-*.json` up to 64 KiB. A structurally identical
  unrelated commitment can also match. It allows ordinary results and
  implementation work. A temporary index verified both rejections and
  the permitted result without altering staged work.
- This is local workflow enforcement. Git hooks can be skipped and
  independent runners can ignore them. New installations need
  `python3 -B scripts/neo_draw_guard.py --install` from the reviewed commit.
  It refuses custom paths or a conflicting hook. A new checkout or changed
  hook needs explicit verification. There is no general detector of
  scientific validity.

## Review record

The pinned AGS DeepSeek lead withdrew the prior recommendation to use the
relay as a decisive composition test. Seven exploratory, five focused and
three fresh adversarial reviews used `opencode-go/deepseek-v4.1-flash`
with no helpers. Workers reviewed supplied material. I checked their
claims against source and receipts and implemented the controls. I rejected
the suggested universal 10% byte threshold and any inference of key leakage.
These reviews are suggestions, not independent experimental replications.

Local review handles (SHA-256 prefixes of session IDs)

- lead 94341c74f63e2d710507
- explored 97fbe0d6e8b0635ae51c, a4a8d7285e6c48336ca1, f13b6ee7ed6e61f2401e, 38d700cda73292d41320, 589abf1086d4cbaa4aa5, 0dc9d2de2040bf7b9cf5, 1a54bbf3967798e78bc3
- worked 12b934e4b76530627494, 7bcdd5519ff5a250299b, f1b1eeb0027b7f747cb2, c790c762a683c36d0580, 07f9caff4f19627baa2e
- reviewed 16cfefbe0d9673560447, 527fae890533cd176a10, 4b9b5144c08d0eb69a76
