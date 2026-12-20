"""The policy's slot answers (fine-grained-access D-3, DD-1, DD-10): hidden, frozen and readable slots of a caller."""

from pathlib import Path

import pytest

from rdf_persistence import Action
from rdf_persistence.access.domain.generated.rp_access import AgentCeiling
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_annotations import json_name
from tests.toy import BIBO, TOY_SCHEMA, book_iri, caller, direct, graph_of, held, role

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
AGENT_A = "https://example.org/agents/a"
B1 = book_iri(1)
BOOK = BIBO + "Book"
CHAPTER = BIBO + "Chapter"
PUBLISHED = "http://purl.org/dc/terms/issued"
NOTES = "https://example.org/ns/library#note"

VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")
POLICY = AccessPolicy.from_document(
    DOCUMENT.model_copy(update={"agents": [AgentCeiling(agent=AGENT_A, actions=[Action.READ])]})
).with_slot_rules(VIEW)
READER = held(role("reader"))
CATALOGUER = held(role("cataloguer"))
LIBRARIAN = held(role("librarian"))


def test_a_reader_cannot_read_a_protected_slot() -> None:
    """TC-1.2-5: ``published`` is hidden from a reader."""
    hidden = POLICY.hidden_predicates(caller(), READER, BOOK)
    assert hidden == {PUBLISHED}, "the reader may not read the protected slot"


@pytest.mark.parametrize(
    ("who", "access", "hidden", "frozen"),
    [
        (caller(), CATALOGUER, set(), {PUBLISHED}),  # TC-1.2-6: reads, may not modify
        (caller(), LIBRARIAN, set(), set()),  # TC-1.2-7: a modifier reads and modifies
        (caller(), READER, {PUBLISHED}, {PUBLISHED}),
        (  # TC-1.2-10: the agent's ceiling has no modify
            caller().model_copy(update={"agent": AGENT_A}),
            LIBRARIAN,
            set(),
            {PUBLISHED},
        ),
        (  # an agent the policy does not name sees no protected slot
            caller().model_copy(update={"agent": "https://example.org/agents/z"}),
            LIBRARIAN,
            {PUBLISHED},
            {PUBLISHED},
        ),
    ],
    ids=["cataloguer", "librarian", "reader", "agent without modify", "unnamed agent"],
)
def test_roles_decide_hidden_and_frozen(who, access, hidden, frozen) -> None:
    """TC-1.2-6, -7, -10: reading needs a reader or modifier role, modifying a modifier role, within the ceiling."""
    assert POLICY.hidden_predicates(who, access, BOOK) == hidden, "hidden predicates"
    assert POLICY.frozen_predicates(who, access, BOOK) == frozen, "frozen predicates"


def test_an_aggregate_role_counts_on_its_target_only() -> None:
    """TC-1.2-8, -9: an aggregate role counts with ``target_iri``; listings use the tenant's roles."""
    editor = held(role("reader"), role("editor", graph_of(B1)))
    assert POLICY.hidden_predicates(caller(), editor, CHAPTER, target_iri=B1) == {NOTES}, (
        "editor is no modifier of notes: hidden on the aggregate"
    )
    assert POLICY.hidden_predicates(caller(), editor, CHAPTER) == {NOTES}, "and in a listing"
    cataloguer = held(role("cataloguer", graph_of(B1)))
    assert POLICY.hidden_predicates(caller(), cataloguer, BOOK, target_iri=B1) == set(), (
        "an aggregate cataloguer reads it on that aggregate"
    )
    assert POLICY.hidden_predicates(caller(), cataloguer, BOOK) == {PUBLISHED}, (
        "but a listing counts the tenant roles only"
    )


def test_readable_slots() -> None:
    """TC-1.2-11: every JSON name but the hidden slot; ``None`` when no slot is hidden or no rule exists."""
    book = VIEW.get_class("Book")
    names = {json_name(s) for s in VIEW.class_induced_slots("Book")}
    assert POLICY.readable_slots(caller(), READER, book) == names - {"published"}, (
        "the reader reads every slot but the protected one"
    )
    assert POLICY.readable_slots(caller(), LIBRARIAN, book) is None, "nothing hidden is None"
    open_policy = AccessPolicy.from_document(DOCUMENT.model_copy(update={"slots": None}))
    assert open_policy.with_slot_rules(VIEW).readable_slots(caller(), READER, book) is None, (
        "a file without slot rules hides nothing"
    )
    assert open_policy.readable_slots(caller(), READER, book) is None, "so does an unresolved one"


def test_a_policy_with_declared_slots_that_are_not_resolved_refuses_to_answer() -> None:
    """F-3: fail closed. Declared and unresolved slots hide nothing only if nobody asks."""
    unresolved = AccessPolicy.from_document(DOCUMENT)
    for ask in (
        lambda: unresolved.has_slot_rules,
        lambda: unresolved.hidden_predicates(caller(), READER, BOOK),
        lambda: unresolved.protects(PUBLISHED),
    ):
        with pytest.raises(InvalidRoleDefinition, match="with_slot_rules"):
            ask()
    assert unresolved.with_slot_rules(VIEW).has_slot_rules, "resolved, it answers"
    undeclared = AccessPolicy.from_document(DOCUMENT.model_copy(update={"slots": None}))
    assert not undeclared.has_slot_rules, "a policy that declares no slot is unchanged"


def test_a_direct_action_grant_opens_no_slot() -> None:
    """TC-1.2-12: a grant naming an action and no role counts as no role."""
    access = held(role("reader"), direct(Action.MODIFY, graph_of(B1)))
    assert POLICY.hidden_predicates(caller(), access, BOOK, target_iri=B1) == {PUBLISHED}, (
        "no role, no protected slot"
    )
