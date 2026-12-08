"""The commit check on protected slots (fine-grained-access D-6, DD-21): ``CallerGuard.require_commit`` on triples."""

import pytest
from rdflib import DCTERMS, RDF, Graph, Literal, URIRef

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)
from tests.toy import BIBO, book_iri, caller, dune, graph_of, held, role, toy_mapper
from tests.unit.access.slot_fixtures import DOCUMENT, NOTES, PUBLISHED, VIEW

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

B1 = book_iri(1)
CHAPTER = URIRef(BIBO + "Chapter")
POLICY = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
RELATION_POLICY = AccessPolicy.from_document(
    DOCUMENT.model_copy(
        update={
            "roles": [
                *DOCUMENT.roles,
                RoleDefinition(
                    role="reviewer",
                    level=RoleLevel.TENANT,
                    actions=[Action.READ, Action.MODIFY],
                    relation=RelationCondition.ASSIGNEE,
                ),
            ]
        }
    )
).with_slot_rules(VIEW)
CATALOGUER = held(role("cataloguer"))
LIBRARIAN = held(role("librarian"))
EDITOR_OF_B1 = held(role("reader"), role("editor", graph_of(B1)))
STORED = toy_mapper().to_graph(dune(B1, published="2020-01-01"))  # parts get random IRIs: one copy


class CountingReader:
    """A fake of the stored reader: answers ``STORED`` and counts the reads."""

    def __init__(self) -> None:
        self.reads = 0

    async def __call__(self, root: str) -> Graph:
        self.reads += 1
        return STORED


def unchanged() -> Graph:
    return Graph() + STORED


def republished() -> Graph:
    graph = Graph()
    for s, p, o in STORED:
        graph.add((s, p, Literal("2021-01-01", datatype=o.datatype) if p == PUBLISHED else o))
    return graph


def without_notes() -> Graph:
    graph = Graph()
    for triple in STORED:
        if triple[1] != NOTES:
            graph.add(triple)
    return graph


def with_chapters_reminted() -> Graph:
    """The same book whose chapters have new IRIs, the notes moved onto them."""
    renamed = Graph()
    chapters = set(STORED.subjects(RDF.type, CHAPTER))
    for s, p, o in STORED:
        renamed.add((URIRef(f"{s}-new") if s in chapters else s, p, o))
    return renamed


def with_an_open_slot_changed() -> Graph:
    """The stored book with one more statement on an open slot: no frozen slot moves."""
    graph = Graph() + STORED
    graph.add((URIRef(B1), DCTERMS.references, Literal("another work")))
    return graph


def elsewhere() -> Graph:
    graph = Graph()
    graph.add((URIRef(B1), RDF.type, URIRef("https://example.org/ns/library#Elsewhere")))
    return graph


class CountingAssignees:
    """A fake of the assignees reader: nobody is assigned, and the reads are counted."""

    def __init__(self) -> None:
        self.reads = 0

    async def __call__(self, root: str) -> frozenset[str]:
        self.reads += 1
        return frozenset()


def guard(access, stored: CountingReader | None, assignees=None, policy=POLICY) -> CallerGuard:
    return CallerGuard(policy, caller(), access, assignees=assignees, stored=stored)


def change(kind: ChangeKind, triples: Graph | None) -> CommitChange:
    return CommitChange(root=B1, kind=kind, triples=triples)


CASES = [
    ("TC-2.2-1", CATALOGUER, ChangeKind.REPLACED, republished, False),
    ("TC-2.2-2", CATALOGUER, ChangeKind.REPLACED, unchanged, True),
    ("TC-2.2-3", CATALOGUER, ChangeKind.CREATED, unchanged, False),
    ("TC-2.2-4", EDITOR_OF_B1, ChangeKind.REPLACED, without_notes, False),
    ("TC-2.2-7", EDITOR_OF_B1, ChangeKind.REPLACED, with_chapters_reminted, False),
    ("TC-2.2-8", LIBRARIAN, ChangeKind.REPLACED, without_notes, True),
    ("TC-2.2-9", EDITOR_OF_B1, ChangeKind.REPLACED, with_an_open_slot_changed, True),
]


@pytest.mark.parametrize(
    ("access", "kind", "new", "passes"), [c[1:] for c in CASES], ids=[c[0] for c in CASES]
)
async def test_a_commit_may_not_change_a_slot_frozen_for_the_caller(
    access, kind, new, passes
) -> None:
    """A created root may not write a frozen slot; a replaced one may not change it (subject union)."""
    attempt = guard(access, CountingReader())
    if passes:
        await attempt.require_commit([change(kind, new())])
        return
    with pytest.raises(Forbidden) as refused:
        await attempt.require_commit([change(kind, new())])
    assert str(refused.value) == "modify is not permitted", "the refusal names the action"
    assert B1 not in str(refused.value), "and never an IRI"


async def test_a_removal_needs_no_slot_check() -> None:
    """TC-2.2-5: a librarian removes b1; no triples, no stored read."""
    stored = CountingReader()
    await guard(LIBRARIAN, stored).require_commit([change(ChangeKind.REMOVED, None)])
    assert stored.reads == 0, "a removal reads nothing"


@pytest.mark.parametrize(
    "triples", [elsewhere, lambda: None], ids=["no class with rules", "no triples"]
)
async def test_a_change_the_slot_check_does_not_cover_reads_nothing_stored(triples) -> None:
    """TC-2.2-6, DD-21: without a class with rules, or without triples, the stored graph is not read."""
    stored, assignees = CountingReader(), CountingAssignees()
    reviewer = held(
        role("cataloguer"), role("reviewer")
    )  # modifies on its own, and holds a relation role
    await guard(reviewer, stored, assignees, RELATION_POLICY).require_commit(
        [change(ChangeKind.REPLACED, triples())]
    )
    assert stored.reads == 0, "zero stored reads"
    assert assignees.reads == 0, "zero assignee reads"


@pytest.mark.parametrize(
    ("access", "passes"), [(CATALOGUER, False), (LIBRARIAN, True)], ids=["frozen", "nothing frozen"]
)
async def test_a_guard_without_a_stored_reader_refuses_only_what_it_cannot_compare(
    access, passes
) -> None:
    """Built without the kit, a guard refuses a replace it must compare (fail closed), and no other."""
    attempt = guard(access, None).require_commit([change(ChangeKind.REPLACED, without_notes())])
    if passes:
        await attempt
        return
    with pytest.raises(Forbidden):
        await attempt
