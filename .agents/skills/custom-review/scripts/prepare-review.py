"""Collect changed program elements and run the required review checks."""

import argparse
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import IO

from review_config import Policy, ReviewError, add_trusted_ref, commit, load_policy


def run_stage(policy: Policy, script: str, arguments: list[str], report: IO[str]) -> int:
    command = [sys.executable, str(Path(__file__).with_name(script)), *arguments]
    report.flush()
    try:
        return subprocess.run(
            command, cwd=policy.root, stdout=report, stderr=subprocess.STDOUT
        ).returncode
    except OSError as exc:
        print(f"Cannot run {script}: {exc}", file=report)
        return 2


def prepare(policy: Policy, base: str) -> int:
    directory = policy.root / ".review-demo"
    if directory.is_symlink():
        raise ReviewError("The report directory must be local to the review checkout.")
    directory.mkdir(exist_ok=True)
    output = directory / "preparation.txt"
    staged = None
    try:
        with NamedTemporaryFile(
            mode="w+", encoding="utf-8", dir=directory, delete=False
        ) as report:
            staged = Path(report.name)
            print(
                f"Base: {base}\nHEAD: {policy.head}\nTrusted policy: {policy.trusted}",
                file=report,
            )
            print("\nReview scope: " + ", ".join(policy.changed_dirs), file=report)
            print(
                "Project documentation: " + ", ".join(policy.documentation), file=report
            )
            print("\nProgrammatic context", file=report)
            context_status = run_stage(
                policy,
                "code-context.py",
                ["changed-functions", "--base", base, "--trusted-ref", policy.trusted],
                report.file,
            )
            print(f"\nContext exit: {context_status}\n\nRequired checks", file=report)
            checks_status = run_stage(
                policy,
                "run-checks.py",
                ["--trusted-ref", policy.trusted],
                report.file,
            )
            print(f"\nChecks exit: {checks_status}", file=report)
            status = (
                checks_status if context_status == 0 and checks_status in (0, 1) else 2
            )
            try:
                policy.verify_target()
            except ReviewError as exc:
                print(f"Preparation error: {exc}", file=report)
                status = 2
            print(f"Preparation exit: {status}", file=report)
        staged.replace(output)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)

    print(output.read_text(encoding="utf-8", errors="replace"), end="")
    print("Saved context and raw diagnostics to .review-demo/preparation.txt.")
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="Git baseline (default: project policy)")
    add_trusted_ref(parser)
    args = parser.parse_args()
    try:
        policy = load_policy(args.trusted_ref)
        return prepare(policy, commit(policy.root, args.base or policy.default_base))
    except (ReviewError, OSError) as exc:
        print(f"Preparation error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
