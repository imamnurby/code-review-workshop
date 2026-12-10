"""Exercise the unmodified skill scripts in a non-waitlist Git repository."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/custom-review"
CONFIG = """[review]
default_base = "fixture-base"
protected_paths = ["tool-settings.toml"]

[context]
source_dirs = ["engine"]
test_dirs = ["specs"]
search_dirs = ["engine", "specs"]
documentation = ["handbook.md"]

[[checks]]
name = "Fixture linter"
command = ["python", "-c", "print('lint diagnostic'); raise SystemExit(7)"]
finding_statuses = [7]

[[checks]]
name = "Fixture test runner"
command = ["python", "-c", "print('test runner passed')"]
"""
ORIGINAL = """def compute(value):
    return value

async def ready():
    return False

def retired():
    return None

class Widget:
    def render(self):
        return "old"

class Other:
    def render(self):
        return "other"
"""
UPDATED = """def compute(value):
    return value + 1

async def ready():
    return True

class Widget:
    def render(self):
        return "new"

class Other:
    def render(self):
        return "other"

def added():
    return compute(2)
"""


Checkout = tuple[Path, Path]


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()


def write(root: Path, path: str, content: str) -> None:
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8")


def checkpoint(root: Path, message: str) -> None:
    git(root, "add", ".")
    git(
        root,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        message,
    )


@pytest.fixture
def checkout(tmp_path: Path) -> Checkout:
    root = tmp_path / "repository"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    skill = root / ".agents/skills/custom-review"
    shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
    write(skill, "review-config.toml", CONFIG)
    write(skill, "references/review-guidelines.md", "Preserve integer results.\n")
    write(root, "handbook.md", "Inputs and outputs are integers.\n")
    write(root, "tool-settings.toml", "strict = true\n")
    write(root, ".gitignore", ".review-demo/\n__pycache__/\n")
    write(root, "engine/core.py", ORIGINAL)
    write(root, "engine/old.py", "def old_file():\n    return 1\n")
    write(root, "vendored/ignored.py", "this is not valid Python }\n")
    write(
        root,
        "specs/test_core.py",
        """from engine.core import Widget, compute

def test_compute():
    assert compute(1) == 2

class TestWidget:
    async def test_render(self):
        render = Widget().render
        assert render() == "new"
""",
    )
    checkpoint(root, "Trusted fixture policy and original application")
    git(root, "tag", "fixture-base")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    write(root, "engine/core.py", UPDATED)
    (root / "engine/old.py").unlink()
    write(root, "engine/new.py", "def unique():\n    return 5\n")
    checkpoint(root, "Fixture review target")
    return root, skill


def run(checkout: Checkout, script: str, *args: str, status: int = 0) -> str:
    root, skill = checkout
    result = subprocess.run(
        [sys.executable, str(skill / "scripts" / script), *args],
        cwd=root,
        capture_output=True,
        text=True,
    )
    assert result.returncode == status, result.stdout + result.stderr
    return result.stdout + result.stderr


def test_changes_use_qualified_names_and_baseline_locations(checkout: Checkout) -> None:
    output = run(
        checkout, "code-context.py", "changed-functions", "--base", "fixture-base"
    )
    assert "modified\tengine/core.py:1:1\tcompute\tcompute" in output
    assert "modified\tengine/core.py:4:1\tready\tready" in output
    assert "modified\tengine/core.py:8:5\trender\tWidget.render" in output
    assert "added\tengine/core.py:15:1\tadded\tadded" in output
    assert "deleted\tengine/core.py:7:1\tretired\tretired" in output
    assert "added\tengine/new.py:1:1\tunique\tunique" in output
    assert "deleted\tengine/old.py:1:1\told_file\told_file" in output
    assert "Other.render" not in output
    assert output == run(checkout, "code-context.py", "changed-functions")


def test_potential_calls_include_enclosing_function_and_source(
    checkout: Checkout,
) -> None:
    output = run(checkout, "code-context.py", "find-callers", "compute")
    assert "engine/core.py:16:12\tadded\treturn compute(2)" in output
    assert "specs/test_core.py:4:12\ttest_compute\tassert compute(1) == 2" in output
    assert "Potential call sites" in output


def test_ambiguous_and_qualified_definitions(checkout: Checkout) -> None:
    output = run(checkout, "code-context.py", "find-definition", "render")
    assert "Widget.render" in output and "Other.render" in output
    output = run(checkout, "code-context.py", "find-definition", "Widget.render")
    assert "Widget.render" in output and "Other.render" not in output
    assert "\tclass\tWidget" in run(
        checkout, "code-context.py", "find-definition", "Widget"
    )


def test_related_tests_include_references_that_are_not_calls(
    checkout: Checkout,
) -> None:
    output = run(checkout, "code-context.py", "find-related-tests", "render")
    assert "TestWidget.test_render" in output
    assert "render = Widget().render" in output
    assert "test_compute" not in output


@pytest.mark.parametrize(
    "operation", ["find-callers", "find-definition", "find-related-tests"]
)
def test_empty_results_have_success_status(checkout: Checkout, operation: str) -> None:
    assert "(none)" in run(checkout, "code-context.py", operation, "unknown")


def test_preparation_runs_required_checks_but_leaves_callers_for_the_agent(
    checkout: Checkout,
) -> None:
    root, _ = checkout
    output = run(checkout, "prepare-review.py", status=1)
    saved = (root / ".review-demo/preparation.txt").read_text()
    assert saved in output
    assert f"Base: {git(root, 'rev-parse', 'fixture-base')}" in saved
    assert f"HEAD: {git(root, 'rev-parse', 'HEAD')}" in saved
    assert "Project documentation: handbook.md" in saved
    assert "Widget.render" in saved
    assert (
        "Potential call sites" not in saved and "Candidate related tests" not in saved
    )
    assert "lint diagnostic" in saved and "[exit 7] reported diagnostics" in saved
    assert "test runner passed" in saved and "Preparation exit: 1" in saved


def test_missing_or_invalid_trusted_policy_stops_before_checks(
    checkout: Checkout,
) -> None:
    root, skill = checkout
    missing_ref = git(root, "rev-parse", "HEAD")
    git(root, "rm", str(skill.relative_to(root) / "review-config.toml"))
    checkpoint(root, "Missing policy")
    output = run(checkout, "prepare-review.py", "--trusted-ref", "HEAD", status=2)
    assert "Cannot load trusted configuration" in output
    git(root, "checkout", "--detach", missing_ref)
    write(skill, "review-config.toml", CONFIG.replace('["engine"]', '["../escape"]'))
    checkpoint(root, "Invalid policy")
    output = run(checkout, "prepare-review.py", "--trusted-ref", "HEAD", status=2)
    assert "Unsafe repository-relative path" in output
    assert not (root / ".review-demo/preparation.txt").exists()


def test_untrusted_committed_policy_and_dirty_policy_are_rejected(
    checkout: Checkout,
) -> None:
    root, skill = checkout
    write(
        skill,
        "review-config.toml",
        CONFIG.replace("lint diagnostic", "untrusted command"),
    )
    assert "committed" in run(checkout, "prepare-review.py", status=2)
    checkpoint(root, "Unreviewed policy change")
    out = run(checkout, "prepare-review.py", status=2)
    assert "differs from the trusted revision" in out
    assert "untrusted command" not in out


def test_missing_tools_execution_failures_and_extra_checks(checkout: Checkout) -> None:
    root, skill = checkout
    write(
        skill,
        "review-config.toml",
        CONFIG
        + """
[[checks]]
name = "Unavailable module"
command = ["python", "-m", "unavailable_cs3227_fixture_module"]
finding_statuses = [1]

[[checks]]
name = "Unavailable executable"
command = ["unavailable-cs3227-fixture-executable"]

[[checks]]
name = "Execution failure"
command = ["python", "-c", "raise SystemExit(3)"]
finding_statuses = [1]

[[checks]]
name = "Extra analysis"
command = ["python", "-c", "print('extra check ran')"]
""",
    )
    checkpoint(root, "Approve a different set of checks")
    output = run(checkout, "prepare-review.py", "--trusted-ref", "HEAD", status=2)
    assert (
        "Python module 'unavailable_cs3227_fixture_module' is not available" in output
    )
    assert (
        "Unavailable executable\n$ unavailable-cs3227-fixture-executable\n[not run]"
        in output
    )
    assert "[exit 3] execution failed" in output
    assert "\nextra check ran\n[exit 0] passed" in output
    assert "Preparation exit: 2" in output


def test_parse_failure_is_reported_and_checks_still_run(checkout: Checkout) -> None:
    root, _ = checkout
    write(root, "engine/new.py", "def invalid(\n")
    checkpoint(root, "Invalid changed Python file")
    output = run(checkout, "prepare-review.py", status=2)
    assert "Cannot parse engine/new.py" in output
    assert "test runner passed" in output
    assert "Preparation exit: 2" in output


def test_uncommitted_source_cannot_produce_a_report_for_head(
    checkout: Checkout,
) -> None:
    root, _ = checkout
    write(root, "engine/new.py", "def dirty():\n    return 1\n")
    assert "committed source" in run(checkout, "prepare-review.py", status=2)
    assert not (root / ".review-demo/preparation.txt").exists()


@pytest.mark.parametrize("path", ["tool-settings.toml", "engine/AGENTS.md"])
def test_target_cannot_override_tool_configuration_or_rules(
    checkout: Checkout, path: str
) -> None:
    root, _ = checkout
    write(root, path, "unapproved policy change\n")
    checkpoint(root, "Attempt to override review policy")
    output = run(checkout, "prepare-review.py", status=2)
    assert path in output
    assert "Fixture linter" not in output
    assert not (root / ".review-demo/preparation.txt").exists()
