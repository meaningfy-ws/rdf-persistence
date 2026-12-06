"""A route module opens sessions only through ``kit.collaboration(...)`` (split-the-api-kit D-4, DEC-9).

The modules are the ``source_modules`` of the ``toolkit-route-modules`` contract of ``.importlinter``,
read from it, never listed by hand. Each is read with ``ast`` and fails, naming module and line, on a call
of ``session(`` on a kit (``kit.session(``, ``self.kit.session(``, ``self._kit.session(``) or of
``tenant_session(``: B5's point is ``kit.collaboration(...)``. ``make check-architecture`` holds the
imports; it cannot see a call. The planted cases are strings, so no fixture module is scanned by lint,
type checks or pytest.
"""

import ast
import configparser
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-package-boundaries",
    "The API kit's concerns live in their own modules behind their faces",
    "a route module reaches a library service",
)

ROOT = Path(__file__).resolve().parents[3]
ROUTE_MODULES = "importlinter:contract:toolkit-route-modules"


def route_modules(importlinter_text: str) -> list[str]:
    """The ``source_modules`` of ``toolkit-route-modules``; none when the contract is absent."""
    parser = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=None)
    parser.read_string(importlinter_text)
    if not parser.has_section(ROUTE_MODULES):
        return []
    lines = parser[ROUTE_MODULES].get("source_modules", "").splitlines()
    return [line.strip() for line in lines if line.strip()]


def _is_kit(receiver: ast.expr) -> bool:
    """``kit``, ``self.kit``, ``self._kit``: what a route module holds the kit as."""
    if isinstance(receiver, ast.Name):
        return receiver.id == "kit"
    return isinstance(receiver, ast.Attribute) and receiver.attr in {"kit", "_kit"}


def session_calls(source: str, module: str) -> list[str]:
    """``module:line: why`` for each session a route module opens round ``kit.collaboration(...)``."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "session" and _is_kit(func.value):
            found.append(f"{module}:{node.lineno}: kit.session( called")
        elif (isinstance(func, ast.Name) and func.id == "tenant_session") or (
            isinstance(func, ast.Attribute) and func.attr == "tenant_session"
        ):
            found.append(f"{module}:{node.lineno}: tenant_session( called")
    return sorted(found)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # TC-4.4a
        (
            "async def f(kit):\n    async with kit.session() as s:\n        pass\n",
            ["x:2: kit.session("],
        ),
        (
            "class P:\n    def f(self):\n        return self._kit.session(1)\n",
            ["x:3: kit.session("],
        ),
        ("class P:\n    def f(self):\n        return self.kit.session()\n", ["x:3: kit.session("]),
        ("def f(t):\n    return tenant_session(t)\n", ["x:2: tenant_session("]),
        ("def f(m):\n    return m.tenant_session(1)\n", ["x:2: tenant_session("]),
        # the allowed forms
        ("def f(kit):\n    return kit.collaboration(1)\n", []),
        ("def f(collaboration):\n    return collaboration.session\n", []),
        ("def f(db):\n    return db.session()\n", []),
    ],
    ids=[
        "kit.session(",
        "self._kit.session(",
        "self.kit.session(",
        "tenant_session(",
        "attribute tenant_session(",
        "kit.collaboration(",
        "session attribute, no call",
        "session( on a non-kit",
    ],
)
def test_the_planted_cases(source, expected):
    found = session_calls(source, "x")

    assert len(found) == len(expected), f"expected {expected}, found {found}"
    assert all(f.startswith(e) for f, e in zip(found, expected, strict=True)), found


def test_a_contract_the_file_lacks_has_no_route_modules():
    assert route_modules("[importlinter]\nroot_package = x\n") == [], "an absent contract: none"


def test_the_route_modules_open_no_session_but_through_the_collaboration():
    """The modules of the real contract, read from ``.importlinter``."""
    modules = route_modules((ROOT / ".importlinter").read_text("utf-8"))

    assert modules, "no route modules: the toolkit-route-modules contract lists none"
    found = []
    for module in modules:
        path = ROOT.joinpath(*module.split(".")).with_suffix(".py")
        found += session_calls(path.read_text("utf-8"), module)

    assert found == [], found
