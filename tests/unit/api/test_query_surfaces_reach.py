"""The query surfaces open no unguarded session (gated-sparql-graphql D-6, TC-1.6-10).

The modules are the ``source_modules`` of the ``query-surfaces-reach`` contract of ``.importlinter``,
read from it, never listed by hand (stage 2 adds its modules there). Each is read with ``ast`` and fails,
naming module and line, on a call of ``kit.session(``, ``tenant_session(`` or ``require_principal(``; the
form is ``test_mcp_reach``'s. The planted cases are strings, so no fixture module is scanned.
"""

import ast
import configparser
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(none="tooling; a scan that holds the query surfaces to the kit")

ROOT = Path(__file__).resolve().parents[3]
ENTRYPOINTS = ROOT / "rdf_persistence" / "api" / "entrypoints"
CONTRACT = "importlinter:contract:query-surfaces-reach"


def surface_modules() -> list[str]:
    parser = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=None)
    parser.read_string((ROOT / ".importlinter").read_text("utf-8"))
    lines = parser[CONTRACT].get("source_modules", "").splitlines()
    return [line.strip().rsplit(".", 1)[-1] for line in lines if line.strip()]


def reach_violations(source: str, module: str) -> list[str]:
    """``module:line: call`` for each forbidden call in ``source``."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
        receiver = func.value if isinstance(func, ast.Attribute) else None
        on_kit = (
            isinstance(receiver, ast.Name | ast.Attribute)
            and (getattr(receiver, "id", None) or getattr(receiver, "attr", "")).lstrip("_")
            == "kit"
        )
        if name in {"tenant_session", "require_principal"} or (name == "session" and on_kit):
            found.append(f"{module}:{node.lineno}: {name}(")
    return sorted(found)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "async def f(kit):\n    async with kit.session('t', 'p'):\n        pass\n",
            ["x:2: session("],
        ),
        ("def f(t):\n    return t.tenant_session('t', p)\n", ["x:2: tenant_session("]),
        ("def f(r):\n    return require_principal(r)\n", ["x:2: require_principal("]),
        ("def f(kit, c, a):\n    return kit.checked_session(c, a)\n", []),
        ("def f(sessions):\n    return sessions.session('t')\n", []),
    ],
    ids=["kit.session", "tenant_session", "require_principal", "checked_session", "other receiver"],
)
def test_the_planted_cases(source: str, expected: list[str]) -> None:
    found = reach_violations(source, "x")

    assert found == expected, f"expected {expected}, found {found}"


@pytest.mark.parametrize("module", surface_modules())
def test_a_query_surface_opens_no_unguarded_session(module: str) -> None:  # TC-1.6-10
    path = ENTRYPOINTS / f"{module}.py"

    assert path.is_file(), f"{path} is not a module: the scan would read nothing"
    found = reach_violations(path.read_text("utf-8"), module)
    assert found == [], "a query surface opens an unguarded session:\n" + "\n".join(found)
