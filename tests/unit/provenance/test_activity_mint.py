"""The mint-site test: a UUID is drawn only where a kind of id is minted, and ``urn:uuid:`` is written once
(split-the-themes D-8, D-12)."""

import ast
from pathlib import Path

import pytest

import rdf_persistence

pytestmark = pytest.mark.spec("rp-messages", "An activity id is minted in one place")

PACKAGE = Path(rdf_persistence.__file__).parent
URN_UUID_HOME = "iris/domain/layout.py"

# Where a UUID may be drawn, by module, with the kind of id it draws.
DRAWS = {
    "provenance/services/activity_ids.py": "activity ids",
    "iris/services/iri_policy.py": "resource ids",
    "iris/domain/layout.py": "blank-node skolem ids",
    "persistence/services/stored_triples.py": "commit markers",
    "persistence/services/transaction.py": "aggregate versions",
}


def _docstrings(tree: ast.AST) -> set[int]:
    """The ``id`` of every docstring node of ``tree``."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def mint_faults(source: str, module: str) -> list[str]:
    """What ``source``, the module at ``module`` (relative to the package), draws or writes that it may not."""
    tree = ast.parse(source)
    skipped = _docstrings(tree)
    faults = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = (
                node.func.attr
                if isinstance(node.func, ast.Attribute)
                else getattr(node.func, "id", "")
            )
            if name == "uuid4" and module not in DRAWS:
                faults.append(f"{module}:{node.lineno} draws a UUID")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in skipped
            and node.value.startswith("urn:uuid:")
            and module != URN_UUID_HOME
        ):
            faults.append(f"{module}:{node.lineno} writes the literal urn:uuid:")
    return faults


def _modules() -> list[Path]:
    return [
        p
        for p in sorted(PACKAGE.rglob("*.py"))
        if "generated" not in p.parts and "testkit" not in p.relative_to(PACKAGE).parts
    ]


def test_the_tree_draws_a_uuid_and_writes_the_prefix_only_where_it_may():
    faults = [
        f
        for path in _modules()
        for f in mint_faults(path.read_text(), path.relative_to(PACKAGE).as_posix())
    ]
    assert not faults, f"a second mint site or prefix literal: {faults}"


def test_every_table_row_names_a_module_that_draws():
    idle = [m for m in DRAWS if "uuid4" not in (PACKAGE / m).read_text()]
    assert not idle, f"table rows whose module draws nothing: {idle}"


@pytest.mark.parametrize(
    ("source", "module", "expected"),
    [
        (
            "import uuid\nx = uuid.uuid4()\n",
            "collaboration/services/discussion.py",
            "discussion.py:2 draws",
        ),
        (
            "from uuid import uuid4\nx = uuid4()\n",
            "collaboration/services/discussion.py",
            "discussion.py:2 draws",
        ),
        (
            "x = 'urn:uuid:' + y\n",
            "persistence/services/stored_triples.py",
            "stored_triples.py:1 writes",
        ),
        ("x = f'urn:uuid:{y}'\n", "provenance/services/provenance.py", "provenance.py:1 writes"),
        ("import uuid\nx = uuid.uuid4()\n", "provenance/services/activity_ids.py", None),
        ("x = 'urn:uuid:'\n", "iris/domain/layout.py", None),
        ('def f():\n    """A ``urn:uuid:`` id."""\n', "iris/services/iris.py", None),
    ],
    ids=["call", "bare call", "literal", "f-string", "allowed draw", "prefix home", "docstring"],
)
def test_the_check_names_module_and_line_of_a_fault_and_only_of_a_fault(source, module, expected):
    faults = mint_faults(source, module)
    if expected is None:
        assert not faults, f"nothing to name: {faults}"
    else:
        assert len(faults) == 1, f"one fault: {faults}"
        assert expected in faults[0], f"names module and line: {faults}"
