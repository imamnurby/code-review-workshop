"""Inspect Python definitions and references in a committed review checkout."""

import argparse
import ast
import sys
from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from tokenize import detect_encoding

from review_config import (
    Policy,
    ReviewError,
    add_trusted_ref,
    commit,
    git,
    git_paths,
    load_policy,
)

Function = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass(frozen=True)
class Definition:
    name: str
    node: Function | ast.ClassDef


class Index(ast.NodeVisitor):
    """Record lexical names and calls without trying to resolve symbols."""

    def __init__(self, tree: ast.AST) -> None:
        self.definitions: list[Definition] = []
        self.calls: list[tuple[ast.Call, str]] = []
        self.scope: list[str] = []
        self.functions: list[str] = []
        self.visit(tree)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.visit_definition(node)

    def visit_FunctionDef(self, node: Function) -> None:
        self.functions.append(".".join([*self.scope, node.name]))
        self.visit_definition(node)
        self.functions.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_definition(self, node: Function | ast.ClassDef) -> None:
        self.scope.append(node.name)
        self.definitions.append(Definition(".".join(self.scope), node))
        self.generic_visit(node)
        self.scope.pop()

    def visit_Call(self, node: ast.Call) -> None:
        self.calls.append((node, self.functions[-1] if self.functions else "<module>"))
        self.generic_visit(node)


def python_files(root: Path, revision: str, dirs: list[str]) -> list[str]:
    if not dirs:
        return []
    paths = []
    for entry in git_paths(git(root, "ls-tree", "-rz", revision, "--", *dirs)):
        meta, path = entry.split("\t", 1)
        if path.endswith(".py"):
            if not meta.startswith("100"):
                raise ReviewError(
                    f"Expected a regular Python file at {revision}:{path}."
                )
            paths.append(path)
    return sorted(paths)


def read_python(root: Path, revision: str, path: str) -> tuple[Index, list[str]]:
    data = git(root, "show", f"{revision}:{path}")
    try:
        encoding, _ = detect_encoding(BytesIO(data).readline)
        source = data.decode(encoding)
        return Index(ast.parse(source, filename=path)), source.splitlines()
    except (SyntaxError, UnicodeError, LookupError, ValueError) as exc:
        raise ReviewError(f"Cannot parse {path} at {revision[:12]}: {exc}") from exc


def function_versions(index: Index | None) -> dict[tuple[str, int], Function]:
    occurrences: dict[str, int] = defaultdict(int)
    versions = {}
    for definition in index.definitions if index else []:
        if isinstance(definition.node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            occurrences[definition.name] += 1
            versions[definition.name, occurrences[definition.name]] = definition.node
    return versions


def location(path: str, node: ast.stmt | ast.expr) -> str:
    return f"{path}:{node.lineno}:{node.col_offset + 1}"


def changed_functions(policy: Policy, base: str) -> None:
    old_files = set(python_files(policy.root, base, policy.changed_dirs))
    new_files = set(python_files(policy.root, policy.head, policy.changed_dirs))
    changes = git_paths(
        git(
            policy.root,
            "diff",
            "--name-only",
            "--no-renames",
            "-z",
            base,
            policy.head,
            "--",
            *policy.changed_dirs,
        )
    )
    paths = sorted(set(changes) & (old_files | new_files))
    print("Changed Python files")
    for path in paths:
        if path not in old_files:
            status = "added"
        elif path not in new_files:
            status = "deleted"
        else:
            status = "modified"
        print(f"  {status}\t{path}")
    if not paths:
        print("  (none)")

    print("\nChanged functions and methods")
    count = 0
    for path in paths:
        before = function_versions(
            read_python(policy.root, base, path)[0] if path in old_files else None
        )
        after = function_versions(
            read_python(policy.root, policy.head, path)[0]
            if path in new_files
            else None
        )
        for key in sorted(before.keys() | after.keys()):
            old, new = before.get(key), after.get(key)
            if old is None:
                status = "added"
            elif new is None:
                status = "deleted"
            elif ast.dump(old) != ast.dump(new):
                status = "modified"
            else:
                continue
            node = new if new is not None else old
            assert node is not None
            print(f"  {status}\t{location(path, node)}\t{node.name}\t{key[0]}")
            count += 1
    if not count:
        print("  (none)")


def dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        owner = dotted_name(node.value)
        return f"{owner}.{node.attr}" if owner else node.attr
    return ""


def matches(name: str, query: str) -> bool:
    return name == query or name.endswith("." + query)


def by_position(node: ast.stmt | ast.expr) -> tuple[int, int]:
    return node.lineno, node.col_offset


def search(policy: Policy, operation: str, query: str) -> None:
    heading, dirs = {
        "find-callers": ("Potential call sites", policy.search_dirs),
        "find-definition": ("Matching definitions", policy.search_dirs),
        "find-related-tests": ("Candidate related tests", policy.test_dirs),
    }[operation]
    print(f"{heading} for {query}")
    count = 0
    for path in python_files(policy.root, policy.head, dirs):
        index, lines = read_python(policy.root, policy.head, path)
        if operation == "find-callers":
            for call, owner in sorted(
                index.calls, key=lambda pair: by_position(pair[0])
            ):
                if matches(dotted_name(call.func), query):
                    print(
                        f"  {location(path, call)}\t{owner}\t{lines[call.lineno - 1].strip()}"
                    )
                    count += 1
            continue
        for definition in index.definitions:
            node = definition.node
            if operation == "find-definition" and matches(definition.name, query):
                kind = "class" if isinstance(node, ast.ClassDef) else "function/method"
                print(f"  {location(path, node)}\t{kind}\t{definition.name}")
                count += 1
            elif (
                operation == "find-related-tests"
                and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name.startswith("test_")
            ):
                refs = matching_references(node, query)
                if refs:
                    print(f"  {location(path, node)}\t{definition.name}")
                    for lineno in refs:
                        print(f"    {path}:{lineno}\t{lines[lineno - 1].strip()}")
                    count += 1
    if not count:
        print("  (none)")
    if operation == "find-callers":
        print(
            "Name matches may miss aliases and dynamic dispatch or include unrelated symbols."
        )
    elif operation == "find-related-tests":
        print("A reference is a lead. Read the test and check what it exercises.")


def matching_references(node: Function, query: str) -> list[int]:
    return sorted(
        {
            ref.lineno
            for ref in ast.walk(node)
            if isinstance(ref, (ast.Name, ast.Attribute))
            and isinstance(ref.ctx, ast.Load)
            and matches(dotted_name(ref), query)
        }
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    changed = commands.add_parser(
        "changed-functions",
        help="compare changed Python files and functions with a base",
    )
    changed.add_argument("--base", help="Git baseline (default: project policy)")
    add_trusted_ref(changed)
    for name, description in [
        ("find-callers", "find syntactically matching call sites"),
        ("find-definition", "find all matching function, method, or class definitions"),
        ("find-related-tests", "find test functions containing matching references"),
    ]:
        command = commands.add_parser(name, help=description)
        command.add_argument("symbol", help="plain or dotted symbol name")
        add_trusted_ref(command)

    args = parser.parse_args()
    try:
        policy = load_policy(args.trusted_ref)
        if args.operation == "changed-functions":
            changed_functions(
                policy, commit(policy.root, args.base or policy.default_base)
            )
        else:
            if not all(part.isidentifier() for part in args.symbol.split(".")):
                raise ReviewError(
                    "Use a Python identifier or dotted name as the search symbol."
                )
            search(policy, args.operation, args.symbol)
    except ReviewError as exc:
        print(f"Context error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
