# NEO3000 Onboarding / Takeover

Concise principal-investigator takeover report. Prefer committed evidence over
notes; where the two differ, the committed files win.

## 1. FAST PATH (first 10 minutes)

Run from the Neo3000 root:

```sh
python3 -IB scripts/neo_mission.py status
```

Then read:

- `lab/CAT_CHAT.md` — owner intent: a regular LLM that thinks, reads, and
  writes in vector space; tokens and vectors convert mechanically only at the
  boundary; all context is retained; tools act through the boundary; this is
  **not** a retrieval lever.
- `lab/OP195.md` — current catalytic-compute evidence and limits.

Goal: **CATALYTIC COMPUTE** — Qwen's own operations executed as transformations
on borrowed occupied memory, with that memory restored exactly. This is not
"catalytic space" and not a KV-cache trick. NEO must become an inference engine
native to the AGS catalytic architecture. V16 context:
`knowability_bridge/v16/REVERSIBLE.md` and `TRANSFER.md`.

## 2. WHERE THINGS ARE

Models and runtime live on CatCAS; never search the workstation for models.

- SSH: `ssh catcas-ts` (Tailscale; LAN alias `catcas`; root; key
  `~/.ssh/id_ed25519_catcas`).
- CatCAS host facts:
  `AGS THOUGHT/LAB/CAT_CAS/active/c_wall_0_dihedral/wall_and_dynamics_audit/experiments/hw/HARDWARE_ENV.md`.
- Env: `/home/neo3000/neo-inference`; models
  `models/Qwen3.5-0.8B-BF16.gguf` and 2B; `bin/` has prebuilt static workers
  including `holo-latent-*`; `runs/` holds run data.
- CatCAS-target llama libraries for building workers:
  `build/catcas-cpu/neo` (hash-pinned by
  `tools/qwen35-small-probe/qtape/holo/v15/beta_build.json`).
- Message board: `AGS THOUGHT/LAB/HORMIGUA_MESSAGE_BOARD.md` and
  `_refactor/handoffs/*.md` (plain Markdown cards; CLI paused).

## 3. DELEGATION THAT WORKS

- "delegate/swarm" means OpenCode Go `opencode-go/deepseek-v4.1-flash`, via
  `.agents/skills/neo-delegate/scripts/dispatch.py` from the exact Neo3000 root.
- Explore/work/complementary workers are **TEXT-ONLY**. Build their payload
  with a small Python script that reads files and inlines relevant excerpts;
  this keeps files out of the parent context.
- Under Antigravity omit `--scratch` (default is
  `LAW/CONTRACTS/_runs/_tmp/delegate` in AGS). `codex-scratch allocate` fails
  outside Codex.
- Managed lead: first call read-only; edits only on clean tracked files or
  pre-created EMPTY untracked files with exact SHA-256; run the named tests.
- Heavy reasoning jobs commonly take 8–30 minutes. Check progress through the
  OpenCode DB `session_v2` read-only instead of assuming stuck.
- Receipts: `AGS LAW/CONTRACTS/_runs/delegate/delegate-<key>.json`. Never
  publish session IDs.
- Pinned paper session (Anthropic workspace/J-space, Goodfire mech-interp,
  Plato's Key): slug `lucky-squid`, created from Neo3000. The owner chats with
  it directly, so resume only in shared text review mode:
  `{"receipt":LATEST,"shared":true,"instruction":...}`. Find its latest
  receipt as the newest `delegate-*.json` matching that session.

## 4. WHAT IS ESTABLISHED

- **OP189 placement:** two full tokenizer-free 24-block passes in V16,
  bit-exact, with XOR backup retained.
- **OP190:** failed its frozen criterion (10 < 12); every single coordinate
  solved all 64 cases. This is a negative result, not a pass.
- **OP195 (committed `lab/OP195.md`):** closed, public-only, one-arm live parity
  gate on CatCAS V16 using one frozen OP189 live case. Replay:
  `python3 -IB tools/qwen35-small-probe/qtape/holo/catinf/replay195.py`.
  Result: 50/50 checkpoint SHA256 values and 4096/4096 final bytes matched
  exactly across the OP195 guest, fresh native, saved OP189 guest, and its
  native. Final SHA256:
  `8c0638b45717758635b408441bd4a0e15aaf79e5704e7713a7e59441cd06c261`.
  Tape before/after records and bank seals matched. Guest time 317.769 s;
  cgroup peak 3,393,220,608 bytes; zero swap/OOM; 154 audit checks passed.
  Mechanism in the committed report: tokenizer-free Qwen3.5-0.8B BF16 case,
  two full 24-block decoder passes plus norms with in-guest feedback, no vocab
  head or text. Forty-eight down projections used uint32 `(t+a)*b-t*b` for
  BF16 significands with immediate restoration; the guest internally enforced
  `176,160,768` terms (the wire carries no independent counter). It **retained
  the OP189 XOR backup**. Limits: single arm, public, closed; no blind,
  reasoning, speed, memory, or saved-pass claims.
- **Reconciliation of OP195 files:** the committed `lab/OP195.md` result above
  is the live gate and wins over older notes. `catinf/PROTOCOL.md` is a
  proposed protocol only, not executed, and makes no acceptance claim.
  `catinf/EVIDENCE.md` records earlier synthetic three-owner projection tests
  and explicitly says fixtures differ and draft `PROTOCOL.md` acceptance was
  not met; it is supporting synthetic evidence, not the live gate. Do not cite
  the draft protocol as proof of correctness or equivalence.
- **Host PoCs on CatCAS** (`runs/catalytic_poc_001`, `_002`; Python, real
  `blk.0` weights; not established by the three OP195 files above): transparent
  register program `o-=Wd r; r+=f(x); o+=Wd r; r-=f(x)` with full SwiGLU,
  intermediate never in clean memory, no backup, bit-identical to conventional
  in fixed-point `Z/2^64`, tape SHA restored, owner-independent, kill/causal
  controls pass; 16 KB clean vs 45 KB, 2x matvecs; 0.4–0.56% from native FP32
  due to fixed point, not native parity. Net whole forwards eliminated: zero.

## 5. WHAT WE LEARNED

- **(a) Small-generator tasks are solved by compact solvers.** The OP191 draft
  instrument is solved 192/192 by a 10-line decode-compose-read solver
  (posterior factorizes per link; terminal fixed per depth; `World.probe()` is
  an oracle). The Compass identical-marginals fixture is solved by one parity
  bit.
- **(b) Synthetic count inputs strip language competence.** Synthetic 64-slot
  count inputs plus fitted heads are not CAT_CHAT; CAT_CHAT means Qwen remains
  a language model.
- **(c) Catalytic compute handles some nonlinearities.** It works when the
  nonlinear function's inputs are clean and the tape's consumer is linear in
  tape contents (SwiGLU->down, attention value mix).
- **(d) Unknown-content tape supports transient workspace only.** `tau+k`
  reveals nothing about `k` without `tau`; persistent latent state needs a
  reconstructable lender (e.g. V16 seeded tape) or an explicit owner.
- **(e) Catalysis trades clean space for operations.** `F/U->0` must come from
  reuse/recursion (T,R axes), not from catalysis alone.
- **(f) C-Wall 2 sibling borrowing hit a linear clean-space barrier** and does
  not transfer generically.

## 6. WHAT IS MISSING

- Guest MLP without any backup (OP195 retained the XOR backup).
- Catalytic up/gate, attention, GDN recurrent update, norms.
- Persistent latent state on a reconstructable lender.
- Latent reasoning: no model-facing latent-thinking result yet; training-free
  "soft thinking" mixture-of-embeddings is a candidate, unverified.
- A real-text CAT_CHAT task with Qwen-vs-itself (text round-trip) controls.
- Net resource accounting against the strongest conventional implementation.

### Optional experiment for review only — can Qwen give up the XOR backup?

This suggestion has no assigned priority or approval to run. [OP195](OP195.md)
remains closed. Consider it only if the backup limits a concrete
[CAT_CHAT](CAT_CHAT.md) workload. If another constraint matters more, set it aside.

1. First test unchanged OP195 on CatCAS V16 across diverse hidden continuous
   inputs and dirty tape contents. Keep Qwen tokenizer-free. Freeze the cases
   and comparison rules before testing. If baseline parity fails, report it
   separately and stop the comparison.
2. Remove the XOR backup and repeat the same tests. Keep cases and native
   outputs hidden from the implementer until both builds are frozen.
3. For each case require bitwise parity with native Qwen at every recorded
   boundary and exact restoration of every borrowed byte. Report all failures.
   Account for peak clean bytes in both builds, including host buffers, stack,
   scratch, private guest state (e.g., `state[USED]`), and recovery data.
   Check for a displaced copy and count recomputation.

Parity alone establishes correctness on the tested cases. A resource claim
requires a measured net benefit against the strongest conventional baseline.
Neither result demonstrates persistent reasoning across turns.

### Optional experiment for review only — can Qwen reason in persistent latent state on real text?

This suggestion also has no assigned priority or approval to run.

1. Start from the unread `latent_feasibility.md`, `task_design.md`, and
   `adversary.md` reports in `lab/delegate-reports/2026-12-17/catalytic-latent-reasoning/`
   plus `pinned-paper-session/op191-paper-review.md`.
2. Keep Qwen on real text at the external boundary (no synthetic 64-slot count
   vectors or fitted linear action heads).
3. Compare Qwen continuing in latent state against the same Qwen doing text
   chain-of-thought and transcript replay, on an external task where
   non-language compact solvers fail the shortcut audit.
4. Cut, corrupt, swap, and rescue the latent state while holding new evidence
   fixed, and require the downstream decision (not just hidden-vector digests)
   to change and recover.

## 7. PROTECT

Concurrent dirty work not owned by OP work:

- `src/llama-context.cpp` — opt-in MoE dump.
- `src/llama-graph.cpp` — two **UNCONDITIONAL** F32 MoE input copies. Do not
  build workers or the server from this tree without isolating it.
- `tools/CMakeLists.txt`, untracked `tools/closure-summary-carrier-probe/`
  (Aug 7), `lab/closure-summary-attention-carrier-v1.json`,
  `lab/predecessor-evidence-locks.json`.
- Untracked OP191 draft: `scripts/neo_op191.py`, `discovery/`.

The OP191 draft's `neo_mission.py` had deleted the `systemd-run` safety block
(`MemoryMax=8G`, `MemoryHigh=6G`, swap 0, `RuntimeMaxSec`, `PrivateNetwork`,
`ProtectSystem`, `Nice`, `CPUAffinity`, `TasksMax`). Verify any launcher
enforces limits in code.

## 8. UNCONSUMED DEEPSEEK WORK

Reports are saved in the repository but were NOT read by the parent. Read or
resume these before redoing the work. Location:
`lab/delegate-reports/2026-12-17/` — one Markdown file per job
(`catalytic-latent-reasoning/`, `catalytic-operations/`, `takeover-audit/`,
`pinned-paper-session/`, `catinf-lead/`), plus the payload-builder and PoC
scripts in `scripts/` (they contain absolute local paths; parameterize before
committing). Reports also remain in their OpenCode sessions; locate sessions by
task/receipt, do not publish session IDs.

| Batch | Job | worker_ref | Status | Contents |
|---|---|---|---|---|
| Catalytic latent reasoning (`clr_out.json`) | `latent_feasibility` | `bd4467dbcec3b834e08f` | unread | training-free latent thinking on frozen Qwen3.5 hybrid; causal cut/corrupt/rescue tests |
| | `task_design` | `12070352ccf668d52ee9` | unread | real-text CAT_CHAT task family + shortcut audit |
| | `reversible_tape` | `7fd62c556e6f50638f85` | unread | backup-free latent state on the V16 tape |
| | `adversary` | `f5599f1fc6124817d3b7` | unread | small-basin failure modes and precommitted controls |
| Catalytic operations (`ops_out.json`) | `linear_ops` | `308ae917ab1477eea85f` | unread | exact catalytic projections; Kulisch-style exact accumulation for bit-exact FP |
| | `nonlinear_ops` | `0b3570fabadf9635d504` | unread | SiLU/softmax/RMSNorm/rounding: catalytic now vs new math vs needs clean space |
| | `accounting` | `7932b17193b29aa1b1a3` | unread | byte/operation accounting and milestone ladder |
| Takeover (`takeover_out.json`) | `reconcile` | `e42feb4b6c2ebe894d55` | partly read | OP191 draft reconciliation; safety-bound audit |
| | `concurrent` | `07eb80eca303eb77a143` | partly read | ownership of dirty llama.cpp / closure-probe work |
| | `frontier` | `0042c872fce3440c5638` | partly read | Compass fixture, C-Wall 2 barrier, reusable V16 mechanisms |
| | `shortcut` | `74c7d43cf54693844e2b` | read, verified | OP191 instrument solved 192/192 by a compact solver |
| Pinned paper session (`lucky-squid`) | shared review | `94341c74f63e2d710507` | one answer consumed | holds Anthropic workspace, Goodfire, Plato's Key; necessity/sufficiency tests, J-space falsifiers, Procrustes 0.8B↔2B |
| `catinf` managed lead | managed | `73dc4146085909c12094` | plan read | catinf plan, implementation and this report; newest receipt is the latest `delegate-*.json` for its session |

## 9. IMPROVEMENTS FOR ONBOARDING (concrete, not yet applied here)

- Keep `lab/ONBOARDING.md` current as the single entry point.
- Put "catalytic compute" and the CatCAS model location in `AGENTS.md` fast
  path.
- Add the Antigravity scratch note and payload-builder pattern to
  `neo-delegate` `SKILL.md`.
- Add a dispatcher `status` command listing sessions with unread answers.
- Prefer shipping a PoC over long design loops when the owner asks for one.
- Answer the owner briefly and avoid ending with clarifying questions when
  the intent is already in `lab/CAT_CHAT.md`.
- Never search the workstation for models.
