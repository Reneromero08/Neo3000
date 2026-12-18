# NEO3000 Claims Ledger

Single table of established, unproven, and retired claims. Class: A (placement),
B (reasoning), C (catalytic advantage). Scope and limits are mandatory.

| ID | Class | Status | Claim | Evidence | Scope / limit |
|---|---|---|---|---|---|
| A-01 | A | established | OP188/OP189 moved Qwen block 0 and two full 24-block passes into V16 with independent checks | `lab/BLOCK188.md`, `lab/FULL_QWEN.md` | Public integration; no saved pass |
| A-02 | A | established | OP195 live guest parity matched fresh native and saved OP189 guest | `lab/OP195.md`, `lab/op195-live.json`, `lab/op195-contract.json`, `lab/op195-audit.json`; guest `c4076b4d795d5b604a9f93651925e8410fb57374f7cbd008cf2dbd304cf55df2`; live `cab3008dc916e2e502a8cc6e7b3afd617ae56b2510cce0653eb30091a80cf97b`; final `8c0638b45717758635b408441bd4a0e15aaf79e5704e7713a7e59441cd06c261` | Single public arm; retained XOR backup; no blind/reasoning/speed/memory claim |
| A-03 | A | established | CatCAS host PoCs execute transparent fixed-point register programs with tape restoration | `lab/ONBOARDING.md` §4; CatCAS `runs/catalytic_poc_001`, `runs/catalytic_poc_002` | Python host PoC; not native FP32 parity; 0 whole forwards eliminated |
| B-01 | B | unproven | CAT_CHAT can retain and use unresolved vector state for later model decisions | `lab/CAT_CHAT.md`, `lab/OP190.md`, `lab/HIDDEN_CHAIN.md` | No model-facing latent-thinking result yet |
| B-02 | B | retired | OP190 two-site instrument is evidence of general revision | `lab/OP190.md`, `lab/ONBOARDING.md` §5(a) | Negative result (`10 < 12`); compact solver solved OP191 draft 192/192 |
| B-03 | B | unproven | Training-free soft-thinking mixture is a viable latent-reasoning route | `lab/delegate-reports/2026-12-17/`, `lab/ONBOARDING.md` §8 | Candidate only; shortcut audit required |
| C-01 | C | unproven | Catalytic compute provides verified net whole-forward advantage | `lab/WHOLE_FORWARD.md`, `lab/ONBOARDING.md` §5-6 | Zero qualifying whole passes; clean-space/operation tradeoff |
| C-02 | C | unproven | Guest MLP runs without the OP189 XOR backup | `lab/OP195.md`, `lab/ONBOARDING.md` §6 | Still missing; parity does not prove backup-free |
| C-03 | C | retired | The `0152`-`0158` carrier/writer/phase substrates establish useful native recurrence | `TASKS.md`, `lab/CHECKPOINT.md`, `lab/CATALYTIC_INFERENCE_NORTH_STAR.md` | Rejected/closed families; do not mint variants |
| C-04 | C | established | Catalytic operations work when nonlinear inputs are clean and tape consumers are linear | `lab/ONBOARDING.md` §5(c), `lab/OP195.md` | Mechanism limit, not a resource advantage |

## Maintenance

- A new claim adds one row and an evidence link, not a prose essay; use exactly
  one status: `established`, `unproven`, or `retired`.
- A status change requires an evidence path, scope/limit, and commit message.
- Negative results stay as rows; retired claims retain their original evidence.
- `TASKS.md`, `lab/MISSION.md`, and `lab/CHECKPOINT.md` point to rows here
  instead of repeating verdicts.
