"""List changed top-level functions and matching call sites in the demo."""

import argparse
import ast
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def functions(source: str) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    return {
        node.name: node
        for node in ast.parse(source).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Git reference to compare against the working tree")
    base = git("rev-parse", "--verify", parser.parse_args().base + "^{commit}").strip()
    previous_paths = set(git("ls-tree", "-r", "--name-only", base, "--", "waitlist").splitlines())
    changed_paths = git(
        "diff", "--name-only", "--diff-filter=AM", base, "--", "waitlist"
    ).splitlines()

    names = set()
    print("Changed top-level functions")
    for path in sorted(changed_paths):
        if not path.endswith(".py"):
            continue
        old = functions(git("show", f"{base}:{path}")) if path in previous_paths else {}
        for name, node in functions((ROOT / path).read_text(encoding="utf-8")).items():
            if name not in old or ast.dump(node) != ast.dump(old[name]):
                names.add(name)
                print(f"  {path}:{node.lineno}: {name}")
    if not names:
        print("  None in the waitlist package")

    print("\nMatching call sites (source name matches)")
    paths = git("ls-files", "--", "waitlist", "tests").splitlines()
    for path in sorted(paths):
        if not path.endswith(".py") or not (ROOT / path).is_file():
            continue
        source = (ROOT / path).read_text(encoding="utf-8")
        lines = source.splitlines()
        calls = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call)]
        for call in sorted(calls, key=lambda node: (node.lineno, node.col_offset)):
            callee = call.func
            name = callee.id if isinstance(callee, ast.Name) else (
                callee.attr if isinstance(callee, ast.Attribute) else None
            )
            if name in names:
                print(f"  {path}:{call.lineno}: {lines[call.lineno - 1].strip()}")
    print("\nRead the requirement in docs/contract.md.")
    print("This search can miss aliases and dynamic dispatch, and can match unrelated names.")


if __name__ == "__main__":
    main()
