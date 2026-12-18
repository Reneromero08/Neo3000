# catalytic-latent-reasoning / latent_feasibility

worker_ref `bd4467dbcec3b834e08f` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `a0e0ab8a59692d1556595d3ac5f23f5ca79901bfc3a8f6a7100b62d006bf7ee6` · input_sha256 `9de6baab738311fa1afda38131fadcaf93eed4fc18ea06a83ae51255150a6be6`

---

## Frozen-Qwen latent reasoning: design and falsification plan

**Scope.** Text-only design; nothing below is an execution claim. The only model facts I use are from the shared brief: a frozen 24-block Qwen hybrid with 18 gated-DeltaNet layers and 6 full-attention layers, hidden widths 1024/2048, applied to the CPU/V16 target. Exact embedding tying, head dimensions, gate equations, state layout, normalization details and chat-template boundary tokens must be read from the actual checkpoint before implementation.

### Bottom line

- **(a) Soft-thinking mixture is the only viable frozen starting point.** Feed a probability-weighted mixture of native input embeddings, using the native LM head to form the weights. It keeps each virtual input inside the convex hull of the model’s token embeddings and requires no fitted head or new coordinates.
- **(b) Direct last-hidden-state feedback (Coconut-style) is not viable frozen.** It is off the model’s input manifold and needs training to make the hidden state a usable next input.
- **(c) KV/recurrent-state-only continuation is not a standalone thinking step.** Those states are memory, not an autonomous transition function. A new query vector still has to enter the decoder; choosing that vector reduces to (a), (b), or an ordinary token embedding.
- **(a) is still vocabulary-anchored.** Computing mixture weights requires running the LM head to a token vocabulary at every internal step. That is not strictly “tokenizer-free” reasoning; no token is sampled or externalized, but the computation remains coupled to vocabulary. If the coordinator requires a strictly vocabulary-free internal path, the frozen model does not provide one here.
- **(a) saves no forward passes.** One latent thought costs one full 24-block forward, plus a small mixture cost, versus one text token. Its possible value is avoiding commitment to a single token, not lower compute.
- **Catalytic memory restoration is unresolved by this design.** The reasoning state is Qwen’s ordinary residual/recurrent/KV state. Nothing here shows that it can live on borrowed occupied memory and be reversed without a clean backup. Deterministic replay can avoid keeping a state backup for causal tests, but replay is not proof of byte-exact lender restoration.

---

## What I know from the literature, with uncertainty

1. *Coconut: Training Large Language Models to Reason in a Continuous Latent Space* — preprint first posted around December 2024; I recall it as Hao et al. I cannot verify venue/version details here. Its central mechanism is to use a last hidden state as a continuous thought fed into the next position, and it requires staged training/curriculum to make that work. I would not rely on recalled benchmark numbers.

2. *Soft Thinking: Unlocking the Reasoning Potential of LLMs in Continuous Concept Space* — 2025 preprint; author list and identifier I cannot verify in this text-only setting. My recollection is that it is training-free and replaces a sampled token with a weighted mixture of token embeddings derived from the model’s predictive distribution. I do **not** recall or claim its exact top-k, temperature, stopping rule, or effect sizes. The concrete values below are my proposed design defaults, not attributed to that paper.

I am not aware of a verified frozen-model result specifically for a Qwen gated-DeltaNet plus full-attention hybrid. That is an inference gap, not evidence of failure.

---

## Evaluation of the three options

| Option | Vector entering model | On input manifold? | What happens in the hybrid | Boundary translation | Stopping | Cost per step |
|---|---|---|---|---|---|---|
| **(a) Soft mixture** | \(x=\sum_i q_i E_i\), \(q\) a renormalized top-k predictive distribution | In the **convex hull** of embedding rows. With \(K=1\) it is an exact token input; with \(K>1\) it is generally an interior point never seen in training. No fitted encoder. | Mechanically accepted by all 24 blocks. The 6 attention layers append soft keys/values; the 18 DeltaNet layers update recurrent state from a continuous input. Because DeltaNet gates/updates are nonlinear, updating on a mixture is **not** the average of updating on each constituent token. | Native LM head. No fitted probe. | Host block budget, optionally early exit on a native boundary action. No trained “end of thought” signal exists. | One full forward + top-k softmax + \(K\)-row embedding weighted sum. Slightly more than a text step; consumes one attention KV position exactly like text. |
| **(b) Direct hidden state** | Current final hidden state, perhaps normalized/rescaled, fed as next input | Generally **no**: direction and scale come from the residual stream/readout regime, not the input-embedding distribution. Rescaling is a guess, not a learned alignment. | More dangerous in hybrid recurrent layers: 18 layers of nonlinear recurrent updates see an out-of-distribution input, potentially compounding drift or gate saturation. Attention KV still accepts it, but that does not make it meaningful. | Native LM head exists, but hidden state was not optimized to be recycled as input. Output may be degenerate or overconfident. | Coconut uses trained latent positions/markers and curriculum. Frozen model has no learned latent stop condition. | Similar to (a), slightly cheaper because no mixture sum, but not usable as a primary design. |
| **(c) KV/recurrent-state-only** | Nothing new; trying to let existing state “continue” | Not applicable: no input vector enters. KV entries live in key/value space; recurrent state lives in its own memory space. Neither is an input embedding. | Decoder layers only advance when a new position arrives. You cannot advance only attention KV while leaving DeltaNet untouched: every new position passes through both. A fixed “continue” token is an input choice and becomes (a)/(b)/ordinary token feeding. | No query means no native LM-head readout at a new position. You can read a cached old position, but that is not a new thought. | Not defined. | No new position means no computation and no thought. Useful for retention across external events, not reasoning by itself. |

### Why the hybrid matters specifically

For a soft vector \(x_l\), each of the six attention layers projects it to queries/keys/values and appends a new KV entry. Later virtual steps can attend to it. Each of the 18 DeltaNet layers computes gates and a delta update from the current hidden and modifies its recurrent matrix. Therefore every latent thought is real memory traffic in both components, not a side-channel vector sitting outside the model.

Two consequences follow:

1. **Soft mixing is not semantic averaging.** The decoder’s nonlinear gates do not commute with the mixture. “Keep both alternatives” is a hypothesis to test, not a guarantee; the mixture may act as an unfamiliar blend that collapses or interferes.
2. **Every latent step consumes position budget.** A virtual thought is a new position with a new RoPE index in attention layers and a new recurrent timestep in DeltaNet layers. Positions must not be reused for distinct thoughts. Attention KV grows with every virtual step; recurrent memory stays fixed-size but is overwritten by the update.

The strongest literature-unverified risk is accumulated drift or interference across soft virtual positions in the 18 recurrent layers. That is exactly what the causal tests below should detect.

---

## Precise algorithm for option (a)

### Notation and invariants

- Frozen decoder \(F_\theta\), native input embedding rows \(E_i\), native output/unembedding matrix \(U\), final normalization \(N\). Do not add adapters, fitted projection heads, synthetic count slots, or hand-built coordinate bases. This respects the OP190/OP191 lesson that replacing Qwen’s representation with fitted synthetic vectors can destroy its language competence.
- State \(S=(S_{\text{attn}},S_{\text{rec}},\text{any auxiliary local-conv state})\), containing the six attention KV caches and 18 recurrent states plus any per-position auxiliary state the actual implementation requires.
- Real external text/tool-reply tokens are fed normally via \(E_i\). They update both state components.
- A latent step uses a fresh next position, exactly as a real token would.
- The core loop is a single forward trajectory. It does not branch or roll back, which would require state copies incompatible with the no-clean-backup constraint.

### Core mixture rule

At the current hidden state \(h\), form native logits \(z=U\,N(h)\). Let \(I=\operatorname{TopK}(z,K)\) with deterministic tie-breaking by lower token ID. Use:

\[
q_i=\frac{\exp(z_i/T_{\text{mix}})}{\sum_{j\in I}\exp(z_j/T_{\text{mix}})},\qquad
x_{\text{lat}}=\sum_{i\in I}q_i E_i .
\]

Proposed primary configuration:

- **\(K=32\)**, renormalized over the top 32 tokens.
- **\(T_{\text{mix}}=1.0\)**, preserving the model’s native predictive distribution within the truncated support.
- **No sampling**, no top-p, no repetition penalty, no logit bias.
- Accumulate the weighted sum in higher precision and round once to the decoder’s activation dtype.
- `K=1` or `T_mix → 0` is the greedy text limit. `K=1` with the argmax embedding is effectively ordinary greedy continuation at the hidden-state level, which is a useful bridge control.

These constants are **proposed, untested starting values**. A later validation grid could vary \(K\in\{1,8,32,64\}\) and \(T_{\text{mix}}\in\{0.5,0.8,1.0,1.2\}\), but the primary arm should remain fixed before causal tests.

### Block algorithm

```text
inputs:
  frozen F, E, U
  persistent state S = (S_attn, S_rec, auxiliary)
  current hidden h and position pos after all real tokens so far
  block budget B
  optional fixed boundary cue C, fed as ordinary token IDs after thought block
  native boundary-action vocabulary A (e.g. turn end / tool opener)

# Latent thought block
for l = 0 .. B:
    z = U * N(h)                         # native next-token logits
    if l == B:
        break
    if ExitEarly(z, previous_z, A):      # optional, experimental
        break
    I = deterministic_topk(z, K=32)
    q = softmax(z[I] / T_mix), T_mix = 1.0
    x = sum_{i in I} q[i] * E[i]         # cast once
    h, S = F.step(x, pos + 1, S)
    pos = pos + 1
    previous_z = z

# Boundary translation out
feed boundary cue C as ordinary real tokens, updating h, S, pos
z_out = U * N(h)
y = native_decode(z_out)                 # greedy for deterministic tests
emit y externally

if y starts a tool call:
    decode the rest of the tool-call text normally
    suspend S, wait for reply
    append reply tokens normally to h, S, pos
    start another latent block

else:
    continue ordinary autoregressive decoding from E[y]
    until final answer/end-of-turn
```

The exact host boundary cue `C` is a protocol choice. It must be the same in latent and text control arms so that “switch from thinking to acting” is not confounded by an asymmetric prompt. Early exit at an explicit native boundary token is the only model-driven stop for which a frozen model has any native basis; answer-readiness detection by entropy alone should be treated as an unvalidated heuristic.

### Stopping rule

There is no trained latent “I am done thinking” token in a frozen model. Therefore:

1. **Primary stop is host-scheduled:** cap the latent block at \(B\) virtual thoughts, then feed the fixed boundary cue and decode the next external action.
2. **Optional early stop:** exit if the native top-1 token is already an allowed boundary action such as a tool-call opener or turn-end token and remains so for a short stability window. This lets the model choose an action earlier without decoding intermediate thought text.
3. **Do not claim autonomous convergence stopping.** Entropy thresholds or top-token stability could be tested later, but without calibration they may stop on generic function words or fail to stop at all.

Returning to text after the boundary is deliberate: the first boundary token and subsequent answer/tool tokens are the external world. Intermediate latent steps are never detokenized into a prompt.

---

## Matched TEXT chain-of-thought control

The strongest matched control uses the same model, prompt, evidence, position budget, forward count, boundary cue, and final decoding rule. The only difference is how each thought step commits to an input.

For \(l=1,\dots,B\):

```text
z = U * N(h)
choose one token y_l from z[I] under the chosen text rule
feed E[y_l] as the next real token
log y_l as the visible reasoning token
```

Then append the same boundary cue `C` and decode the boundary action exactly as in the latent arm.

Run two text variants:

- **Matched-sampled text control:** sample \(y_l\sim q_l\) using the same top-32, \(T=1\) distribution. Conditional on \(q_l\), the latent vector is the expectation of the sampled token embedding; this is the closest stochastic counterpart. Use fixed seeds and multiple seeds.
- **Greedy text control:** \(y_l=\arg\max z_l\). This is ordinary greedy chain-of-thought and is the strongest practical baseline.

Also include \(B=0\) answer-only and ordinary natural CoT with no fixed block cap as reference arms. In all text arms, the visible thought tokens are simply the model’s own ordinary inputs; do not detokenize and re-prompt them separately. The latent advantage, if any, must be that the q-weighted mixture outperforms both greedy and matched-sampled text at equal thought-step budgets.

---

## Cost per latent step versus a text step

Both require:

- one full 24-block decoder forward,
- final normalization and LM-head logits,
- one new position in the timeline,
- one new attention KV entry per attention layer,
- one recurrent-state update per DeltaNet layer.

Extra for the latent step: top-k selection, a 32-way softmax, reading 32 embedding rows, and 32 weighted embedding additions. This is tiny relative to a full forward through roughly 0.8B or 2B parameters, but it is not zero. Under the integer-emulated V16 path it should be treated as an unmeasured overhead, not assumed free.

The latent step avoids external detokenization and token storage inside the loop, but that is host bookkeeping, not a model compute saving. At matched \(B\), latent thinking and text CoT cost essentially the same number of full forwards. Any claim of “more reasoning per forward” is empirical and untested.

---

## Causal tests: cut, corrupt, swap, and rescue

Use deterministic kernels, fixed thread schedule, fixed positions, and greedy boundary decoding for causal runs. A baseline replay must match exactly, or within a declared numerical tolerance for the target, before interventions are interpretable.

Let:

- \(e\) be the new evidence, e.g. the tool reply containing a log line;
- \(x_1,\dots,x_B\) be latent thought vectors before \(e\);
- \(S=(S_{\text{attn}},S_{\text{rec}})\) be model state;
- \(D\) be a donor run with the same prefix length but a different hypothesis or different prior evidence.

### Holding evidence fixed

Feed the identical evidence token IDs, in the same order, at the same absolute positions, followed by the same boundary cue. Interventions replace vectors or state in place at fixed positions; do not delete positions in the primary intervention, because that changes RoPE indices and KV alignment. Process evidence-with-skipped-thoughts as a separate timeline ablation with a length-matched filler control.

The evidence is externally fixed, but its internal representation will legitimately differ if the prior state differs; that is the causal pathway being measured.

### Latent-vector interventions

At chosen virtual step(s) before or after evidence:

- **Cut:** replace \(x_l\) with the zero vector, or short-circuit the latent block. Report both. Zero is an off-manifold formal ablation; the skip-block arm tests the practical “no thought” case.
- **Corrupt:** replace \(x_l\) with a weight-permuted mixture, a sign/coordinate corruption, or an equal-norm random mixture that stays in the embedding hull. This distinguishes semantic content from generic perturbation.
- **Swap:** replace \(x_l\) in run A with the donor vector \(x_l^D\) from a same-length donor run, while keeping receiver state otherwise unchanged. If the output follows donor-associated information, the vector is carrying that information at that position.
- **Rescue:** deterministically replay the original path from the recorded external inputs and configuration, recomputing the correct vector, rather than restoring a saved state copy. Reinsert it at the intervention point or a later point and check whether the baseline boundary action returns.

### State interventions

Apply these just before the fixed evidence \(e\), or at a matched point after a thought block:

- **Recurrent/DeltaNet state:** zero selected layers or heads, corrupt entries, or swap the recurrent state with donor \(D\)’s same-shape state. Because recurrent state entangles prompt and thought, whole-state ablation and layer-wise ablation are both useful.
- **Attention KV:** where possible erase or corrupt only KV slots written by prior latent positions, leaving real prompt/evidence slots intact; also test whole-cache swap with donor KV of the same length. This isolates whether virtual-position keys/values remain usable.
- **Both components:** repeat with recurrent-only, attention-only, and both, because the hybrid may route information through either.
- **Rescue:** recompute the original state by deterministic replay from the original prompt and events, without a stored clean state snapshot. A second, stronger rescue feeds a correct latent vector after the corruption and checks recovery; failure to recover indicates irreversible trajectory divergence rather than merely missing content.

### Donor and placebo controls

- **Task-relevant donor:** state or vector generated from the alternative hypothesis before the same evidence.
- **Irrelevant/random donor:** same shape and approximate statistics from an unrelated task or random perturbation. If relevant and random donors produce the same change, the intervention is nonspecific perturbation, not evidence of retained alternatives.
- **No-intervention replay:** must reproduce the baseline; otherwise nondeterminism invalidates the experiment.

### Concrete owner-style decision test

Prompt the model with a failed-build scenario and two plausible explanations. Have it think in one latent block and request a log. Deliver the identical log reply \(e\) to every arm; the line rules out one favorite explanation but leaves the alternative and a different next check. Compare:

1. latent baseline,
2. latent thought vectors cut/corrupted,
3. latent state cut or swapped with a donor that never held the alternative,
4. rescued replay,
5. greedy and matched-sampled text CoT at the same budget,
6. \(B=0\) answer-only.

Measure the probability and actual choice of the evidence-appropriate next check, revision to the alternative, and final answer correctness. If baseline uses the alternative but cut/swap does not, donor swap moves the choice in the donor-specific direction, and replay restores it, the state/vectors are causally used. If all arms behave the same, the evidence alone solved the task or the latent state was epiphenomenal. If corruption produces garbage for both random and relevant donors, it only demonstrates sensitivity to perturbation, not useful retained content.

---

## Missing links and decisions for the coordinator

1. **Strict tokenizer-free requirement vs soft mixture.** Soft mixture is training-free and native but still computes a vocabulary distribution through the LM head at every internal step. The frozen alternatives are worse or nonexistent. If strict vocabulary independence is mandatory, a trained continuous-input alignment is needed, which is outside “frozen without training.”
2. **Autonomous stop is not available.** A frozen model has no trained latent-answer or end-of-thought state. The honest primary design uses a host block cap and boundary cue; early exit on explicit native tool/end tokens is the only defensible model-driven exception.
3. **Catalytic memory is a separate unsolved layer.** This design specifies what Qwen would compute, not how its KV/recurrent state is placed on borrowed occupied memory or restored byte-exactly without a clean backing copy. OP189/V16 backing-copy restoration does not satisfy that requirement. A rescue by replay is an experimental reconstruction method, not a proof of catalytic restoration.
4. **Continual multi-hypothesis retention is unproven.** A single mixture can preserve at most next-token alternatives in superposition; it does not provide explicit hypothesis records. Branching alternatives would require multiple trajectories and copies, conflicting with the no-clean-backup constraint unless a genuinely reversible mechanism is supplied.
