"""The session's parts reach the store and the catalogue only through the scope (split-the-session D-9, DEC-6).

The modules are those of the ``session-parts`` contract of ``.importlinter`` but ``session_scope``; the
``Store`` methods are read from the ``Store`` class of ``store.py``; both are never listed by hand. Each
module is read with ``ast`` and fails, naming module and line, on: a ``Store`` method called on a receiver
that is not the name ``scope`` or an attribute ``_scope``; a call of ``SparqlCatalogue(``; an import of the
session module outside ``if TYPE_CHECKING:`` (``make check-architecture`` cannot see the four ignored
type-hint edges of D-7). An emptied contract fails too. The planted cases are strings, so no fixture
module is scanned by lint, type checks or pytest.
"""

import ast
import configparser
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-aggregate-store", "A session reaches its store through one scope")

ROOT = Path(__file__).resolve().parents[3]
SERVICES = ROOT / "rdf_persistence" / "persistence" / "services"
CONTRACT = "importlinter:contract:session-parts"
SESSION_MODULE = "rdf_persistence.persistence.services.session"
SCOPE_MODULE = "rdf_persistence.persistence.services.session_scope"


def session_modules(importlinter_text: str) -> list[str]:
    """The modules the ``session-parts`` layers name, ``|`` or a new line between them, in order."""
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(importlinter_text)
    layers = parser.get(CONTRACT, "layers", fallback="")
    return [
        name.strip() for line in layers.splitlines() for name in line.split("|") if name.strip()
    ]


def store_methods() -> frozenset[str]:
    """The public methods of the ``Store`` class of ``store.py``."""
    tree = ast.parse((SERVICES / "store.py").read_text("utf-8"))
    (store,) = (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "Store")
    return frozenset(
        n.name
        for n in store.body
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and not n.name.startswith("_")
    )


def _is_scope(receiver: ast.expr) -> bool:
    if isinstance(receiver, ast.Name):
        return receiver.id == "scope"
    return isinstance(receiver, ast.Attribute) and receiver.attr == "_scope"


def _type_checking_lines(tree: ast.AST) -> set[int]:
    """Line numbers of every statement inside an ``if TYPE_CHECKING:`` body."""
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and ast.unparse(node.test) in {
            "TYPE_CHECKING",
            "typing.TYPE_CHECKING",
        }:
            for stmt in node.body:
                lines |= {n.lineno for n in ast.walk(stmt) if hasattr(n, "lineno")}
    return lines


def _imports_session(node: ast.AST) -> bool:
    if isinstance(node, ast.Import):
        return any(alias.name == SESSION_MODULE for alias in node.names)
    if isinstance(node, ast.ImportFrom) and node.module and not node.level:
        if node.module == SESSION_MODULE:
            return True
        parent, _, leaf = SESSION_MODULE.rpartition(".")
        return node.module == parent and any(alias.name == leaf for alias in node.names)
    return False


def _is_session(receiver: ast.expr) -> bool:
    """The parts hold the session as ``session`` or ``_session`` by convention; an alias
    (``s = self._session; s._rules``) is not caught."""
    if isinstance(receiver, ast.Name):
        return receiver.id == "session"
    return isinstance(receiver, ast.Attribute) and receiver.attr == "_session"


def _is_private(name: str) -> bool:
    return name.startswith("_") and not name.startswith("__")


def scope_violations(
    source: str, module: str, methods: frozenset[str], private_reads: bool = True
) -> list[str]:
    """``module:line: why`` for each way ``source`` goes round the scope.

    ``private_reads=False`` skips the ``session._x`` check, for the face that owns those attributes.
    """
    tree = ast.parse(source)
    guarded = _type_checking_lines(tree)
    found = []
    for node in ast.walk(tree):
        if (
            private_reads
            and isinstance(node, ast.Attribute)
            and _is_private(node.attr)
            and _is_session(node.value)
        ):
            found.append(f"{module}:{node.lineno}: session.{node.attr} read by a part")
        if isinstance(node, ast.Call):
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and func.attr in methods
                and not _is_scope(func.value)
            ):
                found.append(f"{module}:{node.lineno}: Store.{func.attr} called outside the scope")
            if (isinstance(func, ast.Name) and func.id == "SparqlCatalogue") or (
                isinstance(func, ast.Attribute) and func.attr == "SparqlCatalogue"
            ):
                found.append(f"{module}:{node.lineno}: SparqlCatalogue built outside the scope")
        elif _imports_session(node) and node.lineno not in guarded:  # type: ignore[attr-defined]
            found.append(f"{module}:{node.lineno}: session imported outside TYPE_CHECKING")  # type: ignore[attr-defined]
    return sorted(found)


METHODS = store_methods()


def test_the_store_methods_are_read_from_the_port():
    assert {"query", "update", "export_quads", "drop_dataset"} <= METHODS, "the port's methods"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session reaches its store through one scope",
    "a part calls the store directly",
)
@pytest.mark.spec(
    "rp-package-boundaries",
    "A session's concerns live in their own modules behind one face",
    "a part imports the face",
)
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # TC-2.3a
        ("async def f(self):\n    await self._store.query('d', 'q')\n", ["x:2: Store.query"]),
        ("async def f(store):\n    await store.drop_dataset('n')\n", ["x:2: Store.drop_dataset"]),
        (
            "async def f(self):\n    await self._store.export_quads('d')\n",
            ["x:2: Store.export_quads"],
        ),
        # TC-2.3b
        ("c = SparqlCatalogue(store, db, reg)\n", ["x:1: SparqlCatalogue built"]),
        # TC-2.3c
        ("async def f(self):\n    await self._scope.update('t')\n", []),
        ("async def f(self):\n    await self._scope.query('t')\n", []),
        ("async def f(scope):\n    await scope.rows('t')\n", []),
        # a part reads no private attribute of the session (split-the-session #865)
        ("def f(session):\n    return session._rules.guards\n", ["x:2: session._rules read"]),
        (
            "async def f(self, t):\n    return self._session._scope.rows(t)\n",
            ["x:2: session._scope read"],
        ),
        ("async def f(session, iri):\n    await guards.prepare(session, iri)\n", []),
        # TC-2.3d
        (
            f"from {SESSION_MODULE} import Session\n",
            ["x:1: session imported outside TYPE_CHECKING"],
        ),
        (
            f"from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from {SESSION_MODULE} import Session\n",
            [],
        ),
    ],
    ids=[
        "self._store.query",
        "store.drop_dataset",
        "self._store.export_quads",
        "SparqlCatalogue",
        "self._scope.update",
        "self._scope.query",
        "scope.rows",
        "session._rules.guards",
        "self._session._scope.rows",
        "guards.prepare(session, iri)",
        "module-level import",
        "import under TYPE_CHECKING",
    ],
)
def test_the_planted_cases(source, expected):
    found = scope_violations(source, "x", METHODS)

    assert [f for f in found if any(f.startswith(e) for e in expected)] == found, found
    assert len(found) == len(expected), f"expected {expected}, found {found}"


def test_the_face_skips_only_the_private_read_check():
    """A planted store call in the session module is still caught with ``private_reads=False``."""
    source = "async def f(self):\n    await self._store.query('d', 'q')\n    return self._session._rules\n"

    found = scope_violations(source, "x", METHODS, private_reads=False)

    assert [f[:22] for f in found] == ["x:2: Store.query calle"], found


def test_an_emptied_contract_lists_no_session_module():
    """TC-2.3f"""
    text = f"[{CONTRACT}]\nname = x\ntype = layers\nlayers =\nexhaustive = false\n"

    assert session_modules(text) == [], "no module: the scope test fails on this"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session reaches its store through one scope",
    "a part calls the store through the scope",
)
def test_the_session_parts_never_go_round_the_scope():
    """TC-2.3e: the modules of the real contract, read from ``.importlinter``."""
    modules = [
        m for m in session_modules((ROOT / ".importlinter").read_text("utf-8")) if m != SCOPE_MODULE
    ]

    assert modules, "no session modules: the contract lists none"
    found = []
    for module in modules:
        path = ROOT.joinpath(*module.split(".")).with_suffix(".py")
        # the session module keeps the store, catalogue and import checks; the face owns its attributes
        found += scope_violations(
            path.read_text("utf-8"), module, METHODS, private_reads=module != SESSION_MODULE
        )
    assert found == [], "a session part goes round the scope:\n" + "\n".join(found)
