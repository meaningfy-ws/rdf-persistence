"""No code outside ``access/services`` calls the access rules directly: the policy is the one decision point.

``AccessPolicy`` calls ``AccessRules`` and then the agent's ceiling; a call straight to the rules skips
the ceiling (found: tenant creation, fixed in #855). A verb whose right comes from its own role table
goes through ``AccessPolicy.decide_verb``, which adds the ceiling and the Prohibition to the user's
step: outside the services, no call of ``.within_ceiling(`` or ``.prohibits(`` (DD-18).
"""

import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

REPO = Path(__file__).resolve().parents[3]
PACKAGE = REPO / "rdf_persistence"
ALLOWED = PACKAGE / "access" / "services"
RULE_CALL = re.compile(
    r"_?rules\.(require|may|roles|allowed_actions|hidden_graphs|prohibits"
    r"|require_application|require_tenant_creation|readable_slots)\("
)
VERB_CALL = re.compile(r"\.(within_ceiling|prohibits)\(")
# A call that cannot go through ``decide_verb`` without changing which refusal wins
# ((path, enclosing function): reason).
ALLOWED_VERB_CALLS = {
    (
        "rdf_persistence/collaboration/services/assignments.py",
        "assign",
    ): (
        "assign checks the version and the body between its Prohibition and its ceiling; "
        "decide_verb up front would turn a Conflict or InvalidBody into a Forbidden for an agent"
    ),
    (
        "rdf_persistence/collaboration/services/assignments.py",
        "_require_authority",
    ): "the ceiling check of assign's authority step, after the same version and body checks",
}


def enclosing_function(tree: ast.AST, line: int) -> str:
    """The name of the innermost function whose body holds ``line``, or an empty string."""
    best, span = "", 0
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and (
            node.lineno <= line <= (node.end_lineno or node.lineno)
        ):
            size = (node.end_lineno or node.lineno) - node.lineno
            if not best or size < span:
                best, span = node.name, size
    return best


def direct_rule_calls(
    files: list[Path],
    root: Path,
    allowed: dict[tuple[str, str], str] | None = None,
) -> list[str]:
    """``path:line`` of each direct call to the rules in ``files``, outside the allowed
    (path, function) sites."""
    allowed = allowed or {}
    hits = []
    for path in files:
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text) if any(key[0] == relative for key in allowed) else None
        for number, line in enumerate(text.splitlines(), start=1):
            if not (RULE_CALL.search(line) or VERB_CALL.search(line)):
                continue
            if tree is not None and (relative, enclosing_function(tree, number)) in allowed:
                continue
            hits.append(f"{relative}:{number}")
    return hits


def outside_the_services(root: Path) -> list[Path]:
    return sorted(
        p for p in root.rglob("*.py") if not p.is_relative_to(root / "access" / "services")
    )


def test_the_package_calls_the_access_rules_only_from_access_services() -> None:
    hits = direct_rule_calls(outside_the_services(PACKAGE), REPO, ALLOWED_VERB_CALLS)

    assert hits == [], f"direct calls to the access rules skip the ceiling: {hits[:5]}"


@pytest.mark.parametrize(
    ("folder", "text", "expected"),
    [
        (
            "api/entrypoints",
            "def f(self):\n    self._rules.require(a, b)\n",
            ["api/entrypoints/x.py:2"],
        ),
        ("tenancy/services", "rules.require_tenant_creation(agent)\n", ["tenancy/services/x.py:1"]),
        (
            "collaboration/services",
            "self._policy.within_ceiling(caller, Action.MODIFY)\n",
            ["collaboration/services/x.py:1"],
        ),
        (
            "collaboration/services",
            "held = policy.prohibits(c, a, iri, m)\n",
            ["collaboration/services/x.py:1"],
        ),
        (
            "api/entrypoints",
            "held = kit.policy.rules.may(c, a, iri, m)\n",
            ["api/entrypoints/x.py:1"],
        ),
        (
            "collaboration/services",
            "policy.decide_verb(c, a, iri, m)\nok = policy.rules.defines(r)\n",
            [],
        ),
        ("api/services", "policy.require(a, b)\nself.rules_text = 1\n", []),
        ("access/services", "self._rules.require(a, b)\n", []),
        (
            "collaboration/services",
            "def assign(self):\n    return self._policy.prohibits(c, a, iri, m)\n",
            [],
        ),
        (
            "collaboration/services",
            "def other(self):\n    return self._policy.prohibits(c, a, iri, m)\n",
            ["collaboration/services/x.py:2"],
        ),
    ],
    ids=[
        "planted-private-rules",
        "planted-rules",
        "planted-within-ceiling",
        "planted-prohibits",
        "planted-policy-rules-may",
        "decide-verb-and-defines-are-fine",
        "policy-call-is-fine",
        "inside-the-services",
        "the-named-function-in-the-file",
        "another-function-in-the-same-file",
    ],
)
def test_the_check_names_a_planted_call_and_spares_the_rest(
    tmp_path: Path, folder: str, text: str, expected: list[str]
) -> None:
    planted = tmp_path / folder / "x.py"
    planted.parent.mkdir(parents=True)
    planted.write_text(text, encoding="utf-8")

    hits = direct_rule_calls(
        outside_the_services(tmp_path),
        tmp_path,
        {("collaboration/services/x.py", "assign"): "the named function"},
    )

    assert hits == expected, f"found {hits} for {folder}, expected {expected}"
