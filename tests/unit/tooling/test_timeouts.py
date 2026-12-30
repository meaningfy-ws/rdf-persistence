"""An explicit `timeout` mark stands only on a `slow` test, at most 600 s (DEC-9, D-4, D-12)."""

import ast
from pathlib import Path

import pytest

from tests.conftest import TESTS_ROOT_DIR, under_node_modules

pytestmark = pytest.mark.spec(
    "rp-developer-checks", "A test cannot hang the checks", "a timeout mark where none is allowed"
)

MAX_TIMEOUT = 600
# The tests that carry a timeout mark without being `slow` (D-12), each with its reason.
NOT_SLOW_EXCEPTIONS = frozenset(
    {
        # the race's own watchdog, RACE_TIMEOUT, must report a stuck thread before pytest stops it
        (
            "unit/api/test_documents_threads.py",
            "test_threads_framing_at_once_do_not_break_pyld_s_caches",
        ),
        # it traces every allocation, so it runs far slower on a slow runner; `slow` would take it
        # out of the nightly
        (
            "unit/testkit/test_memory.py",
            "test_a_dropped_kit_keeps_no_memory_once_fastapi_caches_are_cleared",
        ),
    }
)


def _timeout_value(node: ast.expr) -> object | None:
    """The seconds of a `pytest.mark.timeout(...)` expression, `False` if it is not one."""
    if not (isinstance(node, ast.Call) and ast.unparse(node.func).endswith("mark.timeout")):
        return False
    args = list(node.args) + [kw.value for kw in node.keywords if kw.arg == "timeout"]
    if args and isinstance(args[0], ast.Constant):
        return args[0].value
    return None


def _is_slow(node: ast.AST) -> bool:
    decorators = getattr(node, "decorator_list", [])
    return any(ast.unparse(d).endswith("mark.slow") for d in decorators)


def timeout_violations(source: str, relative_path: str) -> list[str]:
    """Name each timeout mark of `source` that breaks a rule, `relative_path` being under tests/."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            found += _module_problems(node, relative_path)
        elif isinstance(node, ast.ClassDef):
            if any(_timeout_value(d) is not False for d in node.decorator_list):
                found.append(f"class {node.name}: a timeout mark stands on a test, never a class")
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            found += _function_problems(node, relative_path)
    return found


def tree_timeout_violations(root: Path) -> list[str]:
    """The violations of every ``*.py`` file below ``root``, a ``node_modules`` folder left out."""
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if under_node_modules(path.relative_to(root)):
            continue
        relative = path.relative_to(root).as_posix()
        found += [f"{relative}: {v}" for v in timeout_violations(path.read_text(), relative)]
    return found


def _module_problems(node: ast.Assign, relative_path: str) -> list[str]:
    if not any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets):
        return []
    marks = node.value.elts if isinstance(node.value, ast.List | ast.Tuple) else [node.value]
    if any(_timeout_value(m) is not False for m in marks):
        return [f"module {relative_path}: a timeout mark stands on a test, never the module"]
    return []


def _function_problems(
    node: ast.FunctionDef | ast.AsyncFunctionDef, relative_path: str
) -> list[str]:
    found: list[str] = []
    for decorator in node.decorator_list:
        value = _timeout_value(decorator)
        if value is False:
            continue
        if (relative_path, node.name) in NOT_SLOW_EXCEPTIONS:
            continue
        if not _is_slow(node):
            found.append(f"{node.name}: a timeout mark stands only on a test marked slow")
        elif not isinstance(value, int | float) or value > MAX_TIMEOUT:
            found.append(f"{node.name}: the timeout {value!r} is not a number up to {MAX_TIMEOUT}")
    return found


_SLOW_OK = "@pytest.mark.slow\n@pytest.mark.timeout(90)\ndef test_a():\n    pass\n"


@pytest.mark.parametrize(
    ("relative_path", "source", "expected"),
    [
        ("generator/unit/test_x.py", _SLOW_OK, None),
        ("unit/test_x.py", _SLOW_OK, None),
        (
            "unit/api/test_documents_threads.py",
            "@pytest.mark.timeout(90)\n"
            "def test_threads_framing_at_once_do_not_break_pyld_s_caches():\n    pass\n",
            None,
        ),
        (
            "generator/unit/test_x.py",
            "@pytest.mark.timeout(90)\ndef test_a():\n    pass\n",
            "test_a: a timeout mark stands only on a test marked slow",
        ),
        (
            "generator/unit/test_x.py",
            "@pytest.mark.slow\n@pytest.mark.timeout(601)\ndef test_a():\n    pass\n",
            "test_a: the timeout 601 is not a number up to 600",
        ),
        (
            "generator/unit/test_x.py",
            "@pytest.mark.timeout(90)\nclass TestA:\n    pass\n",
            "class TestA: a timeout mark stands on a test, never a class",
        ),
        (
            "generator/unit/test_x.py",
            "pytestmark = pytest.mark.timeout(90)\n",
            "module generator/unit/test_x.py: a timeout mark stands on a test, never the module",
        ),
        (
            "generator/unit/test_x.py",
            "pytestmark = [pytest.mark.slow, pytest.mark.timeout(90)]\n",
            "module generator/unit/test_x.py: a timeout mark stands on a test, never the module",
        ),
    ],
    ids=[
        "allowed",
        "slow-outside-generator-allowed",
        "named-exception-allowed",
        "not-slow",
        "above-600",
        "class-mark",
        "module-pytestmark-name",
        "module-pytestmark-list",
    ],
)
def test_each_timeout_rule_has_its_case(
    relative_path: str, source: str, expected: str | None
) -> None:
    found = timeout_violations(source, relative_path)
    assert found == ([] if expected is None else [expected]), "the violations are those of the rule"


@pytest.mark.spec(
    "rp-developer-checks",
    "A test cannot hang the checks",
    "a whole-pipeline test on a loaded runner",
    confidence="medium",
)
def test_the_repository_tests_pass_the_timeout_rules() -> None:
    found = tree_timeout_violations(TESTS_ROOT_DIR)
    assert found == [], f"timeout marks that break the rules: {found}"


@pytest.mark.spec("rp-developer-checks", "A test cannot hang the checks", confidence="medium")
@pytest.mark.parametrize(
    ("relative", "expected"),
    [
        ("unit/test_x.py", 1),
        ("fixtures/library/web/node_modules/x.py", 0),
    ],
    ids=["a-test-file-is-read", "node_modules-is-skipped"],
)
def test_the_timeout_walk_skips_node_modules(tmp_path: Path, relative: str, expected: int) -> None:
    """TC-1.4-13: a test-like file under ``node_modules`` is not read."""
    planted = tmp_path / relative
    planted.parent.mkdir(parents=True)
    planted.write_text("@pytest.mark.timeout(90)\ndef test_a():\n    pass\n")

    assert len(tree_timeout_violations(tmp_path)) == expected, f"{relative}: {expected} violations"
