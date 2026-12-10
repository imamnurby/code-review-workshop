"""Run every mandatory check, using the exit-code policy for each tool."""

import argparse
import shlex
import subprocess
import sys
from importlib.util import find_spec

from review_config import Check, Policy, ReviewError, add_trusted_ref, load_policy


def run_check(policy: Policy, check: Check) -> int:
    args = check.command
    print(f"\n{check.name}\n$ {shlex.join(args)}", flush=True)
    if args[0] == "python":
        args = [sys.executable, *args[1:]]
        if len(args) >= 3 and args[1] == "-m":
            try:
                available = find_spec(args[2]) is not None
            except (ImportError, ValueError):
                available = False
            if not available:
                print(f"[not run] Python module {args[2]!r} is not available.")
                return 2
    try:
        status = subprocess.run(
            args, cwd=policy.root, stderr=subprocess.STDOUT
        ).returncode
    except OSError as exc:
        print(f"[not run] {exc}")
        return 2

    if status == 0:
        print("[exit 0] passed")
        return 0
    if status in check.finding_statuses:
        print(f"[exit {status}] reported diagnostics or test failures")
        return 1
    print(f"[exit {status}] execution failed; inspect output")
    return 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_trusted_ref(parser)
    args = parser.parse_args()
    try:
        policy = load_policy(args.trusted_ref)
        statuses = [run_check(policy, check) for check in policy.checks]
        policy.verify_target()
    except ReviewError as exc:
        print(f"Check setup error: {exc}", file=sys.stderr)
        return 2
    return max(statuses)


if __name__ == "__main__":
    sys.exit(main())
