"""Only the toolkit's verbs and the bus open a ``trusted`` block (enforcement-in-the-core D-6).

A ``.trusted(`` call anywhere else would let code skip the caller's guard, and so would an import of
``trusted`` or ``trusted_transaction`` from ``persistence/services/toolkit_writes.py``, which wraps
the call. The definition in ``access/services/guard.py`` is a ``def``, not a call, so it is not counted.
"""

import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

REPO = Path(__file__).resolve().parents[3]
PACKAGE = REPO / "rdf_persistence"
ALLOWED = (
    "access/services/guard.py",
    "persistence/services/toolkit_writes.py",
    "collaboration/services/assignments.py",
    "collaboration/services/discussion.py",
    "collaboration/services/collection_reads.py",
    "collaboration/services/member_sources.py",  # the deep walk of the collections (D-2)
    "collaboration/services/transitions.py",
    "collaboration/services/write_guards.py",
    "messaging/services/messagebus.py",
    "persistence/services/commit_request.py",
    "persistence/services/commit_state.py",
    "persistence/services/session_scope.py",
)
TRUSTED_ACCESS = re.compile(r"\.trusted\b|getattr\([^)]*[\"']trusted[\"']")

# module (last dotted part) -> names whose import opens or relies on a trusted block
GUARDED_IMPORTS = {
    "toolkit_writes": {"trusted", "trusted_transaction", "in_system_reach", "*"},
    "session_scope": {"cascaded_graph", "*"},
}


def opens_helper(node: ast.AST) -> bool:
    """Whether ``node`` imports a helper that opens a block (``GUARDED_IMPORTS``), or ``toolkit_writes`` itself."""
    if isinstance(node, ast.ImportFrom):
        module = (node.module or "").split(".")[-1]
        if module in GUARDED_IMPORTS:
            return any(alias.name in GUARDED_IMPORTS[module] for alias in node.names)
        return any(alias.name == "toolkit_writes" for alias in node.names)
    if isinstance(node, ast.Import):
        return any(alias.name.split(".")[-1] == "toolkit_writes" for alias in node.names)
    return False


def trusted_calls(root: Path) -> list[str]:
    """``path:line`` of each access to ``.trusted`` (call, bare attribute or ``getattr``), and each import
    of the helpers that open a block, under ``root`` outside the named files that may open one."""
    hits = []
    for path in sorted(root.rglob("*.py")):
        if path.relative_to(root).as_posix() in ALLOWED:
            continue
        name = path.relative_to(root.parent).as_posix()
        text = path.read_text(encoding="utf-8")
        hits += [
            f"{name}:{number}"
            for number, line in enumerate(text.splitlines(), start=1)
            if TRUSTED_ACCESS.search(line)
        ]
        try:
            tree = ast.parse(text)
        except SyntaxError:  # a planted fragment: only its text is scanned
            continue
        hits += [f"{name}:{node.lineno}" for node in ast.walk(tree) if opens_helper(node)]
    return hits


def test_the_package_opens_a_trusted_block_only_in_the_verbs_and_the_bus() -> None:
    hits = trusted_calls(PACKAGE)

    assert hits == [], f"a trusted block outside the verbs and the bus skips the guard: {hits[:5]}"


@pytest.mark.parametrize(
    ("file", "text", "expected"),
    [
        (
            "api/entrypoints/x.py",
            "def f(guard):\n    with guard.trusted('x'):\n",
            ["pkg/api/entrypoints/x.py:2"],
        ),
        ("tenancy/services/x.py", "session.guard.trusted('x')\n", ["pkg/tenancy/services/x.py:1"]),
        ("access/services/guard.py", "    def trusted(self, verb):\n", []),
        (
            "collaboration/services/x.py",
            "guard.trusted('comment')\n",
            ["pkg/collaboration/services/x.py:1"],
        ),
        ("collaboration/services/write_guards.py", "guard.trusted('comment')\n", []),
        (
            "api/entrypoints/x.py",
            "t = session.guard.trusted\nt('x')\n",
            ["pkg/api/entrypoints/x.py:1"],
        ),
        (
            "api/entrypoints/x.py",
            "getattr(guard, 'trusted')('x')\n",
            ["pkg/api/entrypoints/x.py:1"],
        ),
        ("collaboration/services/discussion.py", "t = guard.trusted\n", []),
        ("messaging/services/messagebus.py", "guard.trusted('observe')\n", []),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.persistence.services.toolkit_writes import (\n    mint_iri,\n    trusted,\n)\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "api/entrypoints/y.py",
            "import rdf_persistence.persistence.services.toolkit_writes as writes\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.persistence.services import toolkit_writes\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.persistence.services.toolkit_writes import mint_iri\n",
            [],
        ),
        (
            "collaboration/services/discussion.py",
            "from rdf_persistence.persistence.services.toolkit_writes import trusted_transaction\n",
            [],
        ),
        (
            "messaging/services/messagebus.py",
            "from rdf_persistence.persistence.services.toolkit_writes import trusted\n",
            [],
        ),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.persistence.services.toolkit_writes import in_system_reach\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "collaboration/services/write_guards.py",
            "from rdf_persistence.persistence.services.toolkit_writes import in_system_reach\n",
            [],
        ),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.persistence.services.session_scope import SessionScope, cascaded_graph\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.persistence.services.session_scope import SessionScope\n",
            [],
        ),
        (
            "persistence/services/commit_state.py",
            "from rdf_persistence.persistence.services.session_scope import cascaded_graph\n",
            [],
        ),
    ],
    ids=[
        "planted-in-entrypoint",
        "planted-in-tenancy",
        "the-definition",
        "an-unnamed-collaboration-file",
        "a-named-verb-file",
        "bare-attribute-outside",
        "getattr-outside",
        "bare-attribute-in-a-verb",
        "the-bus",
        "import-from-outside",
        "import-module-outside",
        "import-package-member-outside",
        "import-of-mint-iri-outside",
        "import-in-a-verb",
        "import-in-the-bus",
        "import-in-system-reach-outside",
        "import-in-system-reach-inside",
        "import-cascaded-graph-outside",
        "import-session-scope-other-name",
        "import-cascaded-graph-inside",
    ],
)
def test_the_check_names_a_planted_call_and_spares_the_rest(
    tmp_path: Path, file: str, text: str, expected: list[str]
) -> None:
    planted = tmp_path / "pkg" / file
    planted.parent.mkdir(parents=True)
    planted.write_text(text, encoding="utf-8")

    hits = trusted_calls(tmp_path / "pkg")

    assert hits == expected, f"found {hits} for {file}, expected {expected}"


@pytest.mark.parametrize(
    ("file", "text"),
    [
        ("persistence/services/x.py", "from .toolkit_writes import trusted\n"),
        ("persistence/services/x.py", "from . import toolkit_writes as w\n"),
        ("events/services/x.py", "from ...persistence.services.toolkit_writes import *\n"),
    ],
    ids=["relative-sibling-name", "relative-sibling-module", "relative-star"],
)
def test_a_relative_import_of_the_moved_helpers_is_named(
    tmp_path: Path, file: str, text: str
) -> None:
    planted = tmp_path / "pkg" / file
    planted.parent.mkdir(parents=True)
    planted.write_text(text, encoding="utf-8")

    hits = trusted_calls(tmp_path / "pkg")

    assert hits == [f"pkg/{file}:1"], f"{text!r} opens a block unseen: {hits}"
