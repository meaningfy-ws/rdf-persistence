"""Session.root_texts: the smallest literal a root states with a predicate, for many roots in one query (D-2)."""

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.testkit import FakeStore, fake_session
from tests.toy import TENANT, book_iri, dune, toy_mapper

pytestmark = pytest.mark.spec("rp-service-api", "The router serves an aggregate's referrers")

LABEL = URIRef("https://example.org/ns/library#label")


async def put(session, iri: str, *values) -> None:
    triples = [*toy_mapper().to_triples(dune(iri)), *((URIRef(iri), LABEL, o) for o in values)]
    await session.add_graph(iri, triples)


async def test_many_iris_are_answered_by_one_query():
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT) as session:
        await put(session, book_iri(1), Literal("Dune"))
        await put(session, book_iri(2), Literal("Emma"))
        before = len(store.sent("query"))
        found = await session.root_texts([book_iri(1), book_iri(2), book_iri(1)], LABEL)
        sent = len(store.sent("query")) - before
    assert found == {book_iri(1): "Dune", book_iri(2): "Emma"}, "each root's text, a repeat once"
    assert sent == 1, "one query for all the IRIs"


async def test_no_iri_sends_no_query():
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT) as session:
        before = len(store.sent("query"))
        assert await session.root_texts([], LABEL) == {}, "no IRI, no text"
        assert len(store.sent("query")) == before, "and no query sent"


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        pytest.param([Literal("b"), Literal("a")], {book_iri(1): "a"}, id="the-smallest-of-two"),
        pytest.param(
            [URIRef("https://example.org/x"), Literal("z")],
            {book_iri(1): "z"},
            id="a-non-literal-is-ignored",
        ),
        pytest.param([URIRef("https://example.org/x")], {}, id="no-literal-is-no-key"),
    ],
)
async def test_the_text_of_a_root_follows_its_literal_values(values, expected):
    async with fake_session(tenant_iri=TENANT) as session:
        await put(session, book_iri(1), *values)
        found = await session.root_texts([book_iri(1)], LABEL)
    assert found == expected, "the lexically smallest literal; others add nothing"


async def test_an_absent_iri_is_not_a_key():
    async with fake_session(tenant_iri=TENANT) as session:
        await put(session, book_iri(1), Literal("Dune"))
        found = await session.root_texts([book_iri(1), book_iri(9)], LABEL)
    assert list(found) == [book_iri(1)], "nothing stored at book 9, so no key"
