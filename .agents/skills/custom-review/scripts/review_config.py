"""Load review policy from a trusted Git revision and validate its inputs."""

import argparse
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


class ReviewError(Exception):
    """A review could not be run against the requested inputs."""


def git(root: Path, *args: str) -> bytes:
    """Run Git without treating configured file names as patterns."""
    try:
        return subprocess.run(
            ["git", "--literal-pathspecs", *args],
            cwd=root,
            check=True,
            capture_output=True,
        ).stdout
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.decode(errors="replace").strip()
        raise ReviewError(message or f"Git {args[0]} failed") from exc
    except OSError as exc:
        raise ReviewError(f"Could not run Git: {exc}") from exc


def git_paths(data: bytes) -> list[str]:
    if not data:
        return []
    return data.decode(errors="surrogateescape").rstrip("\0").split("\0")


def commit(root: Path, revision: str) -> str:
    try:
        return (
            git(
                root,
                "rev-parse",
                "--verify",
                "--end-of-options",
                f"{revision}^{{commit}}",
            )
            .decode()
            .strip()
        )
    except ReviewError as exc:
        raise ReviewError(
            f"Cannot resolve Git revision {revision!r}. Check your clone and fetch it if needed."
        ) from exc


@dataclass(frozen=True)
class Check:
    name: str
    command: list[str]
    finding_statuses: list[int]


@dataclass(frozen=True)
class Policy:
    root: Path
    trusted: str
    head: str
    default_base: str
    source_dirs: list[str]
    test_dirs: list[str]
    search_dirs: list[str]
    documentation: list[str]
    checks: list[Check]
    protected: list[str]

    @property
    def changed_dirs(self) -> list[str]:
        return sorted(set(self.source_dirs + self.test_dirs))

    def verify_target(self) -> None:
        if commit(self.root, "HEAD") != self.head:
            raise ReviewError(
                "HEAD changed during preparation. Rerun for the intended checkout."
            )
        scope = sorted(
            set(
                self.changed_dirs
                + self.search_dirs
                + self.documentation
                + self.protected
            )
        )
        if git(
            self.root,
            "status",
            "--porcelain",
            "-z",
            "--untracked-files=all",
            "--",
            *scope,
        ):
            raise ReviewError(
                "Review requires committed source, tests, context, and policy files."
            )


def section(data: dict[str, object], name: str) -> dict[str, object]:
    value = data.get(name)
    if not isinstance(value, dict):
        raise ReviewError(f"Missing or invalid [{name}] table in review-config.toml.")
    return value


def paths(data: dict[str, object], key: str, *, allow_empty: bool = False) -> list[str]:
    value = data.get(key, [] if allow_empty else None)
    if not isinstance(value, list) or (not value and not allow_empty):
        raise ReviewError(f"{key} must be a list of repository-relative paths.")
    for entry in value:
        if not isinstance(entry, str) or not entry or "\0" in entry:
            raise ReviewError(f"{key} must contain nonempty path strings.")
        path = PurePosixPath(entry)
        if path.is_absolute() or ".." in path.parts or ".git" in path.parts:
            raise ReviewError(f"Unsafe repository-relative path in {key}: {entry!r}.")
    return value


def load_checks(data: dict[str, object]) -> list[Check]:
    items = data.get("checks")
    if not isinstance(items, list) or not items:
        raise ReviewError("Configure at least one [[checks]] entry.")
    checks = []
    names = set()
    for item in items:
        if not isinstance(item, dict):
            raise ReviewError("Each [[checks]] entry must be a table.")
        name = item.get("name")
        command = item.get("command")
        statuses = item.get("finding_statuses", [])
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ReviewError("Check names must be nonempty and unique.")
        if (
            not isinstance(command, list)
            or not command
            or not all(isinstance(word, str) and "\0" not in word for word in command)
            or not command[0]
        ):
            raise ReviewError(f"{name}: command must be a nonempty argument list.")
        if not isinstance(statuses, list) or not all(
            type(code) is int and 1 <= code <= 255 for code in statuses
        ):
            raise ReviewError(
                f"{name}: finding_statuses must contain positive exit codes."
            )
        names.add(name)
        checks.append(Check(name, command, statuses))
    return checks


def load_policy(trusted_ref: str) -> Policy:
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip())
    skill_dir = Path(__file__).resolve().parents[1]
    try:
        skill = skill_dir.relative_to(root).as_posix()
    except ValueError as exc:
        raise ReviewError(
            "Run the repository's trusted skill from its own checkout."
        ) from exc

    trusted = commit(root, trusted_ref)
    head = commit(root, "HEAD")
    config = f"{skill}/review-config.toml"
    try:
        data = tomllib.loads(git(root, "show", f"{trusted}:{config}").decode())
    except (ReviewError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ReviewError(
            f"Cannot load trusted configuration {config} from {trusted_ref}: {exc}"
        ) from exc

    review = section(data, "review")
    context = section(data, "context")
    baseline = review.get("default_base")
    if not isinstance(baseline, str) or not baseline.strip():
        raise ReviewError("review.default_base must be a nonempty Git revision.")

    protected = [skill, *paths(review, "protected_paths", allow_empty=True)]
    protected.extend(["AGENTS.md", "AGENTS.override.md"])
    changed = git_paths(git(root, "diff", "--name-only", "-z", trusted, head))
    nested_policy = [
        p
        for p in changed
        if PurePosixPath(p).name in {"AGENTS.md", "AGENTS.override.md"}
    ]
    changed_policy = git_paths(
        git(root, "diff", "--name-only", "-z", trusted, head, "--", *protected)
    )
    conflicts = sorted(set(nested_policy + changed_policy))
    if conflicts:
        raise ReviewError(
            "Review policy differs from the trusted revision: " + ", ".join(conflicts)
        )

    policy = Policy(
        root,
        trusted,
        head,
        baseline,
        paths(context, "source_dirs"),
        paths(context, "test_dirs", allow_empty=True),
        paths(context, "search_dirs"),
        paths(context, "documentation", allow_empty=True),
        load_checks(data),
        protected,
    )
    for folder in set(policy.source_dirs + policy.test_dirs + policy.search_dirs):
        path = root / folder
        if not path.resolve().is_relative_to(root):
            raise ReviewError(f"Configured directory is outside the checkout: {folder}")
        if not path.is_dir():
            try:
                kind = git(root, "cat-file", "-t", f"{trusted}:{folder}").strip()
            except ReviewError:
                kind = b""
            if path.exists() or kind != b"tree":
                raise ReviewError(
                    f"Configured directory is missing or is not a directory: {folder}"
                )
    for doc in policy.documentation:
        path = root / doc
        if not path.is_file() or not path.resolve().is_relative_to(root):
            raise ReviewError(
                f"Configured documentation is missing or outside the checkout: {doc}"
            )
    policy.verify_target()
    return policy


def add_trusted_ref(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--trusted-ref",
        default="origin/main",
        help="reviewed project revision containing the skill and tool policy (default: origin/main)",
    )
