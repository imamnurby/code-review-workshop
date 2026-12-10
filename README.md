# Workshop waitlist code review

Review a proposed change to the waitlist for a workshop with limited places.
The [contract](docs/contract.md) describes eligibility and offer ordering.

## Set up

Install Git, Bash, Python 3.11 or newer, and the [Codex CLI](https://learn.chatgpt.com/docs/cli).
Run `codex login` if needed.
On Windows, use WSL for the Bash commands below.

```bash
git clone https://github.com/imamnurby/cs3227-code-review-hands-on.git
cd cs3227-code-review-hands-on
git switch --track origin/feature/offer-cutoff
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-demo.txt
```

## Review the pull request

1. Read the [pull request](https://github.com/imamnurby/cs3227-code-review-hands-on/pulls), the contract, and the scoped diff.

   ```bash
   git diff workshop/baseline HEAD -- waitlist/ tests/
   ```

2. Run the preparation script with the virtual environment active.

   ```bash
   bash .agents/skills/custom-review/scripts/prepare-review.sh
   echo "Preparation exit status: $?"
   ```

   The script prints and saves the context and diagnostics in `.review-demo/preparation.txt`.
   Status `0` means the checks passed.
   Status `1` means a check reported a diagnostic or test failure. Continue to the review with that evidence.
   Status `2` means preparation could not complete. Read the terminal output and fix the execution problem before reviewing.

3. Start `codex` and send this prompt.

   ```text
   Use $custom-review to review the cutoff change against workshop/baseline.
   Inspect git diff workshop/baseline HEAD -- waitlist/ tests/ and read docs/contract.md.
   Use .review-demo/preparation.txt and leave the application files unchanged.
   Verify any suspected behavior change with a small reproducer when feasible.
   ```

4. Write your review. For each finding, identify the changed line, explain who is affected, and include the expected and observed behavior.
   Keep tool diagnostics in the check summary.
   Bring your findings to the debrief.
