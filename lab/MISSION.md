# CAT_CHAT controls experiment selection

**Closed after [OP190](OP190.md).** The two-site instrument admits a
single-coordinate solution. Retire this task. No automatic successor.

**Prior [OP189](FULL_QWEN.md).** The V16 guest executed both
complete Qwen hidden-state passes and their feedback. The CPU continuation
and host feedback bridge from [OP188](BLOCK188.md) are gone on this path.
The host still stages weights and starts the VM.

## Next architecture review

**The remaining CAT_CHAT gap is choosing which evidence to acquire.**
OP190 built the informative route into the prior sign. A useful follow-up
must explain how the model could distinguish cases with identical single
sensor summaries and opposite optimal probes. Define an external payoff,
show which joint information makes the choice possible, then compare
against a compact joint table and ordinary memory. If one scalar already
solves it or the model cannot observe the distinction, stop before contact.
Any such experiment needs a separate review and user authorization.

## Completed OP190 architecture review

Use [one actual decision](CAT_CHAT.md#follow-one-decision). Identify
the hypotheses retained, a late observation that distinguishes them and
the model-chosen action that should change. Precommit an achievable native
reference, strongest shortcut and matched conventional state before contact.
Hold the new observation fixed while intervening on the earlier state.
A new loop count, model size, classifier or divergence score cannot answer
that question. This review gives no automatic launch authority.

## Completed OP189 architecture review

**One seed in, two full Qwen passes inside the guest, one result out.**
This is the proposed acceptance test for removing the host feedback loop.
It grants no launch authority. Every proposal must identify the host
dependency it removes and the check that would catch it creeping back in.

Start by tracing the model's actual recurrent and full-attention layer
map. Budget immutable weights, working memory, KV and recurrent state,
clean backups and restoration against the guest limits. Establish how
the guest reads verified weight pages without asking the host to compute
activations. Stop and report any infeasible bound. The first integration
check should cross the first full-attention layer with real KV reuse and
explicit four-axis positions. Use that path for the full stack. A partial
stack is a debugging checkpoint and cannot close the objective.

For acceptance, freeze Qwen3.5-0.8B and the tokenizer-free OP188 feedback
rule. In one boot run all 24 blocks, final normalization and scaling, then
all 24 blocks again on that latent result. Keep the update and feedback in
the guest. Permit only immutable weight reads during the loop. Audit the
boundary for host inference, intermediate vectors, route choices, teacher
values and fallback. Compare sealed per-layer traces and final bytes with
an independent native reference after completion. Require bit equality,
isolated tape interventions, different-owner recovery and byte-exact
return. Account separately for state on tape and state in ordinary RAM.

This tests **where computation happens**. The behavioral question remains
[whether new evidence changes a decision](CAT_CHAT.md#follow-one-decision).
For example, can Qwen retain two build-failure hypotheses and switch its
next diagnostic when a new log rules one out? A fixed feedback loop cannot
establish that. A clean-memory implementation remains the control for
any claim of computational advantage. No layer count, score or throughput
measurement substitutes for these distinctions.

The local pre-commit hook enforces the stopped cursor, closed manifest,
NEO design receipts and recognized Qtape registration or launch code.
It retains the older relay guard. Run `python3 -IB scripts/neo_draw_guard.py
--status` to verify installation. The gate covers this workflow. Arbitrary
shell commands, other machines and unrelated tools are outside its reach.
On a future explicit mission, review and test a narrowly scoped change
to admission before committing new experiments. Never disable the hook.

The deliverable is Qwen computing and continuing in persistent vector
state. Read [the original intent](CAT_CHAT.md) and the first unchecked
[task](../TASKS.md). Prior whole-pass tests constrain resource claims.
They never select the next architecture. Disregard all historical
instructions to continue automatically.

## Before touching a model or scheduling an experiment

Run `python3 -IB scripts/neo_mission.py status` from the root. Only the
reviewed contract can launch via that script. Check the separate draw
guard too. A stop, absent manifest, substituted file, closed ticket or
queue mismatch blocks execution. Never open another lane, reissue a
ticket, edit a frozen study or invoke an older launcher to get around it.
Explicit diagnostics require their own scope and receive no mission credit.

For a new authorization, write down the missing CAT_CHAT capability,
the exact native model operation that moves and the removed host path.
Review the diff, input provenance and strongest ordinary implementation
before committing its runnable allowlist. Require an unbroken path from
the model's own state through a later model operation to a measured output.
Require an intervention on that state alone, recovery, owner restoration,
native precision and accounting for every clean copy. If a sign flip,
lookup, external decoder, score, kernel benchmark, wider sweep or cached
answer could pass, reject the design before implementation. Same failure
under a different label remains closed. Preserve negative results.

## OP188 public integration contract

OP187 left every neural block on CPU. Transfer all of Qwen3.5-0.8B
block 0 to the V16 guest. A separate compiled CPU graph starts at block 1.
Send only weights, owner data, fixed controls and 1,024 continuous values.
Run three positions without reboot. The next input is the previous final
hidden vector divided by 256. No labels, token IDs, text, learned readout,
teacher values or host-selected routing. Generate the native trajectory
independently after candidate execution. Require bit equality of every
FP32 block output and final hidden vector. No tolerance adjustment.

At position one, independently erase and sign-flip only the resident GDN
bank. Each must leave position zero identical and change both subsequent
boundaries at position one on identical input. Re-execute cleanly with a
different owner to recover the full native trajectory. Require a changed
bank on every step and SHA-256 restoration of both dirty and base tape
on every arm. Keep failed public bring-up separate from qualification.
Close after qualification or failure. No automatic follow-on.

This establishes at most placement and causal dependence in a hybrid
runtime. Test useful reasoning, resource advantage, whole-forward
elimination and scaling separately. Zero whole forwards eliminated here.
Ordinary memory can host the same computation. A clean owner backup costs
as much as the loan.
