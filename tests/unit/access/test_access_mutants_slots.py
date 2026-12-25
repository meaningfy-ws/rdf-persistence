"""Protected slots: the rules, the answers and the commit check the mutation run found untested (task 5.4).

Policies and rules are built inside the tests, so the mutation run sees which test builds them.
"""

import pytest
from linkml_runtime.linkml_model.meta import SlotDefinition
from rdflib import DCTERMS, RDF, Graph, Literal, URIRef

from rdf_persistence import Action, RelationCondition
from rdf_persistence.access.domain.generated.rp_access import RoleDefinition, RoleLevel, SlotRule
from rdf_persistence.access.services.commit_slots import (
    CommitSlots,
    changes_frozen,
    has_class_with_rules,
    writes_frozen,
)
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.access.services.slot_rules import SlotRules
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import (
    ADA,
    BIBO,
    TOY_SCHEMA,
    book_iri,
    caller,
    dune,
    graph_of,
    held,
    role,
    toy_mapper,
)
from tests.unit.access.slot_fixtures import (
    BOOK,
    DOCUMENT,
    NOTES,
    PUBLISHED,
    TITLE,
    VIEW,
)

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

B1 = book_iri(1)
CHAPTER = BIBO + "Chapter"
LIB = "https://example.org/ns/library#"
ASSIGNEE = frozenset({RelationCondition.ASSIGNEE})
FROZEN = {BOOK: frozenset({str(PUBLISHED)}), CHAPTER: frozenset({str(NOTES)})}


def slotted(*modifiers_of_published: str) -> AccessPolicy:
    """The toy's slot policy with a relation role ``reviewer`` and the given modifiers of ``published``."""
    reviewer = RoleDefinition(
        role="reviewer",
        level=RoleLevel.TENANT,
        actions=[Action.MODIFY],
        relation=RelationCondition.ASSIGNEE,
    )
    slots = [
        SlotRule(
            class_name="Book",
            slot_name="published",
            reader_roles=[],
            modifier_roles=list(modifiers_of_published),
        ),
        DOCUMENT.slots[1],
    ]
    document = DOCUMENT.model_copy(update={"roles": [*DOCUMENT.roles, reviewer], "slots": slots})
    return AccessPolicy.from_document(document).with_slot_rules(VIEW)


READER = held(role("reader"))
EDITOR_OF_B1 = held(role("reader"), role("editor", graph_of(B1)))
REVIEWING = held(role("reader"), role("reviewer"))


def stored_book(**slots) -> Graph:
    return toy_mapper().to_graph(dune(B1, published="2020-01-01", **slots))


class StoredByRoot:
    """A fake of the stored reader: ``stored`` for ``B1``, an empty graph for any other root."""

    def __init__(self, stored: Graph) -> None:
        self.stored = stored
        self.reads = 0

    async def __call__(self, root: str) -> Graph:
        self.reads += 1
        return self.stored if root == B1 else Graph()


class AssigneesByRoot:
    async def __call__(self, root: str) -> frozenset[str]:
        return frozenset({ADA}) if root == B1 else frozenset()


def republished(stored: Graph) -> Graph:
    graph = Graph()
    for s, p, o in stored:
        graph.add((s, p, Literal("2021-01-01", datatype=o.datatype) if p == PUBLISHED else o))
    return graph


@pytest.mark.parametrize(
    ("access", "modifier", "new"),
    [
        (EDITOR_OF_B1, "editor", republished),
        (REVIEWING, "reviewer", republished),
        (REVIEWING, "librarian", lambda stored: stored),
    ],
    ids=["a role on the aggregate", "a relation role of the assignee", "nothing frozen changes"],
)
async def test_a_replace_passes_when_the_roles_on_the_root_allow_it(access, modifier, new):
    stored = stored_book()
    guard = CallerGuard(
        slotted(modifier),
        caller(),
        access,
        assignees=AssigneesByRoot(),
        stored=StoredByRoot(stored),
    )
    await guard.require_commit(
        [CommitChange(root=B1, kind=ChangeKind.REPLACED, triples=new(stored))]
    )


async def test_an_application_guard_checks_no_slot():
    policy = AccessPolicy.from_document(
        DOCUMENT.model_copy(
            update={
                "roles": [
                    *DOCUMENT.roles,
                    RoleDefinition(role="app-editor", level=RoleLevel.SYSTEM, actions=["modify"]),
                ]
            }
        )
    ).with_slot_rules(VIEW)
    guard = CallerGuard.application(policy, caller("app-editor"))
    await guard.require_commit(
        [CommitChange(root=B1, kind=ChangeKind.REPLACED, triples=stored_book())]
    )


@pytest.mark.parametrize(
    "triples",
    [None, Graph().add((URIRef(B1), RDF.type, URIRef(LIB + "Elsewhere")))],
    ids=["no triples", "no class with rules"],
)
async def test_a_change_without_a_protected_class_breaks_nothing(triples):
    stored = StoredByRoot(Graph())
    check = CommitSlots(slotted("librarian"), caller(), READER, stored)
    change = CommitChange(root=B1, kind=ChangeKind.REPLACED, triples=triples)
    assert await check.breaks(change, frozenset()) is False, "nothing protected is written"
    assert stored.reads == 0, "and nothing is read"


def test_a_class_named_as_a_value_is_not_a_typed_subject():
    graph = Graph().add((URIRef(B1), DCTERMS.references, URIRef(BOOK)))
    assert not has_class_with_rules(graph, frozenset({BOOK})), "only rdf:type types a subject"


def test_only_the_frozen_slots_of_a_subjects_own_class_count_as_written():
    graph = Graph()
    book, other = URIRef(B1), URIRef(B1 + "/parts/other")
    graph.add((book, RDF.type, URIRef(BOOK)))
    graph.add((other, PUBLISHED, Literal("2020-01-01")))  # an untyped subject protects nothing
    graph.add((other, NOTES, Literal("n")))
    graph.add((other, DCTERMS.references, URIRef(CHAPTER)))  # a class as a value types nothing
    assert not writes_frozen(graph, FROZEN), "no typed subject holds a frozen predicate"


@pytest.mark.parametrize("side", ["stored", "new"])
def test_a_subject_on_one_side_only_changes_its_frozen_slots(side):
    part = URIRef(B1 + "/parts/c1")
    graph = Graph().add((part, RDF.type, URIRef(CHAPTER))).add((part, NOTES, Literal("n")))
    sides = (graph, Graph()) if side == "stored" else (Graph(), graph)
    assert changes_frozen(*sides, FROZEN), "a dropped or added part counts"


@pytest.mark.parametrize(
    ("predicate", "protected"), [(PUBLISHED, True), (TITLE, False)], ids=["protected", "open"]
)
def test_the_guard_says_which_predicates_are_protected(predicate, protected):
    guard = CallerGuard(slotted("librarian"), caller(), READER)
    assert guard.protects(str(predicate)) is protected, "for every caller"


def test_an_aggregate_role_reads_every_slot_on_its_aggregate():
    policy = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
    cataloguer = held(role("cataloguer", graph_of(B1)))
    book = VIEW.get_class("Book")
    assert policy.readable_slots(caller(), cataloguer, book, target_iri=B1) is None, (
        "nothing is hidden on the aggregate"
    )


@pytest.mark.parametrize("question", ["hidden_predicates", "frozen_predicates"])
def test_a_relation_role_opens_a_slot_to_the_assignee(question):
    ask = getattr(slotted("reviewer"), question)
    assert ask(caller(), REVIEWING, BOOK, relations=ASSIGNEE) == frozenset(), "open to the assignee"


@pytest.mark.parametrize(
    "stated", [True, False], ids=["the body states the slot", "the body drops it"]
)
def test_a_role_on_the_aggregate_leaves_the_replace_body_as_sent(stated):
    policy = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
    access = held(role("reader"), role("cataloguer", graph_of(B1)))
    stored = stored_book(chapters=0)
    body = Graph() + stored
    if not stated:
        body.remove((None, PUBLISHED, None))
    assert CallerGuard(policy, caller(), access).completed(B1, body, stored) is body, (
        "the caller reads published on b1, so nothing is kept or refused"
    )


def test_a_trusted_replace_is_not_completed():
    guard = CallerGuard(slotted("librarian"), caller(), READER)
    stored = stored_book(chapters=0)
    body = Graph() + stored
    body.remove((None, PUBLISHED, None))
    with guard.trusted("write-rule"):
        assert guard.completed(B1, body, stored) is body, "the toolkit writes for itself"


def test_a_class_named_as_a_value_hides_nothing_of_the_subject():
    graph = Graph()
    other = URIRef(B1 + "/parts/other")
    graph.add((other, RDF.type, URIRef(LIB + "Elsewhere")))
    graph.add((other, DCTERMS.references, URIRef(BOOK)))
    graph.add((other, PUBLISHED, Literal("2020-01-01")))
    seen = CallerGuard(slotted("librarian"), caller(), READER).visible(B1, graph)
    assert (other, PUBLISHED, Literal("2020-01-01")) in seen, "the subject is no Book"


def test_resolved_rules_know_the_class_iris_of_their_schema():
    rules = SlotRules.of([DOCUMENT.slots[0]], VIEW)
    assert rules.class_iri("Book") == BOOK, "the schema view is kept"


@pytest.mark.parametrize(
    ("class_iri", "predicate"),
    [(BOOK, str(TITLE)), (LIB + "Shelf", str(PUBLISHED))],
    ids=["open slot", "class with no rule"],
)
def test_an_unprotected_slot_has_no_rule_name(class_iri, predicate):
    assert SlotRules.of([DOCUMENT.slots[0]], VIEW).slot_name(class_iri, predicate) is None, "none"


def test_rules_that_differ_only_in_readers_are_refused():
    rules = [
        SlotRule(
            class_name=name, slot_name="text", reader_roles=readers, modifier_roles=["librarian"]
        )
        for name, readers in (("Note", []), ("MarginNote", ["reader"]))
    ]
    with pytest.raises(InvalidRoleDefinition, match=r"MarginNote\.text"):
        SlotRules.of(rules, VIEW)


def test_a_default_given_by_a_subclass_refuses_the_rule():
    schema = load_schema(TOY_SCHEMA)
    schema.get_class("MarginNote").slot_usage["text"] = SlotDefinition(
        "text", ifabsent="string(unknown)"
    )
    schema.set_modified()
    rule = SlotRule(
        class_name="Note", slot_name="text", reader_roles=[], modifier_roles=["librarian"]
    )
    with pytest.raises(InvalidRoleDefinition, match="MarginNote"):
        SlotRules.of([rule], schema)


def test_a_policy_under_another_iri_policy_keeps_its_slot_rules():
    resolved = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
    assert resolved.with_iris(DEFAULT_IRIS).has_slot_rules, "resolved rules stay"
    unresolved = AccessPolicy.from_document(DOCUMENT).with_iris(DEFAULT_IRIS)
    assert unresolved.with_slot_rules(VIEW).has_slot_rules, "declared rules stay"


@pytest.mark.spec("rp-access", "Protected slots are declared in the policy file")
@pytest.mark.parametrize(
    "entry", ["published", "{class_name: Book}"], ids=["not a mapping", "invalid"]
)
def test_a_refused_slot_rule_is_named_by_file_and_number(tmp_path, entry):
    path = tmp_path / "policy.yaml"
    path.write_text(f"slots:\n  - {entry}\n", encoding="utf-8")
    with pytest.raises(InvalidRoleDefinition) as raised:
        load_policy(path)
    assert f"{path}: slot rule 1" in str(raised.value), "the message names the file and the entry"
