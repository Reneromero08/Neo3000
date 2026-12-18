#!/usr/bin/env python3
"""Build the catalytic-latent-reasoning design batch (text-only)."""
import json, os, pathlib, sys
NEO = pathlib.Path(os.environ.get("NEO_ROOT") or pathlib.Path(__file__).resolve().parents[4])
H = NEO/"tools/qwen35-small-probe/qtape/holo"
def rd(p, a=None, b=None):
    t = pathlib.Path(p).read_text(errors="replace").splitlines()
    return "\n".join(t[(a or 1)-1:b])
def blk(n, t): return f"\n===== {n} =====\n{t}\n"

RULES = ("TEXT-ONLY DESIGN WORK. Do not claim execution. Forbidden for you and any helper: VM startup, GUI, host input, "
 "USB, libvirt, destructive operations, worktrees, clones, checkout copies, RAM-backed scratch, model launches, commits. "
 "No secrets or held-out answers are in this brief.")
GOAL = ("Design CATALYTIC LATENT REASONING for NEO3000. Owner intuition (CAT_CHAT): a regular LLM that thinks, reads and writes "
 "in vector space; tokens become vectors and vice versa mechanically only at the boundary; it keeps all context, keeps "
 "unresolved alternatives, takes late evidence, chooses its next step and revises without decoding intermediate thoughts "
 "to tokens. CATALYTIC: that latent working state lives on borrowed occupied memory, updated reversibly WITHOUT a clean "
 "backup copy, and the lender's bytes are restored exactly. Lessons: OP190/OP191-draft stripped Qwen's language competence "
 "(synthetic 64-slot count vectors + fitted linear heads) so a compact solver (single coordinate / 10-line routing solver, "
 "192/192) always won; and the V16 guest restores by copying a full clean 'backing' copy (not catalytic). Hardware target: "
 "Qwen3.5-0.8B/2B BF16 (hybrid: 18 gated-DeltaNet recurrent layers + 6 full-attention layers, 1024/2048 hidden), CPU-native "
 "first, later the QEMU V16 guest which already runs both 24-block passes bit-exact in integer-emulated FP. " + RULES)

C = blk("lab/CAT_CHAT.md (owner intent)", rd(NEO/"lab/CAT_CHAT.md", 1, 75))
jobs = [
 {"id": "latent_feasibility",
  "assignment": ("Determine how a FROZEN Qwen3.5 can reason in latent space without training. Evaluate: (a) 'soft thinking' "
   "style continuous concept tokens = probability-weighted mixture of input embeddings fed back instead of a sampled token; "
   "(b) feeding last hidden state directly (Coconut-style, which needs training); (c) KV/recurrent-state-only continuation. "
   "State what you know of the literature with exact titles/years and flag uncertainty; do not invent numbers. For each: "
   "does the vector stay on the model's input manifold, what breaks in a hybrid DeltaNet+attention model, how to translate "
   "out at the boundary (LM head), stopping rule, and cost per latent step vs a text step. Give the precise algorithm for "
   "the most viable option, including temperature/top-k of the mixture, and the matched TEXT chain-of-thought control. "
   "Specify the causal tests: cut/corrupt/swap the latent thought vectors and the recurrent/KV state while holding the new "
   "evidence fixed, plus rescue."),
  "context": C + blk("OP189 guest loop (current fixed feedback x/256)", rd(H/"loop/loop.h"))},
 {"id": "task_design",
  "assignment": ("Design a task family in REAL TEXT that tests the CAT_CHAT behaviour: hold two+ hypotheses, request a "
   "diagnostic, receive evidence (a tool output/log) that rules out the favourite, switch, pick the next check, and give a "
   "correct final action, where Qwen3.5-0.8B/2B plausibly can do it with text CoT. Requirements: procedurally generated but "
   "linguistically varied (templates + paraphrase + distractors) with held-out structural families; an external scorer; "
   "matched counterfactual pairs where identical individual cues require opposite next diagnostics; arms: no-thinking, text "
   "CoT, latent thinking, latent with state cut/corrupt/swap/rescue, transcript-replay. Run the SHORTCUT AUDIT yourself: what "
   "keyword/regex/bag-of-words/small-classifier/compact-table solver would solve it, and redesign until a non-language "
   "compact solver cannot (say honestly if impossible). Define the primary claim: latent reasoning matches or beats text CoT "
   "at equal quality with fewer boundary crossings, and the latent state is causally necessary. Give sample sizes in "
   "independent units and frozen thresholds."),
  "context": C},
 {"id": "reversible_tape",
  "assignment": ("Design BACKUP-FREE catalytic storage of Qwen latent working state on the V16 dirty tape, replacing the "
   "'backing' copy shown below. Use register-program / Buhrman-Cleve-Koucky-Loff-Speelman ideas: tape word t holds unknown "
   "owner data tau; write a value v as t <- tau + v (mod 2^32 on the raw FP32 bit pattern) or XOR; read v as a difference "
   "using a recomputation; undo by subtraction. Work out concretely for: the feedback vector, one recurrent tile, saved keys. "
   "How is v read when tau is unknown (difference of two reads; or compute-uncompute pairs)? What clean registers remain "
   "(count bytes)? What extra compute (how many recomputations per read)? How are numerical rounding/FP non-associativity "
   "avoided (integer emulation is already bit-exact)? Kill controls: drop the inverse -> restoration must fail. Compare clean "
   "bytes vs the current 14,336-byte backing. Give C-like pseudocode against the loop below."),
  "context": blk("loop/loop.h", rd(H/"loop/loop.h")) + blk("revision/guest.c (borrow/restore with backing)", rd(H/"revision/guest.c", 30, 65))
   + blk("FULL_QWEN storage table", rd(NEO/"lab/FULL_QWEN.md", 115, 135))},
 {"id": "adversary",
  "assignment": ("Act as the adversary against this program before it starts. List every way 'catalytic latent reasoning' "
   "could collapse into a small basin: latent thinking that only matches text CoT because it is effectively greedy decoding; "
   "a win explained by KV caching or prompt caching; a task solvable without language; latent state that is readable but "
   "unused; catalytic storage that saves bytes only because recomputation is uncounted; restoration that holds while the "
   "useful update is lost. For each, give the precommitted control that detects it and the result that would retire the "
   "claim. Then state, in one paragraph, what a PERFECT outcome would establish for CAT_CHAT and what it still would not."),
  "context": C},
]
payload = {"goal": "Design catalytic latent reasoning (text-only). Report concrete, citable, falsifiable designs with uncertainty.",
           "context": GOAL, "jobs": jobs}
pathlib.Path(sys.argv[1]).write_text(json.dumps(payload))
print({j["id"]: len(j["context"]) for j in jobs})
