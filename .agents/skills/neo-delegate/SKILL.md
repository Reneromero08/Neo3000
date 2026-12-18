---
name: neo-delegate
description: Supervised OpenCode Go DeepSeek Flash delegation for NEO, with read-only discovery, scoped edits, named tests, receipts, and explicit commit permission.
---

# Neo Delegate

Use when the user says **delegate** or **swarm** in NEO. Supervised mode is the default. Run **explore -> verify -> work -> fresh reviewers -> verify**. The parent only manages, verifies, and retries. All labor runs through OpenCode Go DeepSeek Flash.

The provider and model are mandatory: `opencode-go` / `opencode-go/deepseek-v4.1-flash`. Use no other agents or fallback. Keep the OpenCode session ID private. Expose only `worker_ref` and `helper_count`.

Run from the exact **Neo3000 root** only:

```sh
dispatch=.agents/skills/neo-delegate/scripts/dispatch.py
python3 -IB "$dispatch" explore --scratch "$payload" <<<'{"goal":"Fix duplicate imports","context":"Selected code with locations","jobs":["Trace import insertion.","Identify missing regression cases."]}'
python3 -IB "$dispatch" work --scratch "$payload" <<<'{"receipt":"EXPLORATION_RECEIPT","synthesis":"I verified the alias collision. Preserve aliases and first-seen order.","context":"Reviewed source and test interfaces","jobs":["Return a minimal patch.","Return regression tests."]}'
```

Both phases are text-only. Use at least two distinct exploration jobs. Pass the verified exploration receipt to `work`. Set `payload` to the disk directory returned by `codex-scratch allocate delegate --kind temp --reason "OpenCode Go delegation receipts"` and release it when done.

Modes: regular `explore`, `work`, `complementary`, `managed`, `commit`. See [managed](references/managed.md), [complementary](references/complementary.md), [feedback](references/feedback.md), [tokens](references/tokens.md).

All managed modes start read-only. A persistent managed lead performs direct edits and tests. Subdelegation is not a path around grants. Require the exact NEO cwd, verified latest receipt, and exact allowed paths. Edits may hash only explicitly named clean tracked files or deliberately precreated empty untracked files. Tests are exact named tests only:

- `python3 -B -m unittest example_test.py`
- `python3 -B -m pytest -p no:cacheprovider tests/test_file.py`

Require sibling AGS utilities, OpenCode Go, and `bwrap`. Keep AGS source unchanged, stay in scope, and handle no secrets or external messages. Commits require explicit parent authorization via the managed `commit` step (the parent is the commit authority for work it is executing; do not stall asking the user for each commit). Only the parent verifies receipts, synthesis, and results. On ambiguity, mismatch, or missing verification, stop and return the decision to the parent.

- Use the assigned checkout, working directory and applicable AGS rules. Check active ownership before edits. Never delegate destructive actions, extra worktrees or clones, RAM scratch, desktop, device or VM operations. Keep secrets, unrelated user data and held-out answers out of prompts.
- Use an exploration receipt for directed work, a managed receipt for its next turn, and a complementary receipt for the identical batch. A work receipt records the workers and their helpers for lookup only. Resume always rechecks OpenCode evidence. Never treat a local record as authorization.
