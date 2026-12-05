"""The policy file: roles and agent ceilings in one YAML file (enforcement-in-the-core D-2)."""

from pathlib import Path

import pytest

from rdf_persistence import RelationCondition
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition

pytestmark = pytest.mark.spec("rp-access", "One policy file holds the roles and the agents")

ROLES = """\
- {role: editor, level: tenant, actions: [read, modify]}
- {role: reader, level: tenant, actions: [read]}
"""
AGENT = "https://example.org/agent/importer"


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "policy.yaml"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.spec("rp-access", "One policy file holds the roles and the agents", "today's file")
def test_list_file_holds_roles_only(tmp_path: Path) -> None:
    """TC-1.1-1: today's list file decodes to roles and no agents."""
    policy = load_policy(write(tmp_path, ROLES))
    assert [r.role for r in policy.roles] == ["editor", "reader"], "both roles are kept"
    assert policy.agents == [], "a list file names no agents"


def test_mapping_file_holds_roles_and_agents(tmp_path: Path) -> None:
    """TC-1.1-2: a mapping with roles and one agent decodes both."""
    text = (
        "roles:\n"
        "  - {role: reviewer, level: tenant, relation: assignee, actions: [annotate]}\n"
        "agents:\n"
        f"  - {{agent: '{AGENT}', actions: [read]}}\n"
    )
    policy = load_policy(write(tmp_path, text))
    assert [r.role for r in policy.roles] == ["reviewer"], "the role is decoded"
    assert policy.roles[0].relation == RelationCondition.ASSIGNEE, "the relation is decoded"
    assert [str(a.agent) for a in policy.agents] == [AGENT], "the agent is decoded"


@pytest.mark.spec(
    "rp-access", "One policy file holds the roles and the agents", "a relation role that reads"
)
@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("grants: []\n", "grants"),
        (
            "roles:\n  - {role: reviewer, level: tenant, relation: assignee,"
            " actions: [read, annotate]}\n",
            "reviewer",
        ),
        (
            f"agents:\n  - {{agent: '{AGENT}', actions: [read]}}\n"
            f"  - {{agent: '{AGENT}', actions: [modify]}}\n",
            AGENT,
        ),
        (f"agents:\n  - {{agent: '{AGENT}', actions: []}}\n", "actions"),
        (
            "roles:\n  - {role: writer, level: tenant, relation: author, actions: [modify]}\n",
            "relation",
        ),
    ],
    ids=["unknown-key", "relation-role-reads", "agent-twice", "agent-no-actions", "bad-relation"],
)
def test_refused_files(tmp_path: Path, text: str, named: str) -> None:
    """TC-1.1-3 to TC-1.1-7: each refusal names the file and what is wrong."""
    path = write(tmp_path, text)
    with pytest.raises(InvalidRoleDefinition) as raised:
        load_policy(path)
    assert str(path) in str(raised.value), "the message names the file"
    assert named in str(raised.value), f"the message names {named!r}"
