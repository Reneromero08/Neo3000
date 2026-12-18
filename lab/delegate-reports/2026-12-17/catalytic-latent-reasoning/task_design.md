# catalytic-latent-reasoning / task_design

worker_ref `12070352ccf668d52ee9` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `625f58586238827f01bd7945ce7f4e8cfc9baa127418f62d6d6d5bfa1f5faf16` · input_sha256 `d44f73a0fd7858d75857c76aaf992efbb83a83a0aecfd5f70d1c8dde917935a5`

---

# CAT-SWITCH: a text task family for latent hypothesis upkeep and switching

**Evidence status.** This is a design, not a result. The observations below come only from the supplied brief: `lab/CAT_CHAT.md` (“Follow one decision”, steps 1–4), OP190/OP191-draft, and the V16 note. Everything labelled **inference**, **prediction**, or **threshold** is proposed and untested. No files, tools, models, or executions were used.

## 1. What the task measures

Each episode is a short, realistic troubleshooting case in ordinary prose. Four candidate explanations remain. A handover names one as the current favourite. The model has four or five diagnostic checks with opaque IDs, natural-language descriptions and costs. It must:

1. choose the first check;
2. read the returned tool output or log;
3. choose the next check, whether or not the evidence eliminated the favourite;
4. read the second output;
5. issue the final corrective action.

The primary measure is an **external exact-match sequence score**: first check correct **and** next check correct **and** final action correct. Text is never judged by an LLM.

This directly instantiates the case in `lab/CAT_CHAT.md`: the favourite may be eliminated while an alternative retained from the initial briefing determines the next check. It does not test catalytic borrowed-memory restoration; that needs the separate byte-exact owner-return harness.

## 2. Formal episode and normative policy

Latent generator objects:

- `H = {h1,h2,h3,h4}`: four possible causes; exactly one is true. The handover names favourite `f ∈ H`; `f` is not always true and is not always eliminated by the first result.
- `D`: four or five diagnostic checks. Each check `d` is a deterministic binary map `o_d : H → {0,1}`. Its two possible observations are rendered as realistic status lines, readings, timestamps or log excerpts, never as a hypothesis name.
- `c(d)`: a small stated cost.
- `a(h)`: the corrective action for cause `h`. Action descriptions map one-to-one to causes. All diagnostic and action IDs are randomly assigned per episode.

Frozen decision rule at surviving set `B`:

```
worst(d,B) = max over observations y of |{h in B : o_d(h)=y}|
choose d minimising (worst(d,B), c(d))
```

The generator rejects episodes with a tie after cost. At `|B|=4`, the selected first check therefore makes a 2/2 split. Its observation leaves exactly two hypotheses. The second check splits that pair 1/1. Final action is `a(h)` for the surviving true cause.

Host behaviour is deterministic: it executes any valid requested check under the hidden true cause and returns that check’s output. Primary score `S` is 1 only on the canonical sequence. Final-action accuracy is also scored separately, so an agent is never penalised twice by the parser. Invalid IDs count as wrong; timeouts and missing outputs count as wrong with no item exclusion or retry.

**Inference:** four hypotheses, two binary partitions and a stated rule keep the semantic depth low enough that text CoT on 0.8B/2B is plausible. That is not established. A pilot must show text CoT above chance on dev before a latent comparison is informative.

## 3. Real text and held-out structure

The prose is generated from a typed semantic graph, then realised by a separate linguistic grammar.

**Semantic mechanisms.** Eight families define *why* a check sees or misses a cause, for example:

- temporal ordering: a reboot, backup or handoff happened before or after an event;
- flow direction: a probe sits upstream or downstream of a component;
- routing/handoff: which queue, technician or process receives an item;
- shared-resource ownership: which job held a lock or batch;
- configuration override: which of two settings is effective;
- clock alignment: which timestamp belongs to which zone or scheduled window.

Four families are reserved for test. The others supply dev and training-free baseline development.

**Realisation families.** Curated lexicons and sentence plans produce active/passive clauses, relative clauses, appositives, pronouns and ellipsis, clause reordering, mixed formal notes and informal handover remarks, varied numeric and time formats, and domain skins. Relevant facts are interspersed with true but irrelevant log lines and distractor observations. Cue position, sentence length, ID order and option position are balanced against the answer.

At test, models see unseen semantic families, unseen realisation families and unseen combinations of them. The rules needed to solve an item are all present in ordinary text; no specialist world knowledge is required.

### Matched counterfactual pairs

Each independent base seed produces two twins with the **same multiset of content cues**, the same menus, IDs, costs and truth/action apparatus, but a reversed relation. Examples of the transformation are “A precedes B” ↔ “B precedes A”, or “A feeds B” ↔ “B feeds A”. Function words and syntax may differ under paraphrase; the content propositions and lexical items are preserved.

Two types are generated:

- **Type A, initial-binding twins.** Reversing a relation in the briefing changes which check is optimal first. Acceptance requires different first checks, different canonical second checks and different final actions.
- **Type B, post-evidence twins.** Both twins have the same optimal first check. The returned log contains the same cue items, with temporal order or scope reversed, so the favourite is eliminated in both and the optimal next check differs. Acceptance requires `d2(A) ≠ d2(B)`.

For a multiset-invariant classifier, the twins have identical inputs, so it must assign the same answer to both and cannot exceed 50% pair accuracy. A model exploiting word order, template shape or label position is attacked by held-out realisation families and label randomisation.

## 4. External scorer and shortcut audit

### Scorer

The scorer reads only a frozen interface field: a check ID or action ID. Optional explanation text is ignored for correctness but counted as generated thought. The scorer has the hidden cause, canonical tree, randomised IDs and intervention ledger. It reports first-check exactness, switch-step exactness, final-action exactness, all-three sequence exactness, valid-format rate, generated tokens and boundary crossings.

### Analytical shortcut audit — not an empirical attack result

| Candidate shortcut | What it can do | Redesign against it | Residual risk |
|---|---|---|---|
| Parsing cue keywords or a fixed regex | Solves dev templates if a phrase reliably maps to a check | Answer IDs randomised; causes and observations never named directly; held-out paraphrases, passives, pronouns and clause reordering; pairs reverse argument roles | A hand-written syntactic/semantic parser could still solve it. That is language parsing, not a keyword shortcut, but it is a real compact-solver route. |
| Bag-of-words, TF-IDF or multiset classifier | **Provably at most 50% on matched twins** if invariant to token order | Type A and Type B twins preserve content-cue multiset while flipping the correct target | An order-sensitive n-gram classifier is not defeated by this argument alone. Its generalisation must be probed on held-out structures. |
| Small prompt classifier or compact lookup table | May memorise dev domain, clause shape or option position | Held-out domains and structures; random opaque IDs; balanced labels, positions and lengths; irrelevant log distractors | A sufficiently expressive trained model may learn grammar. It is not a non-language table. |
| Tests of favourite, cheapest check, or “always switch” | Solves some episodes without reading evidence | Costs are assigned so cheapest need not be informative; confirm and retain branches balance switch branches; the 2/2 rule depends on reading the mechanism | Simple policies remain useful process controls and must be reported. |
| Direct extraction from log wording | Could bypass initial reasoning if logs said “H2 excluded” | Logs contain only physical readings, statuses and events; they never name hypotheses, checks’ partitions or actions | Natural log semantics can still be learned. |

**Honest limit.** It is impossible to make a deterministic, procedurally generated benchmark unsolvable by every compact non-language solver. The generator plus its grammar is itself a finite symbolic solver, and a hand-built semantic parser or constraint solver can recover the stated rules. What this design can establish is narrower: shallow keyword, bag-of-words, fixed-template, position and lookup shortcuts cannot explain an above-chance paired result. Claims about parser-level solvers must be tested empirically, not asserted impossible.

## 5. Arms and intervention checks

All arms use the same frozen base weights, prompts, external menu and greedy decoding. Each turn every arm receives the full **external** transcript: original briefing, its own prior public checks and returned outputs. Only the text CoT arm may additionally generate private thought tokens, and those enter its own later context.

- **No-thinking:** one ordinary forward pass per action over the external transcript; no private tokens and no latent refinement.
- **Text CoT:** private reasoning tokens before decisions, under a frozen cap. These are real decoded text serving as scratchpad. All output thought tokens are counted.
- **Latent intact:** persistent vector working state `W` carried across turns; no private thought is decoded. Internal refinement steps per observation are selected on dev and frozen. Public actions still cross the token boundary.
- **Transcript-replay:** same per-turn internal refinement budget as latent, but `W` is discarded and rebuilt from the full external transcript each turn. This tests whether persistent private state adds anything beyond fresh recomputation from text.
- **Latent cut:** before a designated decision, `W` is reinitialised as for an empty history while the new boundary input and external transcript are held fixed.
- **Latent corrupt:** `W` is replaced by a norm-matched workspace from an unrelated episode at the same stage. A no-op restore control checks that merely touching the intervention interface has no effect.
- **Latent swap:** `W` is replaced by the matched twin’s workspace at the same stage, with the current transcript fixed. On Type A this is before the first decision; on Type B it is after the common first result and before the second check. The specific prediction is a shift toward the twin’s correct next check.
- **Latent rescue:** the intact workspace snapshot is reinserted after cut or corruption. This snapshot is held by the evaluation harness and is unavailable to the model. It is an intervention instrument, not a clean-backup implementation of catalytic memory.

The model boundary counts public action decodes plus separate private-thought decodes. Intact latent should have zero private-thought decodes by construction. Its total decode count is therefore the three required public decisions. CoT adds a private decode wherever it thinks. Input-side tool-result crossings are equal across arms and reported separately. Hardware compute and token counts are also reported; “fewer boundary crossings” is not a claim of fewer FLOPs.

## 6. Primary claim, sample sizes and frozen thresholds

### Claim

Conjunctively, on held-out structural and realisation families:

1. **Quality:** intact latent reasoning is noninferior to text CoT on sequence score `S`, and reaches a useful absolute level.
2. **Boundary efficiency:** intact latent achieves that quality with fewer output boundary crossings because it emits no decoded private thought.
3. **Causal state:** removing, corrupting or swapping the carried latent workspace changes the decision in the predicted direction, rescue restores it, and fresh transcript replay does not match intact persistence.

### Units and sample size

The independent unit is a **base scenario seed**, which generates a matched twin pair. Twins are clustered, not treated as independent.

- Dev: 512 seeds, used only for prompt and arm operating-point selection.
- Primary test: **1,536 independent base seeds = 3,072 episodes**, split evenly over four held-out semantic families, balanced across Tur A and Type B, realisation variants, switch/retain branches and domain skins.
- A separate 512-seed reactive-control set checks simple policies and invalid-input handling. It is secondary, not pooled into the primary claim.

Paired analysis averages twins within seed or uses a seed-cluster bootstrap. With 1,536 clusters, assumed paired discordance up to 0.25, and one-sided alpha 0.05, a 4-point noninferiority margin has roughly 80% power under the conservative independent-discordance approximation. This is a design calculation, not a guarantee.

### Frozen thresholds

| Component | Frozen success condition |
|---|---|
| Model and protocol | Primary: Qwen3.5-0.8B BF16, CPU, greedy, fixed prompt and menu. 2B is exploratory on the same seeds, not pooled. No test-time prompt or threshold changes. |
| Quality | One-sided 95% cluster-bootstrap lower bound for `S_latent − S_textCoT` is greater than **−0.04**; latent point estimate `S_latent ≥ 0.60`. Superiority is not required to claim “matches or beats”; it is reported separately. |
| Boundary efficiency | Intact latent emits zero private-thought decodes on at least **99.9%** of episodes; mean total output decode count is at least **1.5 lower per episode** than text CoT, and lower in at least **90%** of paired episodes. |
| Causal removal at the switch checkpoint | Mean `S_intact − S_cut ≥ 0.10`, with one-sided 95% bootstrap lower bound above 0. |
| Causal corruption | Mean `S_intact − S_corrupt ≥ 0.08`, with lower bound above 0. |
| Twin swap | After insertion of the twin workspace, probability of the twin’s canonical next check increases by at least **0.10** relative to intact current-twin behaviour, and probability of the current twin’s target falls by at least **0.10**. |
| Rescue | Restored accuracy is within **0.02** of intact and output agreement with the intact deterministic run is at least **0.98**. No-op intervention agreement is at least **0.99**. |
| Persistence beyond replay | Mean `S_intact − S_transcript-replay ≥ 0.05`, with one-sided lower bound above 0. If this fails, intervention dependence may still be observed, but persistent private state cannot be called necessary. |

All components are required for the combined claim. Component results and failures are reported even when the conjunction fails.

## 7. Limits and decisions for the coordinating agent

- **Plausibility is untested.** A 0.8B model may not manage four hypotheses and two prose-derived partitions. The 0.60 absolute floor could simply fail. That would reject the claim, not warrant lowering the bar after test. A pilot on dev should determine whether the primary model is 2B rather than 0.8B before thresholds are frozen.
- **The task cannot prove non-language solvability is impossible.** It can defeat named shallow baselines empirically. Actually running TF-IDF, n-gram, regex, table and small-classifier probes is necessary before claiming shortcut resistance.
- **Transcript replay is a serious falsifier.** If it matches intact latent, most of the work may be fresh in-context recomputation rather than carried latent state.
- **Interventions can be confounded by distribution shift.** Unrelated norm-matched donors, no-op restore and rescue reduce this risk but do not eliminate it.
- **This task does not validate catalysis.** Rescue uses an evaluation-held copy. Reversible updates without a clean backup and exact owner-byte return remain a separate memory experiment.
- **Owner decisions needed:** the absolute quality floor, whether text CoT is capped by tokens or compute, and which four semantic families and realisation families are sealed as test-only before any development run.
