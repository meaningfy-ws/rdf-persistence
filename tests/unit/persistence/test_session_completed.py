"""``Session.completed``: a replace body keeps what its caller may not read (fine-grained-access D-5, DD-16 to DD-19).

b1 is stored in system reach with a published date and one chapter owning one note; the callers are the
slots policy file's: a reader with ``editor`` on b1 reads neither ``published`` nor ``notes``.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from rdflib import DCTERMS, RDF, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.access.services.body_completion import not_a_part_message
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import Forbidden, InvalidBody, NotFound
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.toy import TOY_SCHEMA, book_iri, caller, dune, graph_of, held, role, toy_mapper
from tests.unit.persistence.dependent_helpers import opened

pytestmark = pytest.mark.spec(
    "rp-access",
    "Writes keep hidden slots and refuse changes to frozen ones",
    "a replace without the hidden slot keeps it",
)

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
B1 = book_iri(1)
B2 = book_iri(2)
NOTES = URIRef("https://example.org/ns/library#note")
NOTE = URIRef("https://example.org/ns/library#Note")
CHAPTER = URIRef("http://purl.org/ontology/bibo/Chapter")
VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")
POLICY = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
OPEN_POLICY = AccessPolicy.from_document(DOCUMENT.model_copy(update={"slots": None}))
EDITOR = held(role("reader"), role("editor", graph_of(B1)))
OUTSIDER = held()
LIBRARIAN = held(role("librarian"))


def guard_of(access, policy: AccessPolicy = POLICY) -> CallerGuard:
    return CallerGuard(policy, caller(), access)


def session_of(store: FakeStore, guard: CallerGuard | None = None):
    return opened(store, listings=Listings(VIEW), guard=guard)


@pytest.fixture
async def stored(store: FakeStore) -> Graph:
    """b1 as stored, system reach: the whole graph, hidden slots and the tracking statements."""
    async with session_of(store) as session:
        await session.add_graph(
            B1, toy_mapper().to_triples(dune(B1, published="2020-01-01", chapters=1))
        )
        return (await session.stored_graph(B1))[0]


def seen_by_editor(stored: Graph) -> Graph:
    """The editor's view of b1, as a client would send it back: no ``published``, no notes, no note."""
    return guard_of(EDITOR).visible(B1, stored)


def chapter_of(stored: Graph) -> URIRef:
    (chapter,) = stored.subjects(RDF.type, CHAPTER)
    assert isinstance(chapter, URIRef)
    return chapter


def with_notes(stored: Graph) -> Graph:
    """The editor's view with a note slot stated on the chapter."""
    body = seen_by_editor(stored)
    body.add((chapter_of(stored), NOTES, URIRef(f"{B1}/parts/new-note")))
    return body


def reminted(stored: Graph) -> Graph:
    """The editor's view with its chapter sent under a new IRI (no id given, so one is minted)."""
    old, new = chapter_of(stored), URIRef(f"{B1}/parts/reminted")
    body = Graph()
    for s, p, o in seen_by_editor(stored):
        body.add((new if s == old else s, p, new if o == old else o))
    return body


def naming_hidden_part(stored: Graph) -> Graph:
    """The editor's view that also names the note, a part it cannot see."""
    body = seen_by_editor(stored)
    (note,) = stored.subjects(RDF.type, NOTE)
    body.add((note, RDF.type, NOTE))
    body.add((note, URIRef("http://schema.org/text"), Literal("mine")))
    return body


async def completed(store: FakeStore, access, body: Graph, iri: str = B1, policy=POLICY) -> Graph:
    async with session_of(store, guard_of(access, policy)) as session:
        return await session.completed(iri, body)


async def test_the_editors_body_without_the_hidden_slots_gets_them_back(
    store: FakeStore, stored: Graph
) -> None:
    """TC-2.1-1: the stored ``published``, the chapter's notes link and the note's own triples return."""
    body = seen_by_editor(stored)
    assert not isomorphic(body, stored), "the view lacks something to give back"

    result = await completed(store, EDITOR, body)

    assert isomorphic(result, stored), "the completed body is the stored aggregate"


@pytest.mark.parametrize(
    ("access", "build", "refusal", "message"),
    [
        pytest.param(
            EDITOR,
            with_notes,
            Forbidden,
            "modify is not permitted",
            id="TC-2.1-2-body-states-notes",
        ),
        pytest.param(
            EDITOR, reminted, Forbidden, "modify is not permitted", id="TC-2.1-3-chapter-reminted"
        ),
        pytest.param(OUTSIDER, with_notes, NotFound, None, id="TC-2.1-4-outsider"),
    ],
)
async def test_a_body_that_touches_what_the_caller_cannot_see_is_refused(
    store: FakeStore,
    stored: Graph,
    access,
    build: Callable[[Graph], Graph],
    refusal: type[Exception],
    message: str | None,
) -> None:
    """TC-2.1-2, -3, -4: a hidden slot stated, a part dropped or re-minted, an outsider (404 before any slot)."""
    with pytest.raises(refusal) as raised:
        await completed(store, access, build(stored))
    if message is not None:
        assert message in str(raised.value), "the refusal says what it must and no more"


async def test_a_body_naming_a_hidden_part_is_refused_as_a_foreign_part_is(
    store: FakeStore, stored: Graph
) -> None:
    """TC-2.1-9: the same ``InvalidBody`` message as a part the aggregate does not store, so no IRI is confirmed."""
    (note,) = stored.subjects(RDF.type, NOTE)
    with pytest.raises(InvalidBody) as raised:
        await completed(store, EDITOR, naming_hidden_part(stored))
    assert str(raised.value) == not_a_part_message(note, B1), "the message of a foreign part"


@pytest.mark.parametrize("host", ["root", "chapter"])
async def test_an_open_slot_pointed_at_a_hidden_part_is_refused_as_a_foreign_part_is(
    store: FakeStore, stored: Graph, host: str
) -> None:
    """TC-2.1-10: a body object naming a hidden part is refused as TC-2.1-9, or the part would be re-attached and read."""
    (note,) = stored.subjects(RDF.type, NOTE)
    body = seen_by_editor(stored)
    body.add((URIRef(B1) if host == "root" else chapter_of(stored), DCTERMS.references, note))
    with pytest.raises(InvalidBody) as raised:
        await completed(store, EDITOR, body)
    assert str(raised.value) == not_a_part_message(note, B1), "the message of a foreign part"


async def test_a_new_iri_is_completed_by_nothing(store: FakeStore) -> None:
    """TC-2.1-5: nothing is stored, the caller holds ``modify`` on the tenant: the body comes back as it is."""
    body = toy_mapper().to_graph(dune(B2, chapters=1))
    result = await completed(store, LIBRARIAN, body, iri=B2)
    assert result is body, "the same body"


@pytest.mark.parametrize("mode", ["unguarded", "trusted", "no-slot-rules"])
async def test_the_body_comes_back_as_it_is_without_a_check(
    store: FakeStore, stored: Graph, mode: str
) -> None:
    """TC-2.1-6: no guard, a trusted block, or a policy without slot rules."""
    body = seen_by_editor(stored)
    if mode == "unguarded":
        async with session_of(store) as session:
            result = await session.completed(B1, body)
    elif mode == "trusted":
        guard = guard_of(EDITOR)
        async with session_of(store, guard) as session:
            with guard.trusted("test"):
                result = await session.completed(B1, body)
    else:
        result = await completed(store, EDITOR, body, policy=OPEN_POLICY)
    assert result is body, "the same body"
