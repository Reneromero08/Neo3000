#!/usr/bin/env python3
"""Build the read-only takeover complementary batch from repository files."""
import json, os, subprocess, pathlib, sys
NEO = pathlib.Path(os.environ.get("NEO_ROOT") or pathlib.Path(__file__).resolve().parents[4])
LAB = pathlib.Path(os.environ.get("AGS_LAB_ROOT") or NEO.parent / "agent-governance-system/THOUGHT/LAB")
def rd(p, lines=None):
    t = pathlib.Path(p).read_text(errors="replace")
    if lines: t = "\n".join(t.splitlines()[lines[0]-1:lines[1]])
    return t
def sh(*a):
    return subprocess.run(a, cwd=NEO, capture_output=True, text=True).stdout
def block(name, text): return f"\n===== {name} =====\n{text}\n"
D = NEO/"tools/qwen35-small-probe/qtape/holo/discovery"

RULES = ("READ-ONLY AUDIT. Text-only analysis; do not claim execution. Forbidden for you and any helper: "
 "VM startup, GUI actions, host input, USB, libvirt changes, destructive operations, worktrees, clones, "
 "checkout copies, RAM-backed scratch, model launches, commits. No secrets or held-out answers exist in this brief.")
MISSION = (
 "Project NEO3000 (CAT_CHAT goal): a frozen Qwen should keep reasoning in persistent latent vector state "
 "across operations, keep unresolved alternatives, take in late evidence, choose its own next probe and revise, "
 "translating to text/tools only at the boundary. Prior results: OP189 ran two full tokenizer-free Qwen3.5-0.8B "
 "24-block passes inside a QEMU V16 guest with fixed feedback x/256, bit-exact vs native (placement only). OP190 "
 "had Qwen-state-driven affine heads choose a probe and a ticket on a two-site fault task; it FAILED its frozen "
 "switch criterion (10 < 12) and every single coordinate of 1,024 solved all 64 cases; a 3-bit table also solved "
 "it. Zero whole forwards eliminated. The OP190 stop says: before any new study, identify a decision with opposite "
 "optimal probes under identical individual sensor summaries, state the joint observation, a real downstream payoff, "
 "and compare with a compact joint solver. If one scalar suffices or the model cannot observe the distinction, stop "
 "before contact. A mechanism-free solver ends the claim. " + RULES)

jobs = []
jobs.append({"id": "shortcut",
 "assignment": ("Act as adversarial task analyst for the draft OP191 instrument. From task.py and native.py: "
  "(1) state the generative model, observations, probe/pilot choice, actuator choice and reward exactly; "
  "(2) derive the Bayes-optimal policy in closed form; (3) construct the SMALLEST exact or near-exact compact solver "
  "(single coordinate, scalar threshold, linear projection, independent per-sensor summaries, small lookup table over "
  "signs/classes, direct permutation-routing arithmetic) and state whether it matches the optimum; (4) say whether the "
  "optimal probe ever differs between cases whose individual sensor summaries are identical, i.e. whether joint "
  "information is actually REQUIRED; (5) find leakage (labels, scalars, seeds, structure recoverable from the packet). "
  "Give concrete code-line citations. Verdict: VULNERABLE / NOT VULNERABLE / UNDETERMINED with the strongest counterexample."),
 "context": block("discovery/task.py", rd(D/"task.py")) + block("discovery/native.py", rd(D/"native.py"))
   + block("scripts/neo_op191.py", rd(NEO/"scripts/neo_op191.py"))
   + block("lab/OP190.md lines 138-153 (why a compact policy won)", rd(NEO/"lab/OP190.md", (138,153)))})

jobs.append({"id": "reconcile",
 "assignment": ("Reconcile the unfinished OP191 working tree against the committed (HEAD) state. Committed mission "
  "is closed after OP190; mission.json is {\"claim\":\"bounded-policy\",\"mode\":\"closed\",\"stage\":\"OP190\"}; "
  "status prints Blocked; the installed pre-commit hook is byte-identical to the HEAD guard, so the working guard reports a mismatch. "
  "From the diffs: (1) list what each change does; (2) list every file referenced by the draft that is missing "
  "(the brief lists the ones found missing); (3) check internal consistency between TASKS/MISSION/neo_mission/guard/test/"
  "neo_op191/native_build; (4) extract every safety bound (memory limits, MemoryMax/MemoryHigh/Swap, headroom, call caps, "
  "timeouts, nice/ionice, CPU pinning) and say whether it is enforced in code or only stated; (5) say what native_build.py "
  "actually builds and whether native_build.json proves anything beyond hashes; (6) propose a reviewed continuation path "
  "that respects a dispatcher rule allowing edit grants only on CLEAN tracked files or PRE-CREATED EMPTY untracked files "
  "(no weakening the dispatcher, no discarding work). Cite lines."),
 "context": block("git diff TASKS.md lab/MISSION.md scripts/neo_mission.py scripts/neo_draw_guard.py scripts/test_neo_mission.py lab/predecessor-evidence-locks.json",
     sh("git","diff","--","TASKS.md","lab/MISSION.md","scripts/neo_mission.py","scripts/neo_draw_guard.py","scripts/test_neo_mission.py","lab/predecessor-evidence-locks.json"))
   + block("discovery/native_build.py", rd(D/"native_build.py")) + block("discovery/native_build.json", rd(D/"native_build.json"))
   + block("lab/mission.json", rd(NEO/"lab/mission.json"))
   + block("missing referenced files (verified absent)", "lab/OP191_PROTOCOL.md\nscripts/neo_op191_deploy.py\ndiscovery/study.py\ndiscovery/controls.py\ndiscovery/native_test.py\ndiscovery/test_study.py")})

jobs.append({"id": "concurrent",
 "assignment": ("Classify concurrent dirty work that must be protected. For the llama.cpp source diffs, the CMake change, "
  "the untracked closure-summary-carrier-probe tool (files dated Aug 7 2026) and the untracked closure JSON: (1) what "
  "mechanism each implements, (2) whether it is plausibly part of OP191 or a separate carrier/MoE instrumentation line, "
  "(3) whether it is opt-in or changes default llama.cpp behaviour (risk to any native build or the stable server), "
  "(4) concrete interference risks if an OP191 native worker were built from this tree. Cite lines."),
 "context": block("git diff src/llama-context.cpp src/llama-graph.cpp tools/CMakeLists.txt",
     sh("git","diff","--","src/llama-context.cpp","src/llama-graph.cpp","tools/CMakeLists.txt"))
   + block("tools/closure-summary-carrier-probe/closure-summary-carrier-probe.cpp (first 140 lines)",
     rd(NEO/"tools/closure-summary-carrier-probe/closure-summary-carrier-probe.cpp", (1,140)))
   + block("lab/closure-summary-attention-carrier-v1.json (first 60 lines)", rd(NEO/"lab/closure-summary-attention-carrier-v1.json",(1,60)))
   + block("discovery/native_build.py (to judge interference)", rd(D/"native_build.py"))})

jobs.append({"id": "frontier",
 "assignment": ("Bridge the AGS Lab frontier to NEO. (1) Does the Compass card already supply a fixture where identical "
  "individual sensor summaries require opposite experiment choices? State it precisely and whether it can be posed to a "
  "frozen Qwen as continuous vectors without leaking the answer. (2) Design the minimal Qwen-facing instrument built on that "
  "fixture with a real external payoff, and the strongest compact JOINT baseline (joint table, exact Bayes) plus the "
  "marginal-summary planner ceiling. Say honestly whether any frozen model could beat the joint table, and what claim a "
  "tie would still support (e.g. model-necessity is not claimable, but latent joint retention is). (3) From the C-Wall 2 "
  "TreeEval card, explain the backup-free sibling-borrowing restoration and whether it could replace a full clean backup "
  "of a borrowed latent tape in a Qwen loop; state the clean-space barrier it hit. (4) From the V16 workspace doc, list any "
  "existing V16 mechanism directly reusable. Be concrete and skeptical."),
 "context": block("COMPASS-20261216233546", rd(LAB/"_refactor/handoffs/COMPASS-20261216233546.md", (1,40)))
   + block("WALL2-20261214102640 (excerpt)", rd(LAB/"_refactor/handoffs/WALL2-20261214102640.md", (1,22)))
   + block("knowability_bridge/v16/WORKSPACE.md", rd(LAB/"CAT_CAS/active/birth_of_a_compass/neon_compass_aids/knowability_bridge/v16/WORKSPACE.md"))})

payload = {"goal": "Read-only takeover audit of NEO3000 OP191. Report only what your evidence supports, with line citations and uncertainty.",
           "context": MISSION, "jobs": jobs}
out = pathlib.Path(sys.argv[1]); out.write_text(json.dumps(payload))
print(out, len(json.dumps(payload)), [ (j["id"], len(j["context"])) for j in jobs])
