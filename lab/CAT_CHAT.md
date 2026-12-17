# CAT_CHAT and the purpose of NEO

**[OP190](OP190.md)** tested a guest-selected instrument and ticket.
One coordinate suffices for the public task. Useful general revision
and learning which evidence to request remain open.

**[OP189](FULL_QWEN.md)** removed the host model and feedback bridge.
Qwen completed two guest passes with a predetermined feedback rule.

**[OP188 evidence](BLOCK188.md)** shows which Qwen computation has moved
into V16, the remaining CPU path and the controls that changed the result.

> [Mission gate](MISSION.md) overrides all successor instructions below.
> Check the queue before work. Whole-forward savings are a separate metric.

> Let them compute in there and when they have the answer they can come out.
>
> — Project owner, *Vector Brain*, line 516. [Original notes](#original-notes)

**The model should keep thinking, reading and writing in vector space across
operations and turns.** The goal is to take in more evidence, change course,
use tools and compose an answer the model has never seen. CAT_CHAT would
translate between that ongoing computation and the outside world. Text and
tool calls belong at the boundary. The internal path stays tokenizer-free.

The owner made the distinction explicit in *CAT DPT*, line 12919, asking
for “a regular LLM but with vectors instead of english.” A system that can
only retrieve a stored answer misses that requirement.

The original preference was mechanical translation. How to decode arbitrary
new meaning faithfully remains open. A hash can locate stored words given a
backing store. That alone cannot generate a new sentence. All prior context
should remain addressable even when only a small part is active. Charge the
store, retrieval, translation and working memory.

## Follow one decision

See [the OP187 resident pilot](RESIDENT.md) for a concrete implementation
of feedback, conditional reads, structured output and exact owner return.
Its two-bit solver sets a strict limit on the conclusions.

Imagine the model has two plausible explanations for a failed build. It
requests a log. A line in the reply rules out its favorite explanation.
Can it use the alternative it kept alive, choose the next check and explain
the revision without replaying the conversation?

For every architecture proposal or handoff, trace a concrete case like this.

1. **Write.** Which model output changes the persistent state? Identify what
   survives the turn, including unresolved alternatives and their evidence.
2. **Read.** Where does the model consume that state with new input? Show
   which next operation changes when the state is removed, corrupted and
   restored. Hold the new input fixed. Account for any choice made by the host.
3. **Translate.** Identify the actual external request or response. Keep
   intermediate decisions inside the model's computation. Decoding an
   intermediate answer and feeding it back as a prompt breaks this path.
4. **Return.** Separate intentional session updates from borrowed workspace.
   Verify byte-exact return of the borrowed tape. Count every retained copy,
   index and undo record. A surviving update needs an identified owner.

Record missing links openly. This example describes the intended behavior.
The [task board](../TASKS.md) controls execution.

## What the pieces contribute

These are proposed roles. The linked results show how far each has been tested.

| Piece | Role and evidence limit |
|---|---|
| CAT_CHAT and [Feral Resident](../../agent-governance-system/THOUGHT/LAB/AGENTS/feral_resident/PROJECT_CARD.json) | Translate external interactions and keep a resident state. The [CAT_CHAT project card](../../agent-governance-system/THOUGHT/LAB/AGENTS/cat_chat/PROJECT_CARD.json) documents deterministic messages and receipts. Its [context roadmap](../../agent-governance-system/THOUGHT/LAB/AGENTS/cat_chat/CAT_CHAT_ROADMAP_2.0.md) describes the small active set. |
| [HOLO](../HOLO.md) and [shared J-space](JSPACE.md) | Represent model structure compactly and carry meaning between models. Recovering weights and answering calibrated sign queries leave general communication open. |
| [Compass and Feral](FERAL177.md) | Use relations to guide the next operation. Neighborhood retrieval improved sign decisions. Arithmetic remained competitive. |
| [CAT_CAS and QEMU](CATCAS_KERNEL.md) | Borrow and return working memory. Restoration proves the owner got its bytes back. Test the effect on reasoning independently. |
| [NEO runtime](../CATALYTIC.md) | Connect the pieces so [model output drives later model computation](CATALYTIC_INFERENCE_NORTH_STAR.md). A frozen model inside a persistent process is one proposed route. |

## Two claims to keep separate

**Does the model use the state to reason?** Demand a useful new consequence
on held-out inputs at the required precision. Check for transcript replay,
host selection, answer tables and simpler readers. The [hidden chain](HIDDEN_CHAIN.md)
made its second read depend on the first. A compact table solved all 7,200
cases. That experiment did not require a reasoning model.

**Does borrowing save work?** Apply the [whole-forward decision](WHOLE_FORWARD.md)
against the strongest ordinary implementation under equal constraints,
including the same algorithm on conventional memory. The [embedding update](INCREMENT.md)
was exact on 300 edits. Ordinary addition matched it with half the distance
evaluations. A KV cache or faster update can be useful without establishing
either claim. Keep the [experimental gates](../AGENTS.md#before-choosing-the-next-experiment)
in force.

## Original notes

The links open the Shizzle vault. For a plain file reader, start at
`AGI/AGS/` in that vault and use the paths and line numbers below, checked
16 December 2026. In transcripts, distinguish the owner's words from the
assistant's proposals. The summary above stands alone on machines without
the vault or the sibling AGS checkout.

| Source | Vault file and lines | What to look for |
|---|---|---|
| [Vector Brain](obsidian://open?vault=Shizzle&file=AGI%2FAGS%2FAI%20Chats%2FGrok%204.1%20Vector%20Brain_1.md) | `AI Chats/Grok 4.1 Vector Brain_1.md` · 444, 516 | Living in vector space and translating when ready. |
| [CAT DPT](obsidian://open?vault=Shizzle&file=AGI%2FAGS%2FAI%20Chats%2FCAT%20DPT%2FGPT%205.2%20Catalytic%20Department_3.md) | `AI Chats/CAT DPT/GPT 5.2 Catalytic Department_3.md` · 11932, 12194, 12307, 12919 | Mechanical I/O, access to context, tools and original speech. |
| [CAT CHAT archive](obsidian://open?vault=Shizzle&file=AGI%2FAGS%2FAI%20Chats%2FCAT%20CHAT%2FClaude%204.5%20Sonnet%20Fractals_1.md) | `AI Chats/CAT CHAT/Claude 4.5 Sonnet Fractals_1.md` · 3935 | The same correction preserved in the CAT CHAT folder. |
| [Catalytic Time](obsidian://open?vault=Shizzle&file=AGI%2FAGS%2FCAT_CAS%2FCore%2FJournal%2F2026-05-21%20Catalytic%20Time.md) | `CAT_CAS/Core/Journal/2026-05-21 Catalytic Time.md` · 78–82 | The proposal to compute inside a compact representation. |
| [CAT_CAS Notes](obsidian://open?vault=Shizzle&file=AGI%2FAGS%2FCAT_CAS%2FArchitecture%2F%F0%9F%93%9D%20CAT_CAS%20Notes.md) | `CAT_CAS/Architecture/📝 CAT_CAS Notes.md` · 161–172 | Selective recall, projection and restoration. |
| [CAT_CHAT_2](obsidian://open?vault=Shizzle&file=AGI%2FAGS%2FCAT_CAS%2FRoadmap%2F%E2%99%A5%20CAT_CHAT_2.md) | `CAT_CAS/Roadmap/♥ CAT_CHAT_2.md` · 104–145 | A proposed bridge using a frozen model, competing hypotheses and a restoration ledger. |

For the implementation inventory, see [AGS inference sources](AGS_INFERENCE.md).
When a result changes, update the [checkpoint](CHECKPOINT.md). Keep the
original intent and the measured capability distinct.
