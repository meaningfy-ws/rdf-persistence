"""The MCP modules open no unguarded session (mcp-surface D-1, DEC-11).

Each of the ``mcp_*`` modules, and ``surface_writes`` under them, is read with ``ast`` and fails, naming module and line, on a call of
``kit.session(``, ``.tenant_session(``, ``require_principal(`` or ``aggregates.read(``, whatever the
receiver is called. The planted cases are strings, so no fixture module is scanned by lint, type checks
or pytest.
"""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    none="tooling; a scan that holds the MCP modules to the guarded session"
)

ROOT = Path(__file__).resolve().parents[3]
ENTRYPOINTS = ROOT / "rdf_persistence" / "api" / "entrypoints"
MODULES = ("mcp_edge", "mcp_catalogue", "mcp_calls", "mcp_writes", "mcp_server", "surface_writes")

# Each call is a method name, or a method name with the attribute that must be its receiver.
FORBIDDEN = {
    "kit.session": ("session", "kit"),  # also ``_kit``: a leading underscore is ignored
    "tenant_session": ("tenant_session", None),
    "require_principal": ("require_principal", None),
    "aggregates.read": ("read", "aggregates"),
}


def _receiver_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id.lstrip("_")
    if isinstance(node, ast.Attribute):
        return node.attr.lstrip("_")
    return None


def reach_violations(source: str, module: str) -> list[str]:
    """``module:line: call`` for each forbidden call in ``source``."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
        for label, (method, receiver) in FORBIDDEN.items():
            if name != method:
                continue
            if receiver is None or (
                isinstance(func, ast.Attribute) and _receiver_name(func.value) == receiver
            ):
                found.append(f"{module}:{node.lineno}: {label}(")
    return sorted(found)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "async def f(kit):\n    async with kit.session('t', 'p') as s:\n        pass\n",
            ["x:2: kit.session("],
        ),
        ("def f(self):\n    return self._kit.session('t', 'p')\n", ["x:2: kit.session("]),
        ("def f(tenancy):\n    return tenancy.tenant_session('t', p)\n", ["x:2: tenant_session("]),
        ("def f(r):\n    return require_principal(r)\n", ["x:2: require_principal("]),
        (
            "async def f(kit):\n    return await kit.aggregates.read('t', 'i')\n",
            ["x:2: aggregates.read("],
        ),
        # allowed: the checked session, and calls that only share a name
        ("def f(kit, c, a):\n    return kit.checked_session(c, a)\n", []),
        ("def f(kit, c, t):\n    return kit.caller_session(c, t)\n", []),
        ("def f(session):\n    return session.read('i')\n", []),
        ("def f(sessions):\n    return sessions.session('t')\n", []),
    ],
    ids=[
        "kit.session",
        "self._kit.session",
        "tenant_session",
        "require_principal",
        "aggregates.read",
        "kit.checked_session",
        "kit.caller_session",
        "session.read",
        "other receiver .session",
    ],
)
def test_the_planted_cases(source, expected):
    found = reach_violations(source, "x")

    assert found == expected, f"expected {expected}, found {found}"


@pytest.mark.parametrize("module", MODULES)
def test_an_mcp_module_opens_no_unguarded_session(module):
    """TC-1.7-1"""
    path = ENTRYPOINTS / f"{module}.py"

    assert path.is_file(), f"{path} is not a module: the scan would read nothing"
    found = reach_violations(path.read_text("utf-8"), module)
    assert found == [], "an MCP module opens an unguarded session:\n" + "\n".join(found)
