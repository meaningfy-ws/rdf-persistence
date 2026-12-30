"""An activity id is one id across the provenance and comment activity graphs (D-4, INV-5)."""

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import comment_activities, graph_iri
from rdf_persistence.persistence.services.write_request import ID_TAKEN, RECORDED
from rdf_persistence.provenance.domain.generated.rp_provenance import Add
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import toy_mapper
from tests.unit.activity_helpers import B1, B2, PROVENANCE, X, book, opened, stored_records

pytestmark = pytest.mark.spec(
    "rp-messages",
    "A record reads the same wherever its statements are kept",
    "an id taken in the comment activity graph",
)

COMMENTS = comment_activities(PROVENANCE)
ELSEWHERE = graph_iri(B2)  # a graph of no records


async def holding(store: FakeStore, graph: URIRef) -> None:
    """Store the activity ``X`` in ``graph``."""
    held = Graph()
    held.add((URIRef(X), RDF.type, v.ACTIVITY))
    await store.put_graph(FAKE_DATABASE, graph, held)


async def quads(store: FakeStore) -> set[bytes]:
    return set((await store.export_quads(FAKE_DATABASE)).splitlines())


@pytest.mark.parametrize(
    ("graph", "expected"),
    [(COMMENTS, True), (PROVENANCE, True), (ELSEWHERE, False)],
    ids=["comment-activities", "provenance", "elsewhere"],
)
async def test_an_id_is_looked_for_in_the_two_graphs_of_records(store, graph, expected):
    await holding(store, graph)
    known = {"provenance": term(PROVENANCE), "id": term(URIRef(X))}

    taken = await store.query(FAKE_DATABASE, fill(ID_TAKEN, **known))
    recorded = await store.query(
        FAKE_DATABASE,
        fill(f"ASK {{ {RECORDED} }}", activity_class=term(v.ACTIVITY), **known),
    )

    assert taken.askAnswer is expected, "whether the id is taken"
    assert recorded.askAnswer is expected, "whether the activity is recorded"


async def test_a_commit_under_an_id_taken_in_the_comment_activity_graph_is_refused(store):
    await holding(store, COMMENTS)
    before = await quads(store)
    async with opened(store) as session:
        with pytest.raises(Conflict, match=X):
            await session.add_graph(B1, book(B1), served=toy_mapper().served(Add(id=X)))

    assert await quads(store) == before, "nothing is written"


async def test_a_commit_under_an_id_named_in_another_graph_is_recorded(store):
    await holding(store, ELSEWHERE)
    async with opened(store) as session:
        await session.add_graph(B1, book(B1), served=toy_mapper().served(Add(id=X)))

    assert (URIRef(X), RDF.type, v.ACTIVITY) in await stored_records(store), "the id was free"
