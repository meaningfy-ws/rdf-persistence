"""What the session refuses before it reaches the store (no network), and ``head_graph`` (fake store)."""

import httpx
import pytest
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound, PersistenceError
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services.vocabulary import VERSION
from rdf_persistence.testkit.fake_store import FakeStore
from tests.toy import DATABASE, ban, book_iri, caller, graph_of, held, role
from tests.toy import TENANT as TOY_TENANT
from tests.unit.access.slot_fixtures import BOOK, POLICY, PUBLISHED, TITLE

pytestmark = pytest.mark.spec("rp-iri-policy", "Only IRIs the policy would mint are accepted")

TENANT = "http://example.org/libraries/6f1c"
ME = Principal(id="http://example.org/people/me")


def unreachable(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"the session reached the store with {request.url}")


@pytest.fixture
async def store():
    async with FusekiStore(
        "http://fuseki.test", "u", "p", transport=httpx.MockTransport(unreachable)
    ) as s:
        yield s


OUTSIDE = "http://example.org/libraries/other-tenant/books/1"


@pytest.mark.parametrize(
    ("method", "arguments"),
    [
        ("get_graph", (OUTSIDE,)),
        ("add_graph", (OUTSIDE, [])),
        ("replace_graph", (OUTSIDE, [], "v")),
        ("remove", (OUTSIDE, "v")),
    ],
)
async def test_an_iri_outside_the_tenant_is_refused_before_any_request(store, method, arguments):
    async with open_session(store, database="db", tenant_iri=TENANT, principal=ME) as session:
        with pytest.raises(ValueError, match="not an aggregate IRI of the tenant"):
            await getattr(session, method)(*arguments)


HEAD = pytest.mark.spec("rp-service-api", "A collection filter is joined inside the listing query")
B1 = book_iri(1)
PART = URIRef("http://purl.org/dc/terms/hasPart")
MEMBERS = [URIRef(book_iri(n)) for n in range(2, 1002)]


def book_graph(*values: URIRef | Literal, slot: URIRef = PART) -> Graph:
    graph = Graph()
    graph.add((graph_iri(B1), VERSION, Literal("v1")))
    graph.add((URIRef(B1), RDF.type, URIRef(BOOK)))
    graph.add((URIRef(B1), TITLE, Literal("Dune")))
    for value in values:
        graph.add((URIRef(B1), slot, value))
    return graph


async def head_and_whole(stored: Graph, sample: URIRef = PART, guard: CallerGuard | None = None):
    """What ``head_graph`` and ``get_graph`` answer of ``stored``, the graph of b1."""
    fake = FakeStore()
    await fake.create_dataset(DATABASE)
    await fake.put_graph(DATABASE, graph_iri(B1), stored)
    async with open_session(
        fake, database=DATABASE, tenant_iri=TOY_TENANT, principal=ME, guard=guard
    ) as session:
        return await session.head_graph(B1, sample=sample), await session.get_graph(B1)


@HEAD
@pytest.mark.parametrize(
    "values",
    [MEMBERS, [*MEMBERS[:500], Literal("loose"), *MEMBERS[500:]], []],
    ids=["iris", "one literal", "none"],
)
async def test_head_graph_holds_every_statement_but_one_sample_of_the_slot(values) -> None:
    (head, name, version), (whole, *_) = await head_and_whole(book_graph(*values))
    sampled = list(head.objects(URIRef(B1), PART))
    literals = [v for v in values if isinstance(v, Literal)]
    assert len(sampled) == min(1, len(values)), "at most one statement of the sampled slot"
    assert set(sampled) <= set(literals or values), "a literal first, if the store holds one"
    others = {t for t in whole if t[1] != PART}
    assert {t for t in head if t[1] != PART} == others, "every other statement"
    assert (name, version) == (graph_iri(B1), "v1"), "the graph IRI and version of get_graph"


@HEAD
async def test_head_graph_leaves_out_a_protected_slot_as_get_graph_does() -> None:
    stored = book_graph(Literal("2020-01-01"), slot=PUBLISHED)
    reader = CallerGuard(POLICY, caller(), held(role("reader")))
    (head, *_), (whole, *_) = await head_and_whole(stored, sample=PUBLISHED, guard=reader)
    assert not list(head.objects(URIRef(B1), PUBLISHED)), "the reader sees no sample"
    assert set(head) == set(whole), "what get_graph shows"


@HEAD
async def test_head_graph_of_an_aggregate_with_no_graph_raises_not_found() -> None:
    fake = FakeStore()
    await fake.create_dataset(DATABASE)
    async with open_session(
        fake, database=DATABASE, tenant_iri=TOY_TENANT, principal=ME
    ) as session:
        with pytest.raises(NotFound, match="no graph"):
            await session.head_graph(B1, sample=PART)


@pytest.mark.spec("rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API")
async def test_get_graphs_answers_for_each_iri_what_get_graph_does_in_one_query() -> None:
    fake = FakeStore()
    await fake.create_dataset(DATABASE)
    b2, hidden, missing = book_iri(2), book_iri(3), book_iri(4)
    for iri in (B1, b2, hidden):
        stored = Graph()
        stored.add((graph_iri(iri), VERSION, Literal(f"v of {iri}")))
        stored.add((URIRef(iri), RDF.type, URIRef(BOOK)))
        stored.add((URIRef(iri), PUBLISHED, Literal("2020-01-01")))
        await fake.put_graph(DATABASE, graph_iri(iri), stored)
    # a cataloguer reads the protected slot, here on b1 only
    access = held(
        role("reader"),
        role("cataloguer", graph_of(B1)),
        bans=[ban(Action.READ, graph_of(hidden))],
    )
    asked = [B1, b2, hidden, missing, OUTSIDE]
    async with open_session(
        fake,
        database=DATABASE,
        tenant_iri=TOY_TENANT,
        principal=ME,
        guard=CallerGuard(POLICY, caller(), access),
    ) as session:
        one_by_one: dict[str, object] = {}
        for iri in asked:
            try:
                one_by_one[iri] = await session.get_graph(iri)
            except PersistenceError as error:
                one_by_one[iri] = error
        before = len(fake.sent("query"))
        together = await session.get_graphs(asked)
        assert len(fake.sent("query")) - before == 1, "one query for all"
        assert await session.get_graphs([OUTSIDE]), "its error"
        assert len(fake.sent("query")) - before == 1, "nothing readable asks no store"
    assert one_by_one.keys() == together.keys(), "each IRI has its answer"
    for iri, expected in one_by_one.items():
        found = together[iri]
        if isinstance(expected, PersistenceError):
            assert (type(found), str(found)) == (type(expected), str(expected)), iri
        else:
            (graph, *rest), (whole, *others) = found, expected
            assert (set(graph), rest) == (set(whole), others), iri
    assert [type(together[i]) for i in (hidden, missing)] == [Forbidden, NotFound], "the premise"
    assert (URIRef(B1), PUBLISHED, None) in together[B1][0], "its cataloguer reads the slot"
    assert (URIRef(b2), PUBLISHED, None) not in together[b2][0], "a reader does not"
