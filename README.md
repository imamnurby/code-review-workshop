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

1. Read the [pull request](https://github.com/imamnurby/cs3227-code-review-hands-on/pull/1), the contract, and the scoped diff.

   ```bash
   git diff workshop/baseline HEAD -- waitlist/ tests/
   ```

2. With the virtual environment active, start `codex` and send this prompt.

   ```text
   Use $custom-review to review the cutoff change against workshop/baseline.
   ```

   The skill runs preparation and saves the context and diagnostics in `.review-demo/preparation.txt`.
   It continues on status `0` or `1`, so a tool diagnostic or test failure can inform the review.
   If preparation cannot complete, Codex reports the blocker.

3. Write your review. For each finding, identify the changed line, explain who is affected, and include the expected and observed behavior.
   Keep tool diagnostics in the check summary.
   Bring your findings to the debrief.

## How the review workflow works

```mermaid
flowchart LR
    Git["Baseline tag and PR checkout"] --> Prepare["Preparation script"]
    Skill["custom-review skill"] --> Prepare
    Prepare --> Context["Compare Python functions and find call sites"]
    Prepare --> Checks["Run Ruff, isort, and pytest"]
    Context --> Report["Preparation report"]
    Checks --> Report
    Report --> Review["Codex review"]
    Rules["Waitlist contract and review guidelines"] --> Review
    Review --> Evidence["Scope a reproducer and write findings"]
```

### The skill starts with preparation

When you invoke `$custom-review`, Codex runs the [preparation script](.agents/skills/custom-review/scripts/prepare-review.sh).
The script resolves `workshop/baseline` and the checked-out commit (`HEAD`).
It checks for tracked changes under `waitlist/` and `tests/` so the report describes committed exercise code.
It attempts both the context collector and the required checks, then writes their output and exit statuses to `.review-demo/preparation.txt`.
The first two lines of that report identify the baseline and the commit reviewed.
Each skill invocation regenerates the report for the current checkout.
You can also run `bash .agents/skills/custom-review/scripts/prepare-review.sh` directly to troubleshoot preparation.

| File | What it does |
| --- | --- |
| [collect-context.py](.agents/skills/custom-review/scripts/collect-context.py) | Uses Git to find added or modified Python files under `waitlist/`. It parses the old and current source into syntax trees, compares top-level functions, and looks for matching call names in tracked application and test files. |
| [run-checks.sh](.agents/skills/custom-review/scripts/run-checks.sh) | Runs each check in the active Python environment and records its result. Ruff checks configured lint rules, isort checks import order, and pytest runs the existing tests. |
| [pyproject.toml](pyproject.toml) and [requirements-demo.txt](requirements-demo.txt) | Configure the tools and pin the packages used in the exercise. |

The collector matches call names as written in the source.
Aliases and dynamic calls can be missed, and unrelated calls can share a name.
Use these matches as places to inspect and confirm their relevance in the code.

### The review uses the contract

The [custom-review skill](.agents/skills/custom-review/SKILL.md) tells Codex to check that the report matches the review target, inspect the scoped diff, and reproduce suspected behavior problems when possible.
[AGENTS.md](AGENTS.md) and the [review guidelines](.agents/skills/custom-review/references/review-guidelines.md) describe what to prioritize and how to report findings.
The [waitlist contract](docs/contract.md) defines the expected behavior.
Compare that contract with the implementation in [waitlist/offers.py](waitlist/offers.py) and the cases covered by [tests/test_offers.py](tests/test_offers.py).

When a requirement depends on a boundary, derive an expected result from the contract and exercise the values on both sides and at the boundary.
Record the command, expected result, and observed result so someone else can repeat the check.
A passing pytest run shows that the cases in the current suite passed.
The review decides which additional cases matter for the proposed change.
