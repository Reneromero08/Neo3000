# Managed delegation

Run from Neo3000 root with JSON on stdin:
`python3 -IB .agents/skills/neo-delegate/scripts/dispatch.py managed --scratch "$payload"`

Replace `managed` with `commit` only for an explicitly authorized separate commit. Lead only with `opencode-go/deepseek-v4.1-flash`. Preserve the latest verified receipt. Operations run in bwrap; no fallback. Each turn's existing path access must be explicit clean tracked files or explicitly precreated empty untracked paths, with exact SHA-256. Edits require expected hashes and review; after edits run fresh tests.

Inspect:
```json
{"goal":"Inspect input validation","read":["example.py"]}
```

Edit:
```json
{"receipt":"LATEST_RECEIPT","instruction":"Add validation","files":{"example.py":"CURRENT_SHA256"},"commands":["python3 -B -m unittest test_example.py"],"review":"Scope verified."}
```

Shared chat review:
```json
{"receipt":"LATEST_RECEIPT","shared":true,"instruction":"Review the alternative in chat."}
```

Approve tested result:
```json
{"receipt":"LATEST_TESTED_RECEIPT","approved":{"example.py":"FINAL_SHA256"},"message":"Validate input"}
```
