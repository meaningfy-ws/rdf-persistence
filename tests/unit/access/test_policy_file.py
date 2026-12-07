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


SLOTS_FIXTURE = Path(__file__).parents[2] / "fixtures" / "library" / "library.slots.policy.yaml"
SLOT_ROLES = "roles:\n  - {role: librarian, level: tenant, actions: [read]}\n"
SPEC_SLOTS = ("rp-access", "Protected slots are declared in the policy file")


@pytest.mark.spec(*SPEC_SLOTS)
def test_slot_rules_are_decoded() -> None:
    """TC-1.1-1 (fine-grained-access): the example file decodes to two slot rules."""
    policy = load_policy(SLOTS_FIXTURE)
    assert [(s.class_name, s.slot_name) for s in policy.slots] == [
        ("Book", "published"),
        ("Chapter", "notes"),
    ], "both rules are kept in order"
    assert policy.slots[0].reader_roles == ["cataloguer"], "reader roles are decoded"
    assert policy.slots[0].modifier_roles == ["librarian"], "modifier roles are decoded"
    assert policy.slots[1].reader_roles == [], "an absent list is empty"


@pytest.mark.spec(*SPEC_SLOTS)
@pytest.mark.parametrize(
    ("slots", "named"),
    [
        ("  - {class_name: Book, slot_name: published}\n", "Book.published"),
        (
            "  - {class_name: Book, slot_name: published, reader_roles: []}\n",
            "Book.published",
        ),
        (
            "  - {class_name: Book, slot_name: published, modifier_roles: [librarian]}\n"
            "  - {class_name: Book, slot_name: published, reader_roles: [librarian]}\n",
            "Book.published",
        ),
        (
            "  - {class_name: Book, slot_name: published, reader_roles: [curator]}\n",
            "curator",
        ),
        (
            "  - {class_name: Book, slot_name: published, reader_roles: [librarian],"
            " modifier_roles: [curator]}\n",
            "curator",
        ),
        ("  - {class_name: Book, reader_roles: [librarian]}\n", "slot_name"),
    ],
    ids=["no-roles", "empty-roles", "twice", "undefined-reader", "undefined-modifier", "no-slot"],
)
def test_refused_slot_rules(tmp_path: Path, slots: str, named: str) -> None:
    """TC-1.1-2 to TC-1.1-4 (fine-grained-access): each refusal names the file and the fault."""
    path = write(tmp_path, SLOT_ROLES + "slots:\n" + slots)
    with pytest.raises(InvalidRoleDefinition) as raised:
        load_policy(path)
    assert str(path) in str(raised.value), "the message names the file"
    assert named in str(raised.value), f"the message names {named!r}"


@pytest.mark.spec(*SPEC_SLOTS)
def test_slot_role_defined_at_another_level_counts(tmp_path: Path) -> None:
    """A role defined at any level satisfies a slot rule."""
    text = (
        "roles:\n  - {role: editor, level: aggregate, actions: [read]}\n"
        "slots:\n  - {class_name: Book, slot_name: published, modifier_roles: [editor]}\n"
    )
    assert len(load_policy(write(tmp_path, text)).slots) == 1, "the rule is kept"


@pytest.mark.spec(*SPEC_SLOTS)
def test_files_without_slots_have_none(tmp_path: Path) -> None:
    """TC-1.1-5 (fine-grained-access): a list file and a mapping file without slots decode to none."""
    assert load_policy(write(tmp_path, ROLES)).slots == [], "a list file has no slots"
    assert load_policy(write(tmp_path, SLOT_ROLES)).slots == [], "a mapping file has no slots"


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
