---
name: custom-review
description: Prepare and review an incoming change to the workshop waitlist using project guidelines, repository context, tool diagnostics, and executable evidence when feasible.
---

# Review a waitlist change

1. From the repository root, run `bash .agents/skills/custom-review/scripts/prepare-review.sh` on each invocation. Pass the requested baseline as the script argument if it differs from the default `workshop/baseline`. Use the active Python environment and record the exit status.
2. Continue on status `0` or `1`. Read the generated `.review-demo/preparation.txt` and verify that its base and HEAD match the review target. If preparation cannot run, returns status `2`, or does not produce a matching report, report the blocker and stop the review.
3. Inspect the scoped diff against the same baseline. Use [review-guidelines.md](references/review-guidelines.md), the root `AGENTS.md`, and the waitlist contract.
4. Use the collected references to choose where to inspect next. Keep the raw check results separate from the findings. Use the diff or baseline to establish whether a diagnostic is attributable to the change.
5. Investigate potential regressions. For a behavioural finding, derive the expected result from the contract and, when feasible, write and run a minimal reproducer. Keep temporary evidence under `.review-demo/` or run it inline. Record the exact command and observed output.
6. Remove duplicate, irrelevant, and unsupported claims. Label findings as **Reproduced** or **Not reproduced** and include any limitation that affects the claim.
7. Report findings before edits. Keep writes limited to the report and temporary evidence under `.review-demo/`.

For each finding give the **title**, **severity**, **file and line**, **explanation**, **impact**, **evidence**, and **suggested action**. Include a short **Required checks** summary that distinguishes diagnostics, test failures, and execution failures. If a check could not run, name it and state what remains unknown.
