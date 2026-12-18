# takeover-audit / reconcile

worker_ref `e42feb4b6c2ebe894d55` · model `opencode-go/deepseek-v4.1-flash` · answer_sha256 `5f6acded2c6ae0114a7b19f0db823c01450107e21cae159f3f5514a8ae13ae4c` · input_sha256 `0275d4cbe5c9417f19ab7415f776cb7ef6a72e187f89ec2f09dc36815d1d2a9c`

---

## Scope

Read-only reconciliation of the supplied diff/excerpts. I performed no reads, commands, tests, builds, launches, or edits. Working-tree line numbers below are the new-side lines of the supplied hunks; `native_build.py` line numbers are from its supplied listing. The supplied status says **Blocked**, and the installed hook is stated to be byte-identical to the HEAD guard.

## 1. What the working tree changes, and HEAD versus working tree

**HEAD:** mission is closed after OP190. `lab/mission.json:1` is `{"claim":"bounded-policy","mode":"closed","stage":"OP190"}`. The HEAD guard expects the STOP item and old priors; HEAD `neo_mission.py` excludes OP190 contracts and launches via explicit `systemd-run` safety properties.

**Working tree:** it is a half-applied OP191 transition. It declares OP191 public native qualification, adds an admission exception, delegates launch to a missing module, and leaves the actual contract closed.

| File | Observed change | Consequence |
|---|---|---|
| `TASKS.md` | Replaces the unchecked STOP item with `- [ ] CAT_CHAT / OP191 / public native qualification only / 08b and 2b`; changes “Stop at this item” to “Stop after this item” (`TASKS.md:14,17`, hunk `@@ -11,9 +11,9 @@`). | Removes the literal STOP marker and makes OP191 the first unchecked task. The new string exactly matches guard `DISCOVERY`. |
| `lab/MISSION.md` | Adds an OP191 authorization for only native public qualification of Qwen3.5 BF16 0.8B and 2B, with no blind/server/V16 launch authority and no transfer/necessity/reasoning/efficiency claim (`lab/MISSION.md:3-8`). Retains “Retired OP190… No automatic successor” (`:10-11`). Adds OP191 review/record requirements and says a mechanism-free solver ends the claim (`:20-29`, hunk `@@ -10,6 +17,16 @@`). | Declares a successor to the retired task while leaving “No automatic successor” in place. That is at least a textual/governance tension needing review, not proof by itself that OP191 is unauthorized. |
| `lab/mission.json` | **Not changed**; remains closed/OP190 (`lab/mission.json:1`). | Contradicts the OP191 text and guard contract requirements. |
| `lab/predecessor-evidence-locks.json` | Adds `closure-summary-attention-carrier-v1`, pointing to `lab/rolling-recurrent-fixed-attention-v1-result.json`, 63,832 bytes, SHA-256 `4f68…a0b5c`, classification `reject`, pointer `/verdict` (`:17-22`, hunk `@@ -13,5 +13,12 @@`). | Records another rejected result. It does not itself authorize OP191 execution. The referenced result file was not listed missing, but its contents were not supplied. |
| `scripts/neo_draw_guard.py` | Updates `PRIOR` from `771a…5ea` to `1312…a388` (`:82`); adds `DISCOVERY` and `NATIVE = 'tools/qwen35-small-probe/qtape/holo/discovery/native.py'` (`:84-85`); adds `admitted()` (`:88-111`); changes `mission_blocks()` to skip admitted paths (`@@ -117,7 +145,7 @@`); changes install message to OP191/public-CPU-only (`@@ -151,7 +179,7 @@`). | Creates a narrowly allowlisted admission path: only `TASKS.md`, `lab/mission.json`, and `NATIVE`; requires index `mission.json` to be stage `OP191`, mode `native`, claim `public-qualification`, exact top-level keys, workers exactly `{'08b','2b'}`, `checks.blind is False`, first unchecked task equal to `DISCOVERY` exactly once, worktree bytes equal index blobs, TASKS/native SHA-256 values consistent, and literal `v11_register_payload_module(` absent from `native`. Exceptions return `False`. |
| `scripts/neo_mission.py` | `preflight()` now requires stage `OP191`, checks committed `scripts/neo_op191.py` and `neo_draw_guard.py`, runs guard `--status`, imports `neo_op191`, calls `neo_op191.validate(raw, arm)` (`:86-91`). `launch()` now rejects external paths, requires arm in `('08b','2b')`, re-runs preflight, and returns `neo_op191_deploy.launch(...)` (`:96-99`). Help text changed to say external paths are forbidden (`:105`). HEAD-side loop validation, bring-up checks, artifact pinning, and `systemd-run` resource properties are removed (`@@ -83,56 +83,26 @@`). | Moves validation and launch to unreviewed/unavailable modules. The explicit runtime safety controls are no longer present in the visible launch path. If launch reaches line 98, it imports the missing `scripts/neo_op191_deploy.py`. |
| `scripts/test_neo_mission.py` | Replaces `assertFalse(hook.mission_violation(...))` with `assertTrue(not hook.mission_violation(p,data) or hook.admitted(p,data))` for `TASKS.md` and `lab/mission.json` (`:69-70`, hunk `@@ -66,7 +66,8 @@`). | Broadens the assertion so an admitted violation is accepted; it no longer independently requires `mission_violation` to be false. The shown diff contains no explicit positive test of `admitted()` or of each rejection condition. |
| `discovery/native_build.py` / `.json` | New build script/output records for 08b and 2b worker binaries. Git status for these is not supplied. | They are not read or hash-bound by any visible OP191 gate or contract. Details in section 5. |

**Installed hook:** the working `neo_draw_guard.py` differs from the installed HEAD hook, and `install_or_check` requires byte equality (`scripts/neo_draw_guard.py`, hunk `@@ -151,7 +179,7 @@`). That matches the supplied statement that guard status reports mismatch. The draft has not installed its new guard.

## 2. Referenced but missing files

The supplied verified-absent list is:

1. `lab/OP191_PROTOCOL.md` — directly linked from `lab/MISSION.md:3`.
2. `scripts/neo_op191_deploy.py` — imported in `scripts/neo_mission.py:98`.
3. `discovery/study.py`
4. `discovery/controls.py`
5. `discovery/native_test.py`
6. `discovery/test_study.py`

The supplied excerpts do not show the referrers for items 3–6; that does not dispute their absence. Also referenced but **not** reported missing: `scripts/neo_op191.py`, `tools/.../discovery/native.py`, the reference/worker-build modules imported by `native_build.py`, its beta-build hash file, and `lab/rolling-recurrent-fixed-attention-v1-result.json`. Their contents were not supplied, so their consistency cannot be checked here.

## 3. Internal consistency findings

**Consistent mechanically**

- `TASKS.md:14` exactly matches guard `DISCOVERY` (`scripts/neo_draw_guard.py:84`), and the guard’s first-unchecked/exactly-once checks match the intended OP191 task boundary.
- The guard’s `workers == {'08b','2b'}` and `neo_mission.launch` arm restriction align with the TASKS/MISSION 08b/2b scope, apart from display capitalization.
- `native_build.py`’s `SMALL` constant equals `native_build.json`’s `workers.08b` and `records.08b.artifacts.worker`.
- `native_build.py` allows both `08b` and `2b`, replaces three 0.8B-specific worker strings for 2B, and requires the 08b/2b workers to differ (`native_build.py:21-30,63-67`).

**Blocking mismatches**

1. **Contract mismatch is fatal to the visible admission gate.** Guard `admitted()` reads the Git index blob for `lab/mission.json` (`:93-94`) and requires stage `OP191`, mode `native`, claim `public-qualification`, plus exact keys `stage, mode, claim, sources, modules, workers, checks` (`:95-100`). Actual `lab/mission.json:1` is closed/OP190. Therefore `admitted()` returns `False` for every path while that index blob is present. `neo_mission.preflight()` also requires stage `OP191` (`:86`).
2. **The evidence does not show a coherent gate transition.** TASKS, MISSION, guard, test, and `neo_mission.py` describe OP191, while `mission.json` and the installed hook remain HEAD/OP190. The result is consistent with the supplied status: Blocked.
3. **`neo_op191` and its validation are unverifiable here.** `scripts/neo_op191.py` is called at `neo_mission.py:87,90-91`, but its source is not supplied. Whether it validates binary hashes, check executability, server/V16 prohibitions, timeouts, or anything beyond the visible guard cannot be established.
4. **The missing deploy module breaks the only visible launch path.** `neo_mission.py:98` imports it unconditionally when `launch()` executes. More importantly, the old explicit systemd sandbox/resource controls were deleted; no replacement is inspectable.
5. **The guard is narrower than the MISSION prose.** `MISSION.md:5-7` says the contract binds code, binary hashes, executable offline checks and no blind/server/V16 authority. Visible guard code checks only:
   - TASKS and `native.py` hashes;
   - `workers` key set, not the worker hash values;
   - `checks.blind is False`;
   - one banned literal token in `native.py`.
   
   It does not validate `native_build.json`, does not compare worker hashes to `native_build.json`, and has no visible server/V16 prohibition beyond the single token check. `neo_op191` could add checks, but that is not evidenced.
6. **The test change is not an independent proof of readiness.** `test_neo_mission.py:69-70` passes when either there is no mission violation or `admitted()` is true. It does not establish that the current index is OP191/admitted. With the actual closed index, `admitted()` is false; whether this test passes then depends on the unseen full `mission_violation()` behavior.
7. **Default arm concern.** `preflight(arm="live")` remains the signature (`neo_mission.py` hunk header), `neo_op191.validate(raw,arm)` is called (`:90-91`), and parser default remains `--arm` `live` (`:106`), while launch only permits `08b`/`2b` (`:96`). Whether status with the default arm is accepted depends on unseen `neo_op191.validate`; this needs review, not assertion of failure.
8. **The working build script is outside the visible admission boundary.** Guard hashes `.../discovery/native.py`, not `native_build.py` or `native_build.json`; `admitted()` only reads those three allowed paths.
9. **MISSION wording conflict.** OP190 is still “Retired… No automatic successor” (`:10-11`), and the new OP191 block also ends “No automatic successor” (`:29`), while TASKS installs OP191 as the next unchecked task. A reviewer should record an explicit authorization decision rather than treating the draft edit as self-authorizing.

## 4. Safety bounds: stated, enforced, or removed

| Bound | Where it appears | Enforcement status |
|---|---|---|
| `MemoryMax=8G`, `MemoryHigh=6G`, `MemorySwapMax=0` | HEAD-side `neo_mission.py` launch properties, removed in working hunk `@@ -83,56 +83,26 @@` | Enforced by HEAD `systemd-run --property` only if that code ran. Removed from visible OP191 launch. Nominal `MemoryHigh`–`MemoryMax` band is 2G; there is no separate “headroom” variable. No visible OP191 memory bound. |
| CPU pinning `CPUAffinity=0-5` | Same removed HEAD block | Enforced in HEAD launch via systemd; absent from visible OP191 path and build. |
| CPU nice / I/O scheduling `Nice=12`, `IOSchedulingClass=idle` | Same removed HEAD block | Enforced in HEAD launch via systemd. No separate `ionice` setting shown; no equivalent in visible OP191 code/build. |
| Task/thread limits `TasksMax=48`, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1` | Same removed HEAD block | Enforced in HEAD launch. These are task/thread caps, **not call/forward caps**. Absent from visible OP191 path. |
| Timeout `RuntimeMaxSec=1100` | Same removed HEAD block | 1,100-second runtime cap enforced in HEAD launch. No timeout is set in `native_build.py`’s compiler/linker calls, and none is visible in OP191 code; missing deploy is unknown. |
| User/filesystem/network/device sandbox: `User=neo3000`, `WorkingDirectory=/home/neo3000/neo-inference`, `NoNewPrivileges=yes`, `PrivateNetwork=yes`, `PrivateDevices=yes`, `ProtectSystem=strict`, `ReadWritePaths=/home/neo3000/neo-inference/runs` | Same removed HEAD block | Enforced by HEAD systemd invocation. Not visible in the draft; must be reviewed in `neo_op191_deploy.py` if required. |
| Call/forward caps | None in supplied excerpts | No numerical model-call or forward cap is stated or enforced anywhere visible. “Zero forwards eliminated” in MISSION is a status/history statement, not a cap. `TasksMax=48` is not a call cap. The missing protocol may define caps, but that cannot be audited. |
| Guard admission controls | `neo_draw_guard.py:88-111`, `:145-149` | Enforced in code when guard evaluates the listed paths: path allowlist, index contract fields, worker key set, literal `blind is False`, exact first task, hashes, banned literal token. These are admission checks, not resource limits. They do not enforce memory, timeout, CPU affinity, niceness, or call counts. |
| “No blind/server/V16 authority”; no transfer/necessity/reasoning/efficiency claim; diagnostic cannot earn claims | `lab/MISSION.md:5-8` | Prose only. Visible code checks `checks.blind is False`; visible code has no server/V16 or claim-enforcement check. |
| Compiler scratch restrictions | `native_build.py:58-62` | Enforced in code when `main()` runs: resolved `TMPDIR` root, target directly below it, path component `Scratch`, filesystem type not `tmpfs`/`ramfs`, and fresh `target` (`mkdir` without `exist_ok`). Compiler `TMPDIR` is `out` (`:41-42`). |
| Build resource limits | `native_build.py:33-54` | None visible: no memory cap, timeout, nice/ionice, CPU pinning, or call cap around `g++`. |
| Build integrity checks | `native_build.py:47-49,63-67` | Enforced in code on each run: prebuilt libraries must match `beta_build.json` hashes; 08b worker must equal `SMALL`; 08b and 2b graph hashes must match; workers must differ. These are integrity/drift checks, not runtime safety limits. |

**Bottom line:** the only concrete resource/isolation bounds in the evidence are in the removed HEAD `systemd-run` launch block. The OP191 draft’s actual runtime bounds are not inspectable and therefore not shown to be enforced. Any review of the missing `neo_op191_deploy.py` must verify actual enforcement, not accept prose.

## 5. What `native_build.py` builds, and what `native_build.json` proves

**It builds two native worker binaries, not the model or a qualification result.**

- `sources(arm)` obtains `(graph, worker)` generated C++ text from `reference.instrument()`; for `2b` it replaces `size = 1516744736`→`3775709216`, `width = 1024`→`2048`, and `Qwen3.5-0.8B-BF16.gguf`→`Qwen3.5-2B-BF16.gguf` (`native_build.py:21-30`).
- `build()` compiles `graph` and `worker` as C++17 with `-O2 -DNDEBUG -DGGML_USE_CPU -march=amdfam10` and the listed include paths, then links each worker executable with static `libstdc++`/`libgcc`, `-Wl,--wrap=sqrtf`, and prebuilt `build/catcas-cpu/neo` libraries (`:33-54`). `-march=amdfam10` is also a portability constraint.
- `main()` builds both `08b` and `2b` under a target directory, checks the hardcoded 08b worker hash, equal graph hashes, and differing workers, then prints JSON (`:57-69`). It does not execute either binary, load weights, or contact a model. Its docstring says “No model contact.”
- `native_build.json` records hashes for graph source, worker source, objects, linked libraries, and executables. Internally it shows: identical graph/object/library hashes across arms; 08b worker `22cd…d8d64` matching `SMALL`; 2b worker `855a…636e08` differing; different worker-source inputs.

**What the JSON proves:** only that the recorded hash fields are internally consistent with the supplied script’s hardcoded `SMALL` check and, conditionally, with a rerun against the same beta-build hashes. It is a self-generated, unsigned record; it does not pin or verify the builder’s own hash, records no compiler identity/version or flags, and has no trusted attestation. It does **not** prove reproducibility, semantic correctness of the 2B substitutions, successful execution, safety/resource compliance, or any qualification result. No visible code in the supplied OP191 gate reads `native_build.json` or compares its `workers` hashes to the mission contract.

## 6. Proposed reviewed continuation path

No launch, hook installation, staging, reset, or file edit should occur until the coordinator decides whether OP191 is authorized at all. The draft is not evidence of authorization because `lab/mission.json:1` remains closed/OP190 and “No automatic successor” remains in MISSION.

### If OP191 is to proceed

1. **First obtain explicit human/coordinator review** of the OP190→OP191 transition and resolve the “No automatic successor” wording. Before any new study/contact, record the OP190 stop analysis: opposite optimal probes under identical individual sensor summaries, the joint observation, real downstream payoff, and comparison with a compact joint solver. If one scalar suffices, the model cannot observe the distinction, or a mechanism-free solver ends the claim, stop before contact. Put this in the missing `lab/OP191_PROTOCOL.md` once pre-created empty.
2. **Do not edit any already-dirty tracked file under the current dispatcher rule.** The dirty files in the supplied diff are `TASKS.md`, `lab/MISSION.md`, `scripts/neo_mission.py`, `scripts/neo_draw_guard.py`, `scripts/test_neo_mission.py`, and `lab/predecessor-evidence-locks.json`. Review them as-is; if any requires modification, stop and return to the coordinator rather than resetting, stashing, deleting, bypassing hooks, or weakening the dispatcher.
3. **Use only eligible paths for new edits:**
   - `lab/mission.json` is unchanged in the supplied diff, hence a clean tracked candidate for an edit grant after review.
   - Pre-create empty untracked files for the six missing references: `lab/OP191_PROTOCOL.md`, `scripts/neo_op191_deploy.py`, `discovery/study.py`, `discovery/controls.py`, `discovery/native_test.py`, `discovery/test_study.py`. Optionally pre-create a new empty test/review file for guard negative tests, since `scripts/test_neo_mission.py` is dirty and cannot be edited under the rule.
   - Treat `discovery/native_build.py` and `.json` as frozen evidence unless the coordinator confirms they are clean tracked. As non-empty untracked files they would not be eligible for edit grants; any additional verification should go in a new pre-created empty file.
4. **Fill the protocol, deploy, study/controls, and tests first.** The missing deploy module must implement and visibly enforce the reviewed runtime bounds (memory/high/swap, CPU affinity, nice/I/O, timeout, sandbox, worker/task limits, any approved call caps) and binary hash pinning. It must accept only the approved arms and no external paths. Offline tests must cover guard rejection cases: wrong stage/mode/claim, extra/missing keys, wrong workers, `blind` true, wrong task, hash mismatch, banned token, stale index, and arm/path rejection. Do not invent results for the unshown `scripts/neo_op191.py`; inspect and validate it during the authorized continuation.
5. **Reconcile the contract only after implementation and hashes are final.** Fill `lab/mission.json` with the reviewed OP191/native/public-qualification contract required by the guard and by inspected `neo_op191.validate`. It must match the actual staged `TASKS.md` and `native.py` hashes and exact contract shape. Stage the admitted paths so worktree data equals index blobs, as `admitted()` requires.
6. **Handle the hook explicitly.** After review of the new guard, an authorized reviewer must update the installed hook to the reviewed guard so `--status` no longer reports source/hook mismatch. This is synchronization with the reviewed guard, not weakening. Do not launch while the hook or status gate is failing.
7. **Resolve the native-build evidence separately.** If the JSON is to be relied upon, have an authorized reviewer independently rerun or verify the build in fresh disk-backed `Scratch`, compare all hashes including a pinned builder hash, and verify that contract worker hashes match the produced binaries. Otherwise treat the JSON as hash-only evidence and claim nothing from it.
8. **Only then run offline gates and seek separate approval for any contact.** No blind, server, or V16 authority is established by this draft. MISSION requires a separate reviewed machine gate before any blind draw (`lab/MISSION.md:20-29`). If any offline check fails, a compact solver suffices, or a mechanism-free solver ends the claim, stop before contact.

### If review finds the dirty files unacceptable or authorization absent

Do not modify or discard them. Preserve the working diff and build evidence, record the review decision in a pre-created empty untracked file if desired, and return the decision to the coordinator. Any later cleanup/archival must be explicitly authorized and preserve the work; it should not be disguised as an edit grant or performed by weakening/bypassing the dispatcher.

## Missing evidence / limits

- Contents of `scripts/neo_op191.py`, `native.py`, reference/worker-build modules, beta-build JSON, and the rejected carrier result were not supplied.
- Whether `discovery/native_build.py`/`.json` are tracked, untracked, staged, or clean is not supplied.
- The full `neo_draw_guard.py`, including complete `mission_violation()` and status handling, is not supplied; conclusions about it are limited to shown hunks.
- No tests, guard runs, build reproducibility, or model execution are established by the supplied material. The draft currently provides no evidence of a completed qualification.
