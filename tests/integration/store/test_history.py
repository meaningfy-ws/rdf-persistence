"""``Outbox.history`` against a real Fuseki: the activities that touched one aggregate (model-extension D-6)."""

import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import URIRef

from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.store import result_rows
from rdf_persistence.schema.services import vocabulary as v
from tests.integration.store.sessions import TENANT, book, session_for, title

pytestmark = pytest.mark.spec("rp-service-api", "An aggregate's history is served in PROV-O")

B1 = book(1)
RECORDS = comment_activities(DEFAULT_IRIS.provenance(TENANT))  # B1 has no class
STARTS = "SELECT ?a ?t WHERE { GRAPH $records { ?a $started ?t } }"
MARKED = "ASK { GRAPH $records { ?a $pending ?since } }"


@pytest.fixture
async def database(store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    yield name
    await store.drop_dataset(name)


@pytest.fixture
async def session(store, database) -> Session:
    return session_for(store, database)


@pytest.fixture
async def by_start(session, store, database) -> list[str]:
    """B1 added and replaced twice; the ids of its three activities, oldest first."""
    version = await session.add_graph(B1, title(B1, "one"))
    version = await session.replace_graph(B1, title(B1, "two"), version)
    await session.replace_graph(B1, title(B1, "three"), version)
    text = fill(STARTS, records=term(RECORDS), started=term(v.ACTIVITY_STARTED))
    rows = result_rows(await store.query(database, text))
    return [str(r.a) for r in sorted(rows, key=lambda r: r.t.toPython())]


async def test_history_holds_the_three_activities_and_counts_them(session, by_start):
    # TC-2.1-1
    graphs, selected = await session.outbox.history(B1, limit=10, offset=0)
    assert sorted(graphs) == sorted(by_start), "one graph per activity of B1"
    assert selected == 3, "the number the inner query selected"


async def test_history_pages_in_start_order(session, by_start):
    # TC-2.1-2
    graphs, selected = await session.outbox.history(B1, limit=1, offset=1)
    assert list(graphs) == [by_start[1]], "the first replace only"
    assert selected == 1, "one activity selected"


async def test_history_leaves_out_the_relay_marks(session, store, database, by_start):
    # TC-2.1-4: the commits left pending marks in the store; the history shows none
    marked = fill(MARKED, records=term(RECORDS), pending=term(v.PENDING_SINCE))
    assert (await store.query(database, marked)).askAnswer, "the store holds relay marks"
    graphs, _ = await session.outbox.history(B1, limit=10, offset=0)
    predicates = {p for g in graphs.values() for p in g.predicates()}
    assert URIRef(v.PENDING_SINCE) not in predicates, "no relay mark in the history"
