"""The toolkit's entrypoints open a session of system reach only at the named sites (#895).

``kit.session(...)``, ``kit.application_session(...)`` and ``tenancy.tenant_session(...)`` without ``guard=`` check nothing. A surface that
serves a caller opens ``kit.caller_session`` (or passes ``guard=``). Each allowed site names its file and
its enclosing function, so edits elsewhere in the file do not break the list.
"""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

REPO = Path(__file__).resolve().parents[3]
PACKAGE = REPO / "rdf_persistence"
ENTRYPOINTS = PACKAGE / "api" / "entrypoints"
OPENERS = {"session", "tenant_session", "application_session"}

# (path under api/entrypoints, enclosing function) -> why system reach is right there
ALLOWED = {
    ("kit.py", "session"): "the system-reach door itself: its docstring says it checks nothing",
    (
        "kit.py",
        "application_session",
    ): "the application-level system-reach door: it is not an authorisation on any tenant",
    (
        "kit_collaboration.py",
        "release_assignees",
    ): "a system act after a grant change the caller's right to administer allowed",
    (
        "caller_sessions.py",
        "toolkit_session",
    ): "the one toolkit session of the guard's own readers (a root's assignees, its stored graph), before the caller's session exists",
    (
        "kit_events.py",
        "hand_over",
    ): "the event feed publishes as the toolkit principal, for no caller",
}


def enclosing_functions(tree: ast.AST) -> dict[int, str]:
    """Map the id of each node to the name of the innermost function that holds it."""
    owner: dict[int, str] = {}

    def visit(node: ast.AST, name: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = (
                child.name if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef) else name
            )
            owner[id(child)] = inner
            visit(child, inner)

    visit(tree, "")
    return owner


def unguarded_sessions(root: Path, allowed: dict[tuple[str, str], str]) -> list[str]:
    """``path:line`` of each ``.session(`` or ``.tenant_session(`` call under ``root`` with no ``guard=``
    keyword, outside the allowed (file, function) sites."""
    hits = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        owner = enclosing_functions(tree)
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in OPENERS
            ):
                continue
            if any(keyword.arg == "guard" for keyword in node.keywords):
                continue
            if (relative, owner.get(id(node), "")) in allowed:
                continue
            hits.append(f"{relative}:{node.lineno}")
    return hits


def test_the_entrypoints_open_system_reach_sessions_only_at_the_named_sites() -> None:
    hits = unguarded_sessions(ENTRYPOINTS, ALLOWED)

    assert hits == [], f"a session with no guard checks nothing; use caller_session: {hits[:5]}"


def test_every_allowed_site_still_opens_a_session() -> None:
    stale = []
    for relative, function in ALLOWED:
        tree = ast.parse((ENTRYPOINTS / relative).read_text(encoding="utf-8"))
        owner = enclosing_functions(tree)
        if not any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in OPENERS
            and owner.get(id(node)) == function
            for node in ast.walk(tree)
        ):
            stale.append(f"{relative}:{function}")

    assert stale == [], f"allowed sites that open no session any more: {stale}"


@pytest.mark.parametrize(
    ("file", "text", "expected"),
    [
        ("x.py", "def f(kit):\n    return kit.session(t, p)\n", ["x.py:2"]),
        (
            "x.py",
            "def f(self):\n    return self.tenancy.tenant_session(\n        t,\n        p,\n    )\n",
            ["x.py:2"],
        ),
        (
            "x.py",
            "def f(tenancy):\n    return tenancy.tenant_session(\n        t, p, guard=g\n    )\n",
            [],
        ),
        ("x.py", "def f(kit):\n    return kit.caller_session(c, t)\n", []),
        ("kit.py", "def session(self):\n    return self.tenancy.tenant_session(t, p)\n", []),
        (
            "kit.py",
            "def other(self):\n    return self.tenancy.tenant_session(t, p)\n",
            ["kit.py:2"],
        ),
        ("y.py", "def session(self):\n    return self.tenancy.tenant_session(t, p)\n", ["y.py:2"]),
        ("x.py", "def f(kit):\n    return kit.application_session(p)\n", ["x.py:2"]),
    ],
    ids=[
        "kit-session-outside",
        "multi-line-tenant-session-outside",
        "guard-on-a-later-line",
        "caller-session-is-fine",
        "the-named-door",
        "the-door-file-other-function",
        "the-door-function-other-file",
        "application-session-outside",
    ],
)
def test_the_check_names_a_planted_call_and_spares_the_rest(
    tmp_path: Path, file: str, text: str, expected: list[str]
) -> None:
    (tmp_path / file).write_text(text, encoding="utf-8")

    hits = unguarded_sessions(tmp_path, {("kit.py", "session"): "the door"})

    assert hits == expected, f"found {hits} for {file}, expected {expected}"
