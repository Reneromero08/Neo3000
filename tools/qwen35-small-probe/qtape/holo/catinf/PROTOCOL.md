# OP195 Public Engineering Validation Protocol (Draft)

**Status:** Proposed protocol only. Not executed. No results, conclusions, or claims are made here.

## Authorization and scope

This protocol covers standalone public engineering validation of OP195 using:
1. compiled `exact_test` and `fixed_test` C differential checks on CatCAS;
2. a future, gated `exact_replay.c` check using saved public input only against an OP189 live reference.

No inference about correctness, equivalence, performance, security, or mission acceptance is permitted until explicit mission approval. The replay stage is unauthorized until that approval is granted.

## Common controls

- Use only public repository artifacts and the declared empty output directory for `python3 -IB exact.py OUT`.
- Record source hashes, compiler and flags, environment, and input hashes before execution.
- Use deterministic public inputs and fixed seeds; no secrets, network access, model launches, VM startup, host changes, or external actions.
- Build in isolation from the generated `loop.h`/`attention.h` originals as required; preserve all native floating-point rounding.
- Predeclare expected observable outputs before running. Any build failure, crash, timeout, unexpected diagnostic, `numeric_error`, `cat_error`, or readback mismatch is a failure, not a pass.
- Repeat each run and require identical observables. A deliberately mutated control must fail the differential harness.

## Stage A: CatCAS compiled C differential

Run compiled `exact_test` and `fixed_test` on CatCAS against the same public vectors and seed.

Compare and record:
- exit status and termination signal;
- stdout and stderr byte-for-byte under the declared harness format;
- machine-readable summary fields and error flags;
- build provenance and input hashes.

Controls:
- clean build from pinned public sources;
- fixed execution environment and locale;
- deterministic vector order;
- negative control with one declared input or expected output altered;
- no editing of results after collection.

Stage A passes only if both binaries build, all required cases complete, observables match the predeclared expectations, and negative controls fail as required. Stage A is evidence limited to the tested public cases; it is not a proof of general equivalence.

## Stage B: Future gated `exact_replay.c`

Execute only after explicit mission approval.

- `exact_replay.c` must consume saved public input only. It must not generate inputs, launch a model, use a live guest, or access external resources.
- Compare replay observables against the OP189 live reference supplied under the approved gate, using the same predeclared output schema and error criteria.
- Record hashes of the saved input, binaries, and reference output before comparison.
- Require exact observable agreement; any mismatch, missing field, error flag, or harness failure stops the run and is reported unresolved.
- Do not substitute a newly generated reference or silently retry with changed inputs.

## Limits and reporting

This protocol does not authorize execution of Stage B, model launches, VM use, or any claim of correctness, equivalence, safety, or acceptance. Report only observed outputs, control outcomes, failures, and unresolved decisions. Absence of evidence is not a pass.
