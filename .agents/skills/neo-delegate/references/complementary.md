# Complementary mode

Use this option when combining different observations could answer a question that any single view leaves open. The main agent picks the roles, evidence, and stopping point. A batch can stand alone. There is no required research protocol or follow-up phase.

## Divide the evidence

1. Decide what observation would change your conclusion. Give each worker a different way to find or challenge it. For example, one can trace actual behavior while another derives the expected behavior from a specification. An independent critic can try to produce a small counterexample.
2. Put the common goal and only genuinely shared facts in the top-level fields. Put each worker's evidence in its own `context`. Include matching identifiers such as the version, input and units. Keep any answer key with the main agent.
3. Ask for concrete observations, source locations and uncertainty. Workers are independent text-only Flash sessions without tools or helpers. Only the coordinator sees all reports.

## Dispatch

Use the same dispatcher, working directory and disk Scratch conventions as [the main skill](../SKILL.md). Run the following with `dispatch` set as shown there.

```bash
python3 -B "$dispatch" complementary <<'JSON'
{
  "goal": "Determine how the cutoff behaves. Report only what your source supports.",
  "context": "Release demo-3. Evaluate n = 4.",
  "jobs": [
    {"id": "implementation", "assignment": "Evaluate the code at this input.", "context": "demo.py line 1 returns n < 4."},
    {"id": "specification", "assignment": "Find the expected outcome at this input.", "context": "spec.txt line 8 says to accept 4 and below."}
  ]
}
JSON
```

Give at least two jobs unique IDs. Vary the question, the evidence, or both. Both context fields are optional strings. The dispatcher sends each worker the common brief and only its own assignment and excerpt, alongside the normal session rules. It never forwards sibling reports. Keep private user data and secrets out of every field.

## Reconcile and verify

Compare the underlying observations on the same case. A majority vote can hide a contradiction. In the example, the implementation rejects 4 and the specification accepts it. Verify that boundary directly. If two reports concern different releases, establish a common release before treating them as contradictory. Missing evidence remains unresolved. Ask the smallest useful follow-up if needed.

Use the reports as proposals. Independently check any changes or conclusions. When useful, record which job and answer hash informed the decision, what you accepted or corrected and the check that settled it. The main agent decides whether to continue, integrate a change within its authority or return the findings.

## Recover a partial batch

Progress on stderr includes the batch `receipt` and each verified job. The final JSON on stdout includes answers, worker references, input and answer hashes, and `reused` per job. The dispatcher stores session IDs and hashes under `LAW/CONTRACTS/_runs/delegate/`. It has no fixed research deadline.

If a worker fails, diagnose the failure and repeat the same request with the batch token in a top-level `receipt` field. Keep the same workspace and OpenCode session store. Completed jobs are reverified and read from their original sessions. Only jobs without a verified record run again. An incomplete batch does not produce a combined result. A failed route or receipt check must be reported and resolved. Changed evidence or assignments require a new batch.
