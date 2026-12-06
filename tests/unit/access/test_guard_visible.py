"""The guard's filtered read (fine-grained-access D-4, DD-2, DD-11): ``visible`` and ``refuses_predicate``."""

from pathlib import Path

import pytest
from rdflib import RDF, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.vocabulary import VERSION
from tests.toy import BIBO, TOY_SCHEMA, book_iri, caller, dune, held, role, toy_mapper

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
B1 = book_iri(1)
BOOK = BIBO + "Book"
CHAPTER = BIBO + "Chapter"
PUBLISHED = URIRef("http://purl.org/dc/terms/issued")
TITLE = URIRef("http://purl.org/dc/terms/title")
NOTES = URIRef("https://example.org/ns/library#note")

VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")
POLICY = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
OPEN_POLICY = AccessPolicy.from_document(
    DOCUMENT.model_copy(update={"slots": None})
).with_slot_rules(VIEW)
READER = held(role("reader"))
CATALOGUER = held(role("cataloguer"))
LIBRARIAN = held(role("librarian"))


def stored_graph() -> Graph:
    """What a session reads of b1: the book, its chapters and notes, and the version tracked in its graph."""
    graph = toy_mapper().to_graph(dune(B1, published="2020-01-01"))
    graph.add((graph_iri(B1), VERSION, Literal("v1")))
    return graph


def guard(access=READER, policy: AccessPolicy = POLICY) -> CallerGuard:
    return CallerGuard(policy, caller(), access)


@pytest.mark.parametrize(
    ("access", "sees"),
    [(READER, False), (CATALOGUER, True), (LIBRARIAN, True)],
    ids=["reader", "cataloguer", "librarian"],
)
def test_a_protected_slot_is_left_out_for_a_caller_without_its_roles(access, sees) -> None:
    """TC-1.3-1, -3: ``published`` is hidden from a reader; a reader of the slot sees the graph as stored."""
    stored = stored_graph()
    seen = guard(access).visible(B1, stored)
    assert bool(list(seen.triples((None, PUBLISHED, None)))) is sees, "the published triple"
    assert (URIRef(B1), RDF.type, URIRef(BOOK)) in seen, "the book itself stays"


def test_a_hidden_slot_takes_its_owned_parts_with_it() -> None:
    """TC-1.3-2: a reader sees no ``notes`` link and nothing the notes state; the chapters stay."""
    stored = stored_graph()
    notes = set(stored.objects(None, NOTES))
    assert notes, "the fixture has notes to hide"
    seen = guard().visible(B1, stored)
    assert not list(seen.triples((None, NOTES, None))), "no notes link"
    assert all(not list(seen.triples((n, None, None))) for n in notes), "no triple of a note"
    chapters = set(stored.subjects(RDF.type, URIRef(CHAPTER)))
    assert chapters, "the fixture has chapters"
    assert all((c, RDF.type, URIRef(CHAPTER)) in seen for c in chapters), "chapters stay"
    assert isomorphic(guard(LIBRARIAN).visible(B1, stored), stored), "a librarian sees the notes"


def test_the_version_and_bookkeeping_are_kept() -> None:
    """TC-1.3-7 at the guard: the tracking statements of the graph IRI are the same for every reader."""
    stored = stored_graph()
    tracked = set(stored.triples((graph_iri(B1), None, None)))
    assert tracked, "the fixture tracks a version"
    for access in (READER, LIBRARIAN):
        seen = guard(access).visible(B1, stored)
        assert tracked <= set(seen), "the tracking triples stay"


def test_a_policy_without_slot_rules_returns_the_same_graph() -> None:
    """TC-1.3-4: nothing is copied, nothing is looked at."""
    stored = stored_graph()
    assert guard(policy=OPEN_POLICY).visible(B1, stored) is stored, "the same Graph object"


def test_a_policy_with_unresolved_slot_rules_refuses_the_read() -> None:
    """F-3: fail closed, rather than return the graph with every protected slot in it."""
    with pytest.raises(InvalidRoleDefinition, match="with_slot_rules"):
        guard(policy=AccessPolicy.from_document(DOCUMENT)).visible(B1, stored_graph())


def test_a_trusted_block_sees_everything() -> None:
    """TC-1.3-5: inside ``trusted`` the toolkit reads for itself."""
    stored = stored_graph()
    reader = guard()
    assert reader.visible(B1, stored) is not stored, "outside the block the graph is filtered"
    with reader.trusted("write-rule"):
        assert reader.visible(B1, stored) is stored, "inside it, the stored graph"


def test_the_application_guard_hides_every_protected_slot() -> None:
    """The application has no access record to hold a role with: it fails closed."""
    stored = stored_graph()
    seen = CallerGuard.application(POLICY, caller()).visible(B1, stored)
    assert not list(seen.triples((None, PUBLISHED, None))), "published is hidden"
    assert not list(seen.triples((None, NOTES, None))), "notes are hidden"


@pytest.mark.parametrize(
    ("access", "classes", "predicate", "refused"),
    [
        (READER, [BOOK], PUBLISHED, True),
        (LIBRARIAN, [BOOK], PUBLISHED, False),
        (READER, [BOOK], TITLE, False),
        (READER, [BOOK, CHAPTER], NOTES, True),
        (READER, [BOOK], NOTES, False),
        (READER, [], PUBLISHED, False),
    ],
    ids=["reader hidden", "librarian reads", "open slot", "any class", "other class", "no class"],
)
def test_a_predicate_is_refused_when_hidden_in_any_class(
    access, classes, predicate, refused
) -> None:
    """``refuses_predicate``: tenant roles, no target; task 1.4 asks it for filters and sorts."""
    assert guard(access).refuses_predicate(classes, str(predicate)) is refused, "the answer"
