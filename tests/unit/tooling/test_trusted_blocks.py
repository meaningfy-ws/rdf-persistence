"""Only the toolkit's verbs and the bus open a ``trusted`` block (enforcement-in-the-core D-6).

A ``.trusted(`` call anywhere else would let code skip the caller's guard, and so would an import of
``trusted`` or ``trusted_transaction`` from ``collaboration/services/toolkit_writes.py``, which wraps
the call. The definition in ``access/services/guard.py`` is a ``def``, not a call, so it is not counted.
"""

import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

REPO = Path(__file__).resolve().parents[3]
PACKAGE = REPO / "rdf_persistence"
ALLOWED = ("collaboration/services/", "messaging/services/messagebus.py")
TRUSTED_CALL = re.compile(r"\.trusted\(")


HELPERS = {"trusted", "trusted_transaction", "*"}


def opens_helper(node: ast.AST) -> bool:
    """Whether ``node`` imports ``trusted`` or ``trusted_transaction`` of ``toolkit_writes``, or the module itself."""
    if isinstance(node, ast.ImportFrom):
        if (node.module or "").split(".")[-1] == "toolkit_writes":
            return any(alias.name in HELPERS for alias in node.names)
        return any(alias.name == "toolkit_writes" for alias in node.names)
    if isinstance(node, ast.Import):
        return any(alias.name.split(".")[-1] == "toolkit_writes" for alias in node.names)
    return False


def trusted_calls(root: Path) -> list[str]:
    """``path:line`` of each ``.trusted(`` call, and each import of the helpers that open a block,
    under ``root`` outside the places that may open a block."""
    hits = []
    for path in sorted(root.rglob("*.py")):
        if path.relative_to(root).as_posix().startswith(ALLOWED):
            continue
        name = path.relative_to(root.parent).as_posix()
        text = path.read_text(encoding="utf-8")
        hits += [
            f"{name}:{number}"
            for number, line in enumerate(text.splitlines(), start=1)
            if TRUSTED_CALL.search(line)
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
        ("collaboration/services/x.py", "guard.trusted('comment')\n", []),
        ("messaging/services/messagebus.py", "guard.trusted('observe')\n", []),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.collaboration.services.toolkit_writes import (\n    mint_iri,\n    trusted,\n)\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "api/entrypoints/y.py",
            "import rdf_persistence.collaboration.services.toolkit_writes as writes\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.collaboration.services import toolkit_writes\n",
            ["pkg/api/entrypoints/y.py:1"],
        ),
        (
            "api/entrypoints/y.py",
            "from rdf_persistence.collaboration.services.toolkit_writes import mint_iri\n",
            [],
        ),
        (
            "collaboration/services/y.py",
            "from rdf_persistence.collaboration.services.toolkit_writes import trusted_transaction\n",
            [],
        ),
        (
            "messaging/services/messagebus.py",
            "from rdf_persistence.collaboration.services.toolkit_writes import trusted\n",
            [],
        ),
    ],
    ids=[
        "planted-in-entrypoint",
        "planted-in-tenancy",
        "the-definition",
        "a-verb",
        "the-bus",
        "import-from-outside",
        "import-module-outside",
        "import-package-member-outside",
        "import-of-mint-iri-outside",
        "import-in-a-verb",
        "import-in-the-bus",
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
