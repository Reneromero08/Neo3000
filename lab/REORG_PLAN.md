# NEO3000 Reorganization Plan (proposal only)

Status: revised proposal, not executed (no migration, `git mv`, deletion,
commit, model launch, or external action). Root `AGENTS.md` not opened under
lead rule; sequence from brief. Counts from inventory. Read: `lab/ONBOARDING.md`,
`TASKS.md`, `lab/MISSION.md`, `lab/CAT_CHAT.md`, `lab/OP195.md`, head of `lab/CHECKPOINT.md`.

## 1. Diagnosis

- **Agent entry is the real token sink.** Root `AGENTS.md` forces an 8-file
  mandatory entry sequence, including `ROADMAP.md` (1,125 lines) and
  `CHECKPOINT.md` (3,779 lines), plus repeated governance. Every agent pays
  that cost before reading the concise takeover brief. `README.md` is
  human-facing and should be left alone; `AGENTS.md` is the agent entry point.
- **Fragmented entry points.** Root also has `AGENTS.md`, `ROADMAP.md`,
  `TASKS.md`, `CATALYTIC.md`, `HOLO.md`, `NEO3000.md`, and `NEO_RELAY.md`.
  `lab/` has 53 Markdown files, including `ONBOARDING.md`, `MISSION.md`,
  `GOAL.md`, `CAT_CHAT.md`, `CHECKPOINT.md`, `PARKING.md`, and topic/numbered
  reports. ONBOARDING is the takeover entry, but facts repeat across files.
- **Governance text is repeated.** The mission gate, "stop / no automatic
  successor", OP195 closure, and whole-forward caveats appear in `MISSION.md`,
  `CAT_CHAT.md`, `TASKS.md`, `CHECKPOINT.md`, ONBOARDING, and (per brief)
  `AGENTS.md`/`GOAL.md`; OP195 results appear in five places at varying detail.
- **History dominates discovery.** `lab/` has 676 top-level entries: 526
  `.json`, 77 `.npz`, 53 `.md`, 7 `.bin`, 5 `.png`, 4 `.gz`, 2 `.jsonl`, and
  2 `.txt`. `TASKS.md` is 716+ lines, active cursor on top and mostly history
  below. `GOAL.md`, `BASELINE_PROTOCOL.md`, and `results.jsonl` are mandatory
  reads instead of references.
- **Implementation sprawl.** `scripts/` has 385 tracked files (brief cites
  361), including 138 `test*` and 129 `catalytic*`. `TASKS.md` records long
  successor chains (`neo-exp-0152`..`0158`) from rejected substrates.
  `qtape/holo/` lists 33 subdirs in the inventory (brief cites ~70 study dirs
  including working/discovery areas), with experiment names as directory names.
- **Claims are buried in narrative.** Negative and limited results (OP190
  `10 < 12`; OP195 public/single-arm limits; OP191 draft solved 192/192 by a
  compact solver; zero verified whole-forward savings) are scattered across
  prose. Readers can mistake placement parity for reasoning or catalytic
  advantage.
- **Hash pins make moves hazardous.** ONBOARDING/OP195 name `beta_build.json`,
  `mission.json`, audit scripts, `neo_draw_guard`, and
  `predecessor-evidence-locks.json`. OP195 also pins guest, live-evidence,
  and source commits by hash. Internal path arrays were not inspected, so no
  pinned path may move before an audit.
- **Concurrent dirty work is mixed into the tree.** Modified llama.cpp/MoE
  files and untracked closure, OP191, discovery, and delegate artifacts are
  present. A blanket "stage everything" cleanup would capture unrelated work.

## 2. Target layout

Agent entry is `AGENTS.md`; human entry `README.md` is left alone. Keep one
onboarding path, then mission/claims, active work, and archive. Prefer
additive indexes and redirects over moving pinned paths.

    README.md                         # human-facing; leave unchanged
    AGENTS.md                         # agent entry: AGENTS.md -> lab/ONBOARDING.md
                                      #   + lab/CLAIMS.md; run mission status; CAT_CHAT
    lab/ONBOARDING.md                 # sole human/agent takeover entry
    lab/CLAIMS.md                     # single claims ledger (section 3)
    lab/MISSION.md                    # short normative mission and links
    lab/INDEX.md                      # generated map of lab files and holo dirs
    TASKS.md                          # active cursor at top; historical links below
    lab/delegate-reports/YYYY-MM-DD/<job>/report.md
    lab/experiments/YYYY-MM/<slug>/   # new study records and evidence
      record.md                       # question, scope, gate, result, limits
      manifest.json                   # inputs, code paths, pins, owner, status
      evidence/                       # immutable results or stable links
    lab/pocs/<slug>/                  # repo-resident PoCs and notes
    lab/archive/<kind>/<year>/        # deferred archive; INDEX.md per archive
    tools/qwen35-small-probe/qtape/holo/<study>/  # existing guest modules
    scripts/controllers/<topic>/      # new controllers only; one manifest per chain
    scripts/delegate/build_payload.py # generic payload builder, no absolute paths

Rules:
- **Agent entry:** `AGENTS.md` mandatory sequence becomes: `AGENTS.md` ->
  `lab/ONBOARDING.md` + `lab/CLAIMS.md`, plus `python3 -IB
  scripts/neo_mission.py status` and `lab/CAT_CHAT.md`. Demote `ROADMAP.md`,
  `CHECKPOINT.md`, `GOAL.md`, `BASELINE_PROTOCOL.md`, and `results.jsonl` to
  reference-only; do not add another active/entry file.
- **Mission:** `CAT_CHAT.md` stays the intent document ("a regular LLM
  thinking, reading, and writing in vector space", not retrieval).
  `MISSION.md` is the short normative gate.
- **Claims:** every result is a ledger row pointing to evidence; prose explains
  only what the ledger does not capture.
- **Active work:** `TASKS.md` remains the cursor; nothing above the current
  stop gate is authoritative, and history below is explicitly historical.
- **Experiments/evidence:** new records live under `lab/experiments/`; once
  consumed, record and evidence are immutable. Existing flat `lab/*.json` stay
  put; `lab/INDEX.md` makes them discoverable without moves.
- **Delegate reports:** one immutable report per job under
  `lab/delegate-reports/<ISO-date>/<job>/`, indexed by payload path and status;
  no session IDs, secrets, or machine-local paths.
- **PoCs:** repo notes/code under `lab/pocs/<slug>/`; CatCAS run data remains
  on CatCAS and is referenced by path/hash in the experiment manifest.
- **Guest modules:** existing `qtape/holo/<study>/` paths are frozen for pin
  compatibility; do not mass-rename them.
- **Controllers:** existing successor chains stay frozen. New controllers live
  under `scripts/controllers/<topic>/` with a manifest naming entry point,
  inputs, safety limits, stages, and outputs; no chained successor filenames.
- **Naming:** lowercase-hyphen slugs, ISO dates, kind suffixes for new docs
  (`-plan`, `-report`, `-contract`, `-audit`); OP numbers are manifest IDs, not
  the directory scheme.
- **Frontier linkage:** CAT_CHAT is the B-track purpose; V16/CatCAS catalytic
  compute is C-track; latent reasoning is B-track and unproven. The AGS Lab /
  external frontier (`AGS_INFERENCE.md`, `EXTERNAL_RESEARCH.md`, `HOLO.md`,
  JSPACE, pinned paper session) links from ONBOARDING and claim rows only.

## 3. Claims ledger design

Create `lab/CLAIMS.md` with one table. Status is exactly `established`,
`unproven`, or `retired`; class is A (placement), B (reasoning), or C
(catalytic advantage). Evidence cells point to repository files or stable
hashes. Scope and limits are mandatory.

| ID | Class | Status | Claim | Evidence | Scope / limit |
|---|---|---|---|---|---|
| A-01 | A | established | OP188/OP189 moved Qwen block 0 and two full 24-block passes into V16 with independent checks | `lab/BLOCK188.md`, `lab/FULL_QWEN.md` | Public integration; no saved pass |
| A-02 | A | established | OP195 live guest parity matched fresh native and saved OP189 guest | `lab/OP195.md`, `lab/op195-live.json`, `op195-contract.json`, `op195-audit.json` | Single public arm; retained XOR backup; no blind/reasoning/speed/memory claim |
| A-03 | A | established | CatCAS host PoCs execute transparent fixed-point register programs with tape restoration | ONBOARDING §4 host PoCs; CatCAS run manifests | Python host PoC; not native FP32 parity; 0 whole forwards eliminated |
| B-01 | B | unproven | CAT_CHAT can retain and use unresolved vector state for later model decisions | `lab/CAT_CHAT.md`, `lab/OP190.md`, `lab/HIDDEN_CHAIN.md` | No model-facing latent-thinking result yet |
| B-02 | B | retired | OP190 two-site instrument is evidence of general revision | `lab/OP190.md`, ONBOARDING §5(a) | Negative result (`10 < 12`); compact solver solved OP191 draft 192/192 |
| B-03 | B | unproven | Training-free soft-thinking mixture is a viable latent-reasoning route | `lab/delegate-reports/2026-12-17/...` | Candidate only; shortcut audit required |
| C-01 | C | unproven | Catalytic compute provides verified net whole-forward advantage | `lab/WHOLE_FORWARD.md`, ONBOARDING §5-6 | Zero qualifying whole passes; clean-space/operation tradeoff |
| C-02 | C | unproven | Guest MLP runs without the OP189 XOR backup | `lab/OP195.md`, ONBOARDING §6 | Still missing; parity does not prove backup-free |
| C-03 | C | retired | The `0152`-`0158` carrier/writer/phase substrates establish useful native recurrence | `TASKS.md`, `CHECKPOINT.md`, `lab/CATALYTIC_INFERENCE_NORTH_STAR.md` | Rejected/closed families; do not mint variants |
| C-04 | C | established | Catalytic operations work when nonlinear inputs are clean and tape consumers are linear | ONBOARDING §5(c), `OP195.md` | Mechanism limit, not a resource advantage |

Maintenance: a new claim adds one row and evidence link, not a prose essay; a
status change needs an evidence path and commit message; negative results stay
as rows; retired claims retain original evidence. `TASKS.md`, `MISSION.md`,
and `CHECKPOINT.md` point to rows instead of repeating verdicts.

## 4. Preservation, pins, and verification

Hard rules:
- Never delete or rewrite historical evidence, frozen study records, consumed
  experiment records, or negative results.
- Moves happen only later with `git mv`, after pin/link audit, and with an
  archive index and redirect. Do not copy in place of moving.
- Prefer additive indexes/redirects over renaming working paths. If a pinned
  file must stay, leave it and point the new index at it.
- Stage explicit paths only; never sweep unrelated dirty files.

Pin surfaces to audit before any future move (names from read docs/inventory;
internal arrays not verified here):
- `scripts/neo_draw_guard.py` and the local pre-commit/mission gate;
- `lab/mission.json` and mission status/manifest checks;
- `lab/op195-live.json`, `lab/op195-contract.json`, `lab/op195-audit.json`,
  and OP195 replay/audit scripts;
- `lab/predecessor-evidence-locks.json` (currently dirty; do not touch);
- `tools/qwen35-small-probe/qtape/holo/v15/beta_build.json`;
- OP195 source commit, guest hash
  `c4076b4d795d5b604a9f93651925e8410fb57374f7cbd008cf2dbd304cf55df2`,
  live-evidence hash
  `cab3008dc916e2e502a8cc6e7b3afd617ae56b2510cce0653eb30091a80cf97b`,
  and final SHA256
  `8c0638b45717758635b408441bd4a0e15aaf79e5704e7713a7e59441cd06c261`.

Use only existing runnable checks:
- `python3 -IB scripts/neo_mission.py status` and
  `python3 -B scripts/neo_draw_guard.py --status` before any authorized work.
- `python3 -IB tools/qwen35-small-probe/qtape/holo/catinf/replay195.py` only
  when a replay is explicitly authorized; it checks 50/50 checkpoint hashes
  and 4096/4096 final bytes.
- `git status --short` before and after each commit confirms only intended
  paths changed and dirty work remains untouched; `git diff --check` catches
  whitespace/conflict markers on changed files.
- Explicit Python one-liner or grep checks for changed Markdown link targets,
  ledger evidence paths, absence of absolute paths/secrets, and unchanged
  pinned paths/hashes; no new checker tool is assumed to exist.

Verification for a future move: `git diff --summary` (or `--name-status`)
shows expected renames only, blob hashes match originals, redirect/index
exists, and a grep/Python sweep confirms no pin still uses the old path.

## 5. Staged migration

Three small, high-value commits; each stages explicit paths only. Optional
later archive steps are deferred and require separate owner approval.

| Commit | Change | Runnable check | Owner approval |
|---|---|---|---|
| 1 | Add `lab/CLAIMS.md`; rewrite `AGENTS.md` mandatory entry sequence to `AGENTS.md` -> `lab/ONBOARDING.md` + `lab/CLAIMS.md`, plus `python3 -IB scripts/neo_mission.py status` and `lab/CAT_CHAT.md`; demote `ROADMAP.md`, `CHECKPOINT.md`, `GOAL.md`, `BASELINE_PROTOCOL.md`, `results.jsonl` to reference-only; update ONBOARDING links. Leave `README.md`, `TASKS.md`, `MISSION.md` untouched. | `git diff --check`; `python3 -IB scripts/neo_mission.py status`; `python3 -B scripts/neo_draw_guard.py --status`; one-liner verifying referenced paths exist; `git status --short` | Yes for `AGENTS.md` edit |
| 2 | Add generated `lab/INDEX.md` mapping flat `lab/` files and `qtape/holo/` dirs to topics/claims; zero moves, zero pin risk. | one-liner/grep validating every indexed path exists; `git diff --check`; `git status --short` | No (docs/index only) |
| 3 | Add `lab/delegate-reports/2026-12-17/` after stripping machine-local absolute paths from `scripts/build_*.py`, replacing them with repo-relative `Path(__file__)` / environment arguments and parameterized CLI inputs; include payload builder paths and unread status index, no session IDs/secrets. | grep/Python one-liner for absolute paths or secrets; one-liner checking report links and builder paths; `git diff --check`; `git status --short` | Yes (commit untracked reports and edit builders) |

Proposed commit subjects: Commit 1 `docs: trim agent entry sequence and add
claims ledger`; Commit 2 `docs: add generated lab index`; Commit 3
`docs: add delegate reports and portable payload builders`.

Deferred (not part of the 3 commits; do only after pin/link audit and owner
approval): archive old `CHECKPOINT.md`/`ROADMAP.md` narrative behind redirects;
move consumed experiment records under `lab/experiments/` with `git mv`;
introduce controller/holo manifests; consolidate repeated governance text.
Any move must keep pinned files in place or provide a verified redirect and
must leave historical evidence unchanged.

## 6. Delegation conventions

- Reports go to `lab/delegate-reports/<YYYY-MM-DD>/<job>/report.md`, plus
  optional `status.json` with receipt key, worker ref, read/unread state, and
  payload builder path. Reports are immutable; corrections are appended as new
  dated notes.
- Builders: parameterize `scripts/build_*.py` with repo-relative
  `Path(__file__)` and environment/CLI arguments; reject absolute local paths,
  secrets, and session IDs. Strip existing absolute paths before Commit 3;
  prefer generic `scripts/delegate/build_payload.py` for future jobs.
- Unread status: track it in `lab/delegate-reports/INDEX.md` (or generated
  JSON) and expose it with an explicit Python one-liner/grep over report
  status and receipts. Do not claim a nonexistent `dispatch.py status` command
  or publish session IDs.
- Keep delegate scratch outside tracked paths; record only job name, receipt
  key, scope, and outcome. ONBOARDING §8 links the index instead of duplicating
  the table.

## 7. Concurrent dirty work stays untouched

Do not stage, move, rewrite, or touch:
- `src/llama-context.cpp`, `src/llama-graph.cpp`, `tools/CMakeLists.txt`;
- untracked `tools/closure-summary-carrier-probe/` and
  `lab/closure-summary-attention-carrier-v1.json`;
- modified `lab/predecessor-evidence-locks.json`;
- untracked `scripts/neo_op191.py` and
  `tools/qwen35-small-probe/qtape/holo/discovery/`;
- untracked `lab/delegate-reports/` and this plan until an owner authorizes
  their commit.

No worktrees, clones, checkout copies, RAM scratch, model launches, VM/QEMU,
SSH, GUI, libvirt, or destructive operations are part of this plan. Before
each commit, inspect the scoped path list and leave all other status entries
unchanged.
