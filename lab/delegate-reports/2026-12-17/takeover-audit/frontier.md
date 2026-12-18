# takeover-audit / frontier

worker_ref `0042c872fce3440c5638` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `c4cdd2c0c65923c06a43b585658a7cb1aaeacb119a543cfa0cc1adecd8ce739e` · input_sha256 `1b2c5d8353418593548f22a0c852aa19d08d0362270673022e01a85454dfa194`

---

**Citation convention.** The supplied excerpts have no line numbers and I did not access files. I cite by card ID, section heading/paragraph, and quoted phrase. I tag **Observed** (stated in the supplied text), **Inference** (my deduction), and **Proposed/unbuilt**.

## 1. Does the Compass card supply the required fixture?

**Observed.** COMPASS-20261216233546, section **“A decision the summary cannot make”**, gives three labelled worlds, two binary sensors, zero faults, and two instrument types. Writing sensor readings as `(sensor1,sensor2)`:

| Instrument type | World A support | World B | World C |
|---|---|---|---|
| First, call it E | `{00, 11}` | `{01}` | `{10}` |
| Second, call it O | `{01, 10}` | `{01}` | `{10}` |

The card states: *“Every world has exactly the same separate sensor supports across instruments.”* Explicitly, A has sensor-1 support `{0,1}` and sensor-2 support `{0,1}` under both E and O; B and C have the same fixed marginals in both. Under E, A’s support is disjoint from B and C, and B and C are disjoint, so all three worlds are stably identifiable. Under O, A overlaps B at `01` and C at `10`; the card says this forces *“a constant stable answer.”*

**Inference: yes, the logical fixture is there, with a precision caveat.** Construct two hidden assignments:

- θ_L: L is E, R is O → uniquely optimal physical choice is L.
- θ_R: L is O, R is E → uniquely optimal physical choice is R.

Both assignments have identical individual-sensor summaries at both ports; only the joint pairing for A differs. Thus physical optimal probes are opposite under identical marginal summaries. The card itself does not use the phrase “opposite optimal probes,” but this follows directly from *“Randomly swap the instruments with equal odds. Choose one before observing a test reading”* and the disjoint/overlapping supports.

**Observed bound.** The card says: with only separate supports, *“even an optimal planner picks the instrument guaranteeing full identity half the time. That bound concerns instrument selection in this example.”* So the marginal planner ceiling is exactly 1/2 under the equal-odds swap and the stable-identity payoff.

**Can it be posed to a frozen Qwen as continuous vectors without leaking the answer?** **Proposed, not demonstrated.**

- **Information-theoretically, yes.** Encode the four joint pairs with four distinct pair vectors `r00, r01, r10, r11` and present, for each port, the joint support of each world: E gives `r00+r11`, O gives `r01+r10`. Do **not** encode a pair as a sum of separate sensor embeddings `a_x + b_y`: then `r00+r11` and `r01+r10` both collapse to `a0+a1+b0+b1`, erasing exactly the needed joint information.
- **To avoid leaking the answer:** include only neutral observation data, omit any `E/O`, “identifying/injective,” or target-port label, withhold the test reading until after the choice, and randomize port placement and reading order. The pair structure itself necessarily reveals the distinction to a capable solver; that is evidence, not answer leakage.
- **Skeptical caveat:** whether frozen Qwen can interpret arbitrary injected continuous vectors is unestablished. Random pair vectors are semantically ungrounded for a pretrained model; using its pretrained token embeddings for “00”, etc., gives semantics but moves toward discrete textual input and may invite language-prior shortcuts.
- **Important counterexample to novelty:** once joint support is seen, one parity bit settles the fixture: E has `x⊕y=0` for both A readings; O has `x⊕y=1`. This is a one-bit joint feature. Under NEO/OP190’s own stop rule (“If one scalar suffices … stop before contact”), this fixture cannot establish a need for high-dimensional persistent latent state; at most it is a minimal joint-binding test.

## 2. Minimal Qwen-facing instrument, payoffs, and baselines

**Proposed/unbuilt instrument.**

1. **Environment:** Two physical ports L and R. Each trial, uniformly and freshly assign one E and one O, then independently draw the world/reading only after the agent commits.
2. **Input to frozen Qwen:** Neutral continuous pair encodings for each port’s three allowed world supports, with B and C fixed and A’s two-pair support determining E versus O. Equal sequence lengths, randomized order, no test reading, no target label, no validity bit. If the claim is retention *across operations*, add a fixed number of neutral intervening operations before reading the action; a one-shot prompt tests only in-context joint use.
3. **Decision and external payoff:** Model selects L or R before any test reading. The environment then applies an external verifier: payoff 1 only if the chosen port permits stable correct identification on **every** allowed reading of the actual world (equivalently, it is E), and the subsequent report is correct; otherwise 0. This must be paid by the environment, not self-scored. Use worst-case-over-readings as in the card; average accuracy under O would be a different payoff and could change the bound. No such implemented payoff exists in the supplied evidence—this is a design.

**Strongest compact joint baseline.** Exact Bayes on the same joint support is information-theoretically optimal. With zero faults, the joint support identifies the assignment with certainty, so exact Bayes chooses E and receives expected payoff 1. A compact joint table needs only **one state bit**—whether L’s A-support is equal-bit (`{00,11}`) or unequal-bit (`{01,10}`)—plus the fixed choice map. The full joint-support table is already tiny.

**Marginal-summary planner ceiling.** A planner restricted to separate sensor supports sees identical inputs under θ_L and θ_R. Its posterior over the assignment stays 1/2, so no marginal-only policy—deterministic or randomized—can exceed expected stable-identity payoff **1/2**. Unlimited marginal modeling does not help; the missing variable is the pairing.

**Can any frozen model beat the joint table?** **No, not under identical information and this payoff.** Exact Bayes is the ceiling; a model can at best tie at 1. A reported win would imply the table was denied information, the model had extra side information, the trial assignment was correlated across trials, or there was leakage/shortcut.

**What a tie would and would not support.**

- **Would support:** behavioral sensitivity to the joint pairing. If raw pair vectors are unavailable at decision time after intervening operations, and a matched marginal-only path caps at 1/2, a score of 1 supports **latent retention of the joint distinction across those operations**.
- **Would not support:** model necessity, superiority over a mechanism-free solver, or irreducible latent computation. A one-bit XOR/table solves it. If the action is read through a trained affine head, the head plus hidden state may carry the bit; attribution to the frozen model alone is weaker unless readout capacity is fixed/controlled.
- A model scoring near 1/2 would mean it cannot observe or use the distinction; under the OP190 stop rule, stop before contact.

## 3. C-Wall 2 TreeEval sibling-borrowing

**Observed.** WALL2-20261214102640, part (3), reports true unwrapped `2^H`-leaf `TreeEval(H=1..3, b=3)`, 3/3 random trials per height, using **21 dirty bits total** (`7 × 3`-bit shared pool), **0 clean workspace bits per level**, 2,955 calls, and **211 nested sibling-borrowing restorations at H=3**. Corrupt-uncompute controls (`NK`) were caught 3/3 per height. Part (2) records the zero-clean dirty-block catalysis law: `t ≥ s+1` over `AGL(s+e,F2)`, matched at `t=s+1` with `B=ceil(log2(s+1))` dirty blocks and pure `GL(B,F2)` block-XOR gates, with finite exhaustive checks. The `t=3` analysis says for `s≥3`, every allowed `e≥0` collapses to complete bipartite cliques `K_{2^s,2^s}`, contradicting the certified Theorem 7; only `(s=2,e=2)` was SAT.

**Interpretation.** “Backup-free” here means no clean snapshot per recursion level: restoration after a nested sibling call is done using a shared dirty-bit pool and reversible/uncompute structure, verified by corrupt-uncompute controls. The supplied excerpt does not give the exact sibling schedule, so that mechanism description is necessarily coarse.

**Clean-space barrier.** On the immutable `tall_skinny_treeeval` harness, `H=8..128`, the candidate earns `PRUNED_LINEAR_HEIGHT_STACK` (`height_exp_top=0.7826`, `marginal_vs_H=3.0`, `peak_bits=[75,99,147,243,435]`) by grouping `r=ceil(log2 b)` levels to cap `F_2` ANF degree. Yet the card states `(H/r)*r=H` cancels identically, and *“BCKLS14 unconditionally forces S_clean >= H - O(1) for every 2^H-step tree unwind.”* So asymptotically the clean-space requirement is linear in height; the 21-dirty-bit, zero-clean-per-level run is a finite `H≤3` result, not a scalable backup-free theorem.

**Could it replace a full clean backup of a borrowed latent tape in a Qwen loop?** **No on supplied evidence.**

- The demonstrated mechanism is a pure-`F_2`, discrete, reversible `TreeEval` construction with sibling recursion and a specified dirty pool. Qwen latent state is continuous, high-dimensional, and its forward updates are not shown reversible or uncomputable with a defined clean/dirty partition or sibling structure.
- The unconditional linear clean-space lower bound directly blocks the general hope of replacing backups by sibling borrowing at unbounded loop depth.
- Even in the bit model, the zero-clean construction needs the matching `t=s+1` dirty resource and finite checks; it is not a generic “borrow any tape and restore it” primitive.
- At most it suggests a bounded-depth experiment if the latent tape were first given a reversible binary encoding and sibling structure with an explicit uncompute proof. No such bridge exists in the card.

## 4. Existing V16 mechanisms and direct reusability

**Observed status.** V16 `WORKSPACE.md` says the two workspace changes are optional builds; *“Neither is selected for delivery”*; the offline ledger keeps them separate until a live replay passes; and *“Actual ELF layout, peak live memory and whole-guest timing remain unmeasured for both.”* The frame block lists `BRANCH_STATUS: OPEN` and `OFF_MOONSHOT: finite compiler experiments on restricted input families`. No live-pass result appears in the supplied excerpt.

| V16 mechanism | What the document reports | Direct reuse verdict |
|---|---|---|
| **Seeded primary-tape reconstruction** (`seed_build.py`, `seed_restore.h`, `check_seed.py`) | 4,096 primary words initialized by fixed 32-bit LCG; save eight mutable bus words (cells 4,000–4,007); enumerate/check work and reserved words before and after; on failure regenerate tape and graft bus back; read back repairs; digest checks. Compiler harness covers 4 seeds/156 call combinations and all 4,096 final words. | **Not directly reusable for Qwen latent state.** The document explicitly says it *“rejects arbitrary dirty inputs outside the generator family”* and the *“32-bit seed is an explicit compressed backup.”* It works only if the tape is exactly regenerable from that seed plus a small live delta. Qwen latents have no such generator. As a pattern only: compressed backup is possible where regeneration is provable and failure cost `Θ(cells)` is acceptable. |
| **4-byte rollback seed / 36 B recovery state** | Candidate replaces 16,384 B stage rollback array with 4 B seed; keeps eight live bus words (36 B explicit recovery state). Reduces that state 99.78% (16,560→228 B whole frame-plus-static, 98.62%), but GCC frame estimate grows 176→224 B; excludes caller/callee frames; 262,144 B stack reservation unchanged. | **Not direct.** Kernel-stage-specific and requires explicit recovery state, not backup-free. Only relevant if a latent checkpoint is deterministically seed-regenerable with a tiny live delta—not shown. |
| **In-place Lanczos basis overwrite** (`ritz.h`, `ritz_build.py`, `check_ritz.py`) | Removes separate 2,159,040 B restart array by overwriting first 16 consumed rows of the `36 × 134,940` int16 basis with eight 32-bit projections, then extracting normalized ranks in increasing order. Preserves fixed-point dot order/rounding; serial non-recursive; 15,608 retained words plus 40 input checks matched; host compared up to 1,079,520 retained words. Basis remains 9,715,680 B. Front-loads eight dots and can do 8× work if rank zero exits immediately. | **Not direct for Qwen.** Specialized to length-36 Lanczos rows and a proved “consumed rows never reread” order. No equivalent invariant is supplied for Qwen KV/activation buffers. The general overwrite-consumed-storage idea is an analogy, not a reusable component. |
| **Validation/replay harness pattern** | Pre/post invariant enumeration, distinct hash markers, private arrays, refusal checks, exhaustive word comparisons, corrupt-write kill controls, serial-byte regression gates. | **Methodology is reusable; code is not.** Useful template for proving any future latent-backup scheme detects bad restores. It does not provide a runtime restore mechanism for Qwen. |

**Bottom line for the coordinator.** The Compass card supplies a valid minimal joint-vs-marginal action fixture, but a one-bit parity rule/exact Bayes solves it perfectly; it can support at most a narrow “latent joint retention” claim, not model necessity, and may already fail the OP190 one-scalar stop. C-Wall 2’s sibling borrowing does not transfer to a generic Qwen latent-tape backup because of the linear clean-space barrier and the continuous/reversibility mismatch. V16 offers no directly reusable Qwen latent mechanism in the supplied document; its seeded restore is bounded compressed backup, its Lanczos trick is domain-specific in-place reuse, and both are optional, unselected, and not shown live-measured.

**Unresolved decisions for the coordinating agent:** (1) whether a one-bit joint fixture is worth any Qwen contact under the OP190 stop; (2) grounded token-embedding input versus arbitrary continuous vectors; (3) fixed versus trained action readout; (4) whether C-Wall/V16 analogies justify any new proof work, since none is directly transferable on current evidence.
