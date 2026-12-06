"""Only the ledger writes its own fields (split-the-session #866, L45-W2).

Each session part but ``commit_state`` is read with ``ast`` and fails, naming module and line, on a write
to a field of a ``Ledger``: an assignment, an augmented, annotated, tuple or subscript assignment, a ``del``,
or a mutating call (``add``, ``append``, ``pop``, ``update``, ``setdefault`` and the like) on an attribute
of the receiver. Reading a field stays allowed. The rule's limit: the receiver must be named ``ledger`` or
``_ledger``; an alias of it is not followed. ``GuardContext.read_cache`` is the ledger's own dict, shared
with the write guards on purpose (``guard_port.py``), so the rule cannot see their writes to it. The
planted cases are strings, so no fixture module is scanned by lint, type checks or pytest.
"""

import ast

import pytest

from tests.unit.package.session_scope_helpers import (
    ROOT,
    SCOPE_MODULE,
    SESSION_MODULE,
    session_modules,
)

pytestmark = pytest.mark.spec("rp-aggregate-store", "A session reaches its store through one scope")

LEDGER_MODULE = "rdf_persistence.persistence.services.commit_state"
MUTATORS = frozenset(
    {
        "add",
        "append",
        "clear",
        "difference_update",
        "discard",
        "extend",
        "insert",
        "pop",
        "popitem",
        "remove",
        "reverse",
        "setdefault",
        "sort",
        "update",
    }
)


def _is_ledger(receiver: ast.expr) -> bool:
    if isinstance(receiver, ast.Name):
        return receiver.id == "ledger"
    return isinstance(receiver, ast.Attribute) and receiver.attr == "_ledger"


def _is_ledger_field(node: ast.expr) -> bool:
    """``ledger.field``, or ``ledger.field[key]``, or either inside a tuple, list or star target."""
    if isinstance(node, ast.Tuple | ast.List):
        return any(_is_ledger_field(element) for element in node.elts)
    if isinstance(node, ast.Starred):
        return _is_ledger_field(node.value)
    if isinstance(node, ast.Subscript):
        node = node.value
    return isinstance(node, ast.Attribute) and _is_ledger(node.value)


def ledger_violations(source: str, module: str) -> list[str]:
    """``module:line: why`` for each write to a field of a ledger that is not its own method."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Delete) and any(_is_ledger_field(t) for t in node.targets):
            found.append(f"{module}:{node.lineno}: ledger field deleted outside the ledger")
        targets = (
            node.targets
            if isinstance(node, ast.Assign)
            else [node.target]
            if isinstance(node, ast.AugAssign | ast.AnnAssign)
            else []
        )
        if any(_is_ledger_field(target) for target in targets):
            found.append(f"{module}:{node.lineno}: ledger field written outside the ledger")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in MUTATORS
            and isinstance(node.func.value, ast.Attribute)
            and _is_ledger(node.func.value.value)
        ):
            found.append(f"{module}:{node.lineno}: ledger field changed outside the ledger")
    return sorted(found)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("ledger.ended = True\n", ["x:1: ledger field written"]),
        ("self._ledger.guards += x\n", ["x:1: ledger field written"]),
        ("ledger.collected[k] = v\n", ["x:1: ledger field written"]),
        ("ledger.read_cache.pop(k, None)\n", ["x:1: ledger field changed"]),
        ("self._ledger.guards.append(g)\n", ["x:1: ledger field changed"]),
        ("ledger.removed.add(k)\n", ["x:1: ledger field changed"]),
        ("del ledger.ended\n", ["x:1: ledger field deleted"]),
        ("del ledger.collected[k]\n", ["x:1: ledger field deleted"]),
        ("a, ledger.ended = 1, True\n", ["x:1: ledger field written"]),
        ("ledger.allowed.setdefault(k, v)\n", ["x:1: ledger field changed"]),
        ("ledger.guards.discard(g)\n", ["x:1: ledger field changed"]),
        ("ledger.guards.insert(0, g)\n", ["x:1: ledger field changed"]),
        ("ledger.guards.sort()\n", ["x:1: ledger field changed"]),
        ("ledger.guards.reverse()\n", ["x:1: ledger field changed"]),
        ("ledger.collected.popitem()\n", ["x:1: ledger field changed"]),
        ("ledger.guards.difference_update(g)\n", ["x:1: ledger field changed"]),
        ("ledger.collected.update(c)\n", ["x:1: ledger field changed"]),
        ("n = len(ledger.guards)\nledger.end()\nledger.extend_guards(t)\n", []),
        ("x = ledger.roots\nfor g in self._ledger.guards:\n    pass\n", []),
        ("other.ended = True\nother.items.pop(k)\ndel other.items\n", []),
    ],
    ids=[
        "assignment",
        "augmented",
        "subscript",
        "pop",
        "append",
        "add",
        "del field",
        "del item",
        "tuple target",
        "setdefault",
        "discard",
        "insert",
        "sort",
        "reverse",
        "popitem",
        "difference_update",
        "update",
        "methods and reads",
        "reads in expressions",
        "another receiver",
    ],
)
def test_the_planted_ledger_writes(source, expected):
    found = ledger_violations(source, "x")

    assert [f for f in found if any(f.startswith(e) for e in expected)] == found, found
    assert len(found) == len(expected), f"expected {expected}, found {found}"


def test_only_the_ledger_writes_its_fields():
    """The session parts but ``commit_state`` keep and change a ledger through its methods."""
    modules = [
        m
        for m in session_modules((ROOT / ".importlinter").read_text("utf-8"))
        if m not in {SCOPE_MODULE, SESSION_MODULE, LEDGER_MODULE}
    ]

    assert modules, "no session modules: the contract lists none"
    found = []
    for module in modules:
        path = ROOT.joinpath(*module.split(".")).with_suffix(".py")
        found += ledger_violations(path.read_text("utf-8"), module)
    assert found == [], "a part writes a ledger field itself:\n" + "\n".join(found)
