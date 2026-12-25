"""The graph work behind protected slots, and the fallback without display names (task 5.4)."""

import logging

import pytest
from rdflib import RDF, Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.hidden_statements import without_hidden
from rdf_persistence.access.services.identity import NoIdentity, named_principals
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import IdentityUnavailable
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.testkit.fake_ports import FakeIdentity
from tests.toy import BIBO, book_iri, caller, dune, held, role, toy_mapper
from tests.unit.access.slot_fixtures import DOCUMENT, NOTES, PUBLISHED, VIEW

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

B1 = book_iri(1)
EX = Namespace("https://example.org/ns/ex#")


def reader() -> CallerGuard:
    policy = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
    return CallerGuard(policy, caller(), held(role("reader")))


def test_only_what_a_hidden_pair_leads_to_is_left_out():
    """Subjects no root reaches keep their open links: only the hidden pair of that subject hides."""
    root, orphan, other = EX.root, EX.orphan, EX.other
    gone, open_part, same_predicate = EX.gone, EX.openPart, EX.samePredicate
    graph = Graph()
    for triple in [
        (orphan, EX.secret, gone),
        (orphan, EX.open, open_part),
        (other, EX.secret, same_predicate),
        (gone, EX.value, Literal("g")),
        (open_part, EX.value, Literal("o")),
        (same_predicate, EX.value, Literal("s")),
    ]:
        graph.add(triple)
    kept = without_hidden(graph, [str(root)], {(orphan, EX.secret)})
    assert set(kept.subjects()) == {orphan, other, open_part, same_predicate}, (
        "only the hidden value's part goes"
    )


def test_the_completed_body_keeps_its_name_and_prefixes():
    stored = toy_mapper().to_graph(dune(B1, published="2020-01-01", chapters=0))
    body = Graph(identifier=graph_iri(B1))
    body.bind("ex", EX)
    for triple in stored:
        if triple[1] != PUBLISHED:
            body.add(triple)
    completed = reader().completed(B1, body, stored)
    assert isomorphic(completed, stored), "the hidden value is kept"
    assert completed.identifier == body.identifier, "under the body's name"
    assert ("ex", URIRef(EX)) in set(completed.namespaces()), "with the body's prefixes"


def test_a_part_with_nothing_hidden_may_be_dropped():
    stored = toy_mapper().to_graph(dune(B1))
    chapter = sorted(stored.subjects(RDF.type, URIRef(BIBO + "Chapter")))[0]
    for note in list(stored.objects(chapter, NOTES)):
        stored.remove((note, None, None))
    stored.remove((chapter, NOTES, None))
    guard = reader()
    body = Graph() + guard.visible(B1, stored)
    body.remove((chapter, None, None))
    body.remove((None, None, chapter))
    completed = guard.completed(B1, body, stored)
    assert (chapter, None, None) not in completed, "the chapter is gone"


@pytest.mark.spec(
    "rp-identity",
    "Accounts are administered through the identity port",
    "display names in one call",
)
@pytest.mark.parametrize(
    ("kind", "error"),
    [
        ("unwired", "rdf_persistence.core.domain.exceptions.IdentityNotWired"),
        ("unavailable", "rdf_persistence.core.domain.exceptions.IdentityUnavailable"),
        ("no method", "MissingDisplayNames"),
    ],
    ids=["unwired", "unavailable", "no method"],
)
async def test_the_warning_without_names_says_the_step_and_why(kind, error, caplog):
    if kind == "unavailable":
        port = FakeIdentity([])
        port.on("display_names", IdentityUnavailable("down"))
    else:
        port = NoIdentity() if kind == "unwired" else object()
    with caplog.at_level(logging.WARNING):
        await named_principals(
            port, DEFAULT_IRIS, [str(DEFAULT_IRIS.principal("https://id.example.org", "a1"))]
        )
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert (record.__dict__["rp.step"], record.__dict__["error.type"]) == (
        "display-names",
        error,
    ), "the record is found by its step and its error type"
