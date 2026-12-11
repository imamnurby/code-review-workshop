# Hands-on: Reviewing Code with a Custom Codex Skill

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

For a returning checkout, run `git switch feature/offer-cutoff` and reactivate the virtual environment.

## Review the pull request

The review compares the checked-out cutoff branch (`HEAD`) with the starter commit `0ab6541c0d472ad2d00397e7510db860c1ff3cb8`.
The starter commit contains the waitlist code before the cutoff feature, and the skill uses it as the default comparison point.

1. Read the [pull request](https://github.com/imamnurby/cs3227-code-review-hands-on/pull/1), the contract, and the scoped diff.

   ```bash
   git diff 0ab6541c0d472ad2d00397e7510db860c1ff3cb8 HEAD -- waitlist/ tests/
   ```

2. From the repository root with the virtual environment active, start `codex`.
   A fresh checkout may ask you to confirm folder trust.
   Use `/skills` to find `custom-review` if needed, then send this prompt.

   ```text
   Use $custom-review to review the cutoff change against the starter commit.
   ```

   The skill instructs Codex to run preparation before investigating.
   The script writes its context and diagnostics to `.review-demo/preparation.txt`.
   Status `1` can mean a diagnostic or test failure that informs the review.
   Status `2` means preparation did not complete and the review should stop.

3. Write your review. For each finding, identify the changed line, explain who is affected, and include the expected and observed behavior.
   Keep tool diagnostics in the check summary.
   Bring your findings to the debrief.

## How the review workflow works

```mermaid
flowchart LR
    Change["Committed change and baseline"] --> Prepare["Preparation script"]
    Config["Trusted project configuration"] --> Prepare
    Prepare --> Functions["List changed Python files and functions"]
    Prepare --> Checks["Attempt required checks"]
    Functions --> Report["Preparation report"]
    Checks --> Report
    Report --> Review["Codex review"]
    Rules["Project guidelines and contract"] --> Review
    Review <--> Tools["On-demand context tools"]
    Review --> Findings["Findings with supporting evidence"]
```

### Configure the project

[review-config.toml](.agents/skills/custom-review/review-config.toml) specifies source directories, test directories, search scope, documentation, the baseline, and the required tool commands.
[AGENTS.md](AGENTS.md) and the [review guidelines](.agents/skills/custom-review/references/review-guidelines.md) capture what to prioritise and what behaviour to preserve.
The [waitlist contract](docs/contract.md) defines the expected behaviour.

Use configuration, rules, and scripts from a trusted project revision.
The workflow defaults to `origin/main` and refuses to proceed if the review changes its skill, instructions, or configured protected files.
Do not launch an unverified skill from an untrusted checkout.
Even when the configured commands are trusted, tests can execute code under review, so use an isolated environment for untrusted changes.

### Run required preparation

[prepare-review.py](.agents/skills/custom-review/scripts/prepare-review.py) resolves the base and checked-out commit, lists changed Python files and functions, and attempts all configured checks.
[run-checks.py](.agents/skills/custom-review/scripts/run-checks.py) records each command and its diagnostics.
The configuration declares which exit codes mean reported issues for each check.
The skill asks Codex to invoke preparation.
Once invoked, the script controls the mandatory steps.

You can run the same preparation directly for troubleshooting.

```bash
python .agents/skills/custom-review/scripts/prepare-review.py
cat .review-demo/preparation.txt
```

### Choose additional context

During investigation, the reviewer chooses which question to ask [code-context.py](.agents/skills/custom-review/scripts/code-context.py).
These commands can also be run independently.

```bash
python .agents/skills/custom-review/scripts/code-context.py changed-functions
python .agents/skills/custom-review/scripts/code-context.py find-callers offer_candidates
python .agents/skills/custom-review/scripts/code-context.py find-definition Entry
python .agents/skills/custom-review/scripts/code-context.py find-related-tests offer_candidates
```

Caller and test searches return syntactic matches from tracked Python files.
Use the resulting locations to inspect the original code.
Aliases and dynamic dispatch may be missed, and unrelated symbols can share a name.
A test that mentions a symbol still needs to be checked for relevant coverage.
The reviewer can then run a small check to establish the actual behaviour and explain it in the [structured review output](.agents/skills/custom-review/SKILL.md).

### Adapt the skill to another Python project

Copy the skill directory, update the configuration to name your project paths, baseline, documentation, required checks, and protected tool settings, and replace the review guidelines with your requirements.
Keep these changes in the trusted branch before reviewing a change.
If your trusted branch has a different name, pass `--trusted-ref` to the scripts and tell Codex which trusted revision to use.
The scripts use Python 3.11 or newer and its standard library.
Run the verification suite separately with `python -m pytest -q verification`.
