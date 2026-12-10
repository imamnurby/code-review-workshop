---
name: custom-review
description: Review an incoming change to the workshop waitlist using project guidelines, prepared repository context, tool diagnostics, and executable evidence when feasible.
---

# Review a waitlist change

1. Confirm the Git comparison target and read the incoming diff. Use [review-guidelines.md](references/review-guidelines.md), the root `AGENTS.md`, and the waitlist contract.
2. Read `.review-demo/preparation.txt`. Check its base and HEAD against the review target. If preparation is missing, stale, or incomplete, ask the operator to run the preparation wrapper before making claims about its results.
3. Use the collected references to choose where to inspect next. Keep the raw check results separate from the findings. Use the diff or baseline to establish whether a diagnostic is attributable to the change.
4. Investigate potential regressions. For a behavioural finding, derive the expected result from the contract and, when feasible, write and run a minimal reproducer. Keep temporary evidence under `.review-demo/` or run it inline. Record the exact command and observed output.
5. Remove duplicate, irrelevant, and unsupported claims. Label findings as **Reproduced** or **Not reproduced** and include any limitation that affects the claim.
6. Report findings before edits. Leave application files and Git state untouched.

For each finding give the **title**, **severity**, **file and line**, **explanation**, **impact**, **evidence**, and **suggested action**. Include a short **Required checks** summary that distinguishes diagnostics, test failures, and execution failures. If a check could not run, name it and state what remains unknown.
