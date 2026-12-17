# NEO ∞ · External research scan · 17 December 2026

**Status.** Public, read-only literature scan. This is an abstract/metadata review of arXiv records, not a full-paper audit and not an experiment. It does not change `lab/results.jsonl`, `lab/WHOLE_FORWARD.md`, or any claim boundary. The current frontier remains **zero verified net catalytic whole passes**; the strongest counterexample remains ordinary reuse and compact tables.

## Scope

Four clusters are relevant to the current frontier:

1. cross-model KV/state reuse that skips prefill or forward work;
2. catalytic/restorable memory theory;
3. recurrent, test-time, and latent-memory alternatives to KV caches;
4. causal controls for whether a receiver uses a message or merely forwards an answer.

## 1. Cross-model KV and state reuse

These are the closest external analogues to NEO's attempts to skip work by reusing another sender's state. All are approximate accuracy-retention or serving systems; none reports exact elimination of a full 24-block Qwen forward.

- **[Cross-Model KV Cache Transfer in LLM Families: A Closed-Form Linear Mapping for Prefill Reuse](https://arxiv.org/abs/2608.03893)** — Heo et al., 4 Aug 2026. Per-head ridge maps transfer selected source-layer KV to a receiver after stripping RoPE; fit on 500 public FineWeb-Edu sequences of 1,024 tokens. Four of six model pairs retain 73–98% of standalone-prefill accuracy, while two degrade sharply; a nonlinear MLP recovers up to +37 pp HellaSwag retention on failures. The mapper runs 2.7–25× faster than re-prefill. **NEO relevance:** strongest direct template for calibrated cross-model linear reuse, including per-layer/head structure, position-free fitting, explicit calibration cost, and non-uniform failure reporting.
- **[RaReCache: Bridging the Gap in Cross-Model KV Cache Reuse via Rank Disagreement-Based Selective Recomputation](https://arxiv.org/abs/2610.11358)** — Sarkar et al., 8 Oct 2026. Recomputing informative positions identified by rank disagreement retains 95–99% of target accuracy with a 30% recompute budget on Qwen3-0.6B→14B, and 96.5% with 40% on Llama3-8B→70B; up to 3.04× prefill speedup. **NEO relevance:** selective recomputation with an explicit residual budget is a stronger practical baseline than exact all-or-nothing state reconstruction; it also highlights that transfer errors concentrate in a few positions.
- **[To Cache or Not to Cache: Understanding and Mitigating Safety Incompatibility in Cross-Model KV Cache Reuse](https://arxiv.org/abs/2610.15721)** — Lin et al., 11 Oct 2026. Reusing values causes larger safety deviations than reusing keys; per-layer/per-KV-head affine repair reduces HarmBench attack success from 57.28% to 39.21% and StrongREJECT from 0.4215 to 0.2163 while retaining an average 85.62% TTFT reduction. **NEO relevance:** reuse modifies behavior beyond task accuracy, and key/value interventions can have asymmetric effects; safety and alignment belong in the acceptance ledger.
- **[Evaluating the Accuracy of KV Cache Reuse Techniques](https://arxiv.org/abs/2609.31415)** — Cestola et al., 25 Sep 2026. Argues current KV-reuse evaluations inflate apparent effectiveness and introduces the Boxoffice dataset generator for harder reuse patterns. **NEO relevance:** benchmark controls; do not accept reuse claims without ambiguity-resistant scoring and harder held-out reuse structure.

## 2. Catalytic and restorable-memory theory

- **[Understanding Robust Catalytic Computing](https://arxiv.org/abs/2605.09648)** — Koucký, Mertz, Sami, 10 May 2026. Characterizes several reset-error models for catalytic tape computation and their equivalences/collapses with errorless catalytic models under conditions. **NEO relevance:** useful distinction between exact owner restoration, bounded lossy restoration, and randomized cleanup; supports keeping NEO's exact-restoration claims separate from lossy or faulty models.
- **[An Operator Approach to Register Programs for Catalytic Computing](https://arxiv.org/abs/2609.18692)** — Vinciguerra, 16 Sep 2026. Represents register programs via exponential derivation operators, proves a four-input-access lower bound for passive-output polynomial programs of degree greater than three, and improves register bounds for \(x^{2t-1}\) and streaming trade-offs. **NEO relevance:** formal register/access model and lower-bound style for bounded catalytic transformations; not a neural result, but useful for separating genuine capacity/access limits from accounting mistakes.
- **[Lossy Catalytic Computation](https://arxiv.org/abs/2408.14670)** — Gupta et al., 26 Aug 2024. With \(O(\log n)\) work tape and a polynomial catalytic tape, losing at most a constant number of bits on halt decides the same language class as exact catalytic machines in that model. **NEO relevance:** more evidence that “approximate restore” must be declared as its own model; it is not equivalent to exact restoration by default.
- **[The Complexity of Unpredictability](https://arxiv.org/abs/2611.05956)** — Agarwala and Dorfman, 4 Nov 2026. Studies middle-bit predictors and relates them to open separations in catalytic computation, including whether catalytic logspace (and SearchCL) collapses to deterministic polynomial time under related conditions. **NEO relevance:** caution against assuming a general catalytic-computation speedup is established theory; state-specific constructions still need their own proofs.

## 3. Alternative memory and latent-state architectures

These are stronger conventional competitors or architectural alternatives. They are approximate or weight-changing, not exact restoration of a borrowed tape.

- **[Fast Weights Recurrent Transformer](https://arxiv.org/abs/2611.36210)** — Anokhin et al., 26 Nov 2026. Replaces FIFO KV replacement with sparse, content-dependent gated refinement of a fixed-size KV memory; reports lower validation loss and improved associative recall/needle-in-a-haystack at tested memory sizes up to 128 entries. **NEO relevance:** fixed-size recurrent memory baseline with learned updates.
- **[End-to-End Test-Time Training for Long Context](https://arxiv.org/abs/2512.23675)** — Tandon et al., 29 Dec 2025. Continues next-token training on the given context, compressing it into model weights; 3B models trained for 164B tokens show constant inference latency and 2.7× speedup over full attention at 128K context. **NEO relevance:** strong contrast between approximate context-to-weight compression and exact retained-state reuse; it changes weights and cannot support exact restoration claims.
- **[From Chain-of-Thought to Loops: Non-Autoregressive Latent Reasoning via Looped Transformers](https://arxiv.org/abs/2610.11472)** — Grau García et al., 8 Oct 2026. Reapplies a shared transformer to iteratively refine compact latent slots, reporting large reasoning-latency reductions at comparable accuracy on code tasks. **NEO relevance:** architectural example of reusable latent workspace/iterative refinement, distinct from catalytic state storage.
- **[Persistent Recurrent Memory Between Transformer Layers](https://arxiv.org/abs/2609.17251)** — Hering, 15 Sep 2026. Introduces a persistent recurrent state observed by cross-attention and updated with a GRU between lower and upper transformer halves, adding 3.7% parameters. **NEO relevance:** cheaper persistent-memory comparator for long-range state retention.

## 4. Causal and workspace controls

- **[Does the Workspace Do the Work? A Causal Protocol for Verifying Global-Workspace Computation in a Language Model](https://arxiv.org/abs/2611.26018)** — He and Wu, 19 Nov 2026. Transplants a message chosen so that ignoring, relaying, and recombining it predict three different answers. Among trained workspace models it finds all three outcomes; in AFGW a transplanted message yields the recombination-predicted answer in 97% of cases. **NEO relevance:** directly applicable to receiver-use tests: require the received content to change a downstream computation, not merely be forwarded from an already-computed answer.
- **[Can a Language Model Lose Its Global Workspace Without Changing Its Behavior?](https://arxiv.org/abs/2612.15303)** — Zhang et al., 9 Dec 2026. Behavior-preserving quantization/pruning changes workspace-judgment scores beyond measurement error in tested models, even when behavior remains within a four-bit-quantization tolerance. **NEO relevance:** behavior or output preservation alone does not certify preservation of an internal mechanism; keep them as separate claims.

## 5. Implications for NEO

1. **Use the cross-model KV papers as conventional baselines, not as proof of NEO's mechanism.** They show substantial linear structure and practical speedups while accepting non-exact accuracy retention; they raise the quality bar for any cross-model or whole-forward reuse result.
2. **Add selective recomputation and rank-disagreement fallback as an explicit comparator.** RaReCache's residual-budget approach is more realistic than an all-or-nothing pretrained transfer and helps price partially avoided forwards.
3. **Keep exact restoration, lossy restoration, and approximate memory architectures in separate claim classes.** Catalytic-theory papers and test-time-training/fast-weight methods use different resources and different guarantees.
4. **Adopt causal transplant controls for receiver claims.** A message-use test should distinguish ignore, relay, and recombine outcomes and include wrong-message, cut, and already-computed-answer controls.
5. **Price total state and calibration.** Per-head maps, RoPE stripping, calibration sequences, selective recompute, codecs, owner restoration, and dense fallback all belong in the ledger; speedups against re-prefill do not imply exact whole-forward elimination.

## 6. Reading priority

1. Cross-model transfer and evaluation: 2608.03893, 2610.11358, 2610.15721, 2609.31415.
2. Causal message-use protocol: 2611.26018.
3. Catalytic-space framing: 2609.18692, 2605.09648, 2408.14670.
4. Architectural baselines: 2611.36210, 2512.23675, 2610.11472.

**Boundary.** All summaries above are from arXiv abstracts/metadata on 17 December 2026. Full papers and code were not audited. No paper found here demonstrates exact elimination of a full isolated 24-block Qwen forward with exact owner restoration under a clean-state cap.
