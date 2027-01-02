"""Records divided across the provenance and comment activity graphs, on Fuseki and on Oxigraph
(comment-activity-graph D-2, D-4, D-5): the worked examples 1 to 3 of the design, committed through a
session, and what reading the two graphs costs beside reading one (RISK-2)."""

import os
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import PROV
from rdflib.query import Result

from rdf_persistence import Action, VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import (
    AgentCeiling,
    PolicyDocument,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.discussion.domain.generated.rp_discussion import PostReply
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.outbox import Outbox
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.persistence.services.stored_triples import skolemised
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Add,
    Generation,
    Invalidation,
)
from rdf_persistence.provenance.services.activity_ids import ID_PREFIX
from rdf_persistence.provenance.services.provenance import activity_triples
from rdf_persistence.provenance.services.record_placement import placed
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.workflow.domain.generated.rp_workflow import Transition
from tests.integration.store.sessions import (
    ADA,
    BOOK,
    START,
    TENANT,
    Ticker,
    book,
    graph_of,
    keyed_book,
    session_for,
)
from tests.toy import held, role, toy_mapper
from tests.unit.activity_helpers import stored_graph

KEPT = "The record of a commit is kept across the provenance graph and the comment activity graph"
READ = "A record reads the same wherever its statements are kept"
pytestmark = pytest.mark.spec("rp-messages", READ, "the same activities for a consumer", part=True)

PROVENANCE = DEFAULT_IRIS.provenance(TENANT)
COMMENTS = comment_activities(PROVENANCE)
SERVICE = "https://example.org/agents/service"
B1, B2 = book(1), book(2)
C1, C2, C3 = (f"{TENANT}/comments/{uuid.UUID(int=n)}" for n in (1, 2, 3))
# The order of the IRIs is not the order of the commits: ADD, MOVE, REPLY.
REPLY, MOVE, ADD = (f"{ID_PREFIX}{n}c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c001" for n in (1, 2, 3))
WEEK = timedelta(days=7)

RECORDS = 500
WARM_UPS, REPEATS = 3, 9
MOST = 3  # times the reading of the same records whole (RISK-2)

type Records = dict[str, set[Triple]]


@pytest.fixture(params=["fuseki", "oxigraph"])
def store(request: pytest.FixtureRequest) -> Store:
    """Each supported store in turn."""
    return request.getfixturevalue(f"{request.param}_store")


@pytest.fixture
async def databases(store: Store) -> AsyncIterator[tuple[str, str]]:
    """Two fresh databases: for the records divided and for the same records whole."""
    names = (f"t-{uuid.uuid4().hex}", f"t-{uuid.uuid4().hex}")
    for name in names:
        await store.create_dataset(name)
    yield names
    for name in names:
        await store.drop_dataset(name)


def comment(iri: str) -> list[Triple]:
    return [(URIRef(iri), RDF.type, v.ANNOTATION)]


def through_the_service() -> CallerGuard:
    """The guard of a session in which the service agent acts for Ada."""
    actions = [Action.READ, Action.MODIFY]
    policy = AccessPolicy.from_document(
        PolicyDocument(
            roles=[RoleDefinition(role="editor", level=RoleLevel.TENANT, actions=actions)],
            agents=[AgentCeiling(agent=SERVICE, actions=actions)],
        )
    )
    return CallerGuard(
        policy, VerifiedCaller(principal=ADA.id, agent=SERVICE), held(role("editor"))
    )


@pytest.fixture
async def database(store: Store, databases: tuple[str, str]) -> str:
    """The database with the worked examples 3, 2 and 1 committed, in that order."""
    name, served, clock = databases[0], toy_mapper().served, Ticker()
    ada = session_for(store, name, clock=clock)
    async with ada.transaction(served=served(Add(id=ADD))) as transaction:
        await transaction.add_graph(B1, keyed_book(B1, "1"))
    version = (await ada.get_graph(B1))[2]
    move = Transition(id=MOVE, used_resource=B1, transition_comment=C3)
    async with ada.transaction(served=served(move)) as transaction:
        await transaction.replace_graph(B1, keyed_book(B1, "2"), version)
        await transaction.add_graph(C3, comment(C3))
    reply = PostReply(id=REPLY, used_resource=B1, replies_to=C1)
    async with (
        open_session(
            store,
            database=name,
            tenant_iri=TENANT,
            principal=ADA,
            clock=clock,
            guard=through_the_service(),
        ) as session,
        session.transaction(served=served(reply)) as transaction,
    ):
        await transaction.add_graph(C2, comment(C2))
    return name


@pytest.mark.spec("rp-messages", KEPT, "a comment-only record")
@pytest.mark.spec("rp-messages", KEPT, "a mixed record")
@pytest.mark.spec("rp-messages", KEPT, "a record with no comment")
async def test_each_commit_places_its_record_in_the_two_graphs(store, database):
    kept, apart = [await stored_graph(store, g, database) for g in (PROVENANCE, COMMENTS)]
    reply, move, add = (URIRef(i) for i in (REPLY, MOVE, ADD))

    assert set(kept.subjects(RDF.type, v.ACTIVITY)) == {move, add}, "the home of these two"
    assert set(kept.subjects(v.PENDING_SINCE)) == {move, add}, "with their pending marks"
    assert set(apart.subjects(RDF.type, v.ACTIVITY)) == {reply}, "the home of the reply"
    assert set(apart.subjects(v.PENDING_SINCE)) == {reply}, "with its pending mark"
    left = {reply, URIRef(SERVICE), URIRef(C3)} & kept.all_nodes()
    assert not left, "the provenance graph names no comment-only record, its agent or a comment"
    delegation = (URIRef(SERVICE), PROV.actedOnBehalfOf, URIRef(ADA.id))
    assert delegation in apart, "the delegation goes with the reply"
    assert set(apart.predicates(move)) == {v.TRANSITION_COMMENT, v.HAS_GENERATION}, (
        "of the move, only what is about its comment"
    )
    assert add not in apart.all_nodes(), "nothing of a record with no comment"


async def read(outbox: Outbox) -> dict[str, Records]:
    """What each read of the outbox gives, by the name of the read."""
    book_iri, comment_iri = URIRef(B1), URIRef(C3)
    found = {
        "pending": dict(await outbox.pending_activities()),
        "used": await outbox.activities(v.ACTIVITY, v.USED, book_iri),
        "type apart": await outbox.activities(v.POST_REPLY, v.USED, book_iri),
        "entity apart": await outbox.activities(v.ACTIVITY, v.USED, book_iri, entity=comment_iri),
        "book": (await outbox.history(B1, limit=10, offset=0))[0],
        "second of the book": (await outbox.history(B1, limit=1, offset=1))[0],
        "comment": (await outbox.history(C3, limit=10, offset=0))[0],
    }
    return {name: {i: set(g) for i, g in graphs.items()} for name, graphs in found.items()}


async def test_every_read_gives_the_records_as_if_kept_whole(store, database, databases):
    whole = databases[1]
    kept, apart = [await stored_graph(store, g, database) for g in (PROVENANCE, COMMENTS)]
    await store.put_graph(whole, PROVENANCE, kept + apart)

    found = await read(session_for(store, database).outbox)

    assert {name: set(records) for name, records in found.items()} == {
        "pending": {ADD, MOVE, REPLY},
        "used": {MOVE, REPLY},
        "type apart": {REPLY},
        "entity apart": {MOVE},
        "book": {ADD, MOVE},
        "second of the book": {MOVE},
        "comment": {MOVE},
    }, "the records each read selects"
    assert found == await read(session_for(store, whole).outbox), "each record, whole"


@pytest.mark.spec("rp-messages", READ, "a mark relayed twice")
async def test_a_mark_is_replaced_once_in_the_home_graph(store, database):
    outbox = session_for(store, database).outbox
    for iri in (REPLY, REPLY, MOVE):
        await outbox.mark_relayed(iri)

    marks = {
        (graph, str(iri), mark)
        for graph in (PROVENANCE, COMMENTS)
        for iri, mark, _ in await stored_graph(store, graph, database)
        if mark in v.RELAY_PLUMBING
    }
    assert marks == {
        (COMMENTS, REPLY, v.RELAYED_AT),
        (PROVENANCE, MOVE, v.RELAYED_AT),
        (PROVENANCE, ADD, v.PENDING_SINCE),
    }, "one mark for each record, in its home graph"
    resumed = await outbox.relayed_since(REPLY, WEEK, datetime.now(UTC))
    assert [i for i, _ in resumed or []] == [MOVE], "the stream resumes after the reply"


@pytest.mark.spec(
    "rp-messages",
    "A record reads the same wherever its statements are kept",
    "a record offered before it is relayed",
)
async def test_an_offered_activity_stays_pending_and_keeps_its_time_once_relayed(store, database):
    outbox = session_for(store, database).outbox
    for iri in (REPLY, REPLY, MOVE):
        await outbox.mark_offered(iri)
    assert await outbox.offered_activities() == {REPLY, MOVE}, "offered"
    assert {REPLY, MOVE} <= {i for i, _ in await outbox.pending_activities()}, "and still pending"

    async def times() -> set:
        return {
            (graph, str(iri), at)
            for graph in (PROVENANCE, COMMENTS)
            for iri, at in (await stored_graph(store, graph, database)).subject_objects(
                v.RELAYED_AT
            )
        }

    offered = await times()
    assert {(g, i) for g, i, _ in offered} == {(COMMENTS, REPLY), (PROVENANCE, MOVE)}, "one each"
    assert len(offered) == 2, "a second call adds no time"
    await outbox.mark_relayed(REPLY)
    assert await times() == offered, "the time it was offered is kept"
    assert await outbox.offered_activities() == {MOVE}, "the relayed one is no longer pending"


@pytest.mark.spec("rp-messages", READ, "an id taken in the comment activity graph")
async def test_a_commit_under_an_id_taken_in_the_comment_activity_graph_is_refused(store, database):
    before = sorted((await store.export_quads(database)).splitlines())

    with pytest.raises(Conflict, match=REPLY):
        await session_for(store, database).add_graph(
            B2, keyed_book(B2, "3"), served=toy_mapper().served(Add(id=REPLY))
        )

    after = sorted((await store.export_quads(database)).splitlines())
    assert after == before, "nothing is written"


@pytest.mark.spec(
    "rp-sparql-surface",
    "Gated SPARQL offers no comment activity",
    "the graph named in a query",
    part=True,
)
async def test_a_dataset_without_the_comment_activity_graph_holds_no_statement_of_it(
    store, database
):
    async def subjects(pattern: str) -> set:
        body, _ = await store.query_within(
            database,
            f"SELECT ?s WHERE {{ {pattern} }}",
            graphs=[str(PROVENANCE)],
            accept="application/sparql-results+json",
            timeout_seconds=30,
            max_bytes=10**6,
        )
        return {row[0] for row in Result.parse(BytesIO(body), format="json")}

    kept = set((await stored_graph(store, PROVENANCE, database)).subjects())
    assert await subjects("?s ?p ?o") == kept, "the default graph is the provenance graph"
    assert await subjects("GRAPH ?g { ?s ?p ?o }") == kept, "the only named graph too"
    assert not await subjects(f"GRAPH <{COMMENTS}> {{ ?s ?p ?o }}"), "naming the other: no row"


def a_record(n: int) -> list[Triple]:
    """The statements of the n-th record: a reply, a move with a comment or a replaced book."""
    iri, start = f"{ID_PREFIX}{uuid.UUID(int=n)}", START + timedelta(minutes=n)
    about = f"{TENANT}/comments/{uuid.UUID(int=n)}"
    kind, own, entities = [
        (v.POST_REPLY, [(v.REPLIES_TO, C1)], {about: v.ANNOTATION}),
        (v.TRANSITION, [(v.TRANSITION_COMMENT, about)], {B1: BOOK, about: v.ANNOTATION}),
        (v.REPLACE, [], {B1: BOOK}),
    ][n % 3]

    def parts(part, *touched: str) -> list:
        return [
            part(
                activity=iri,
                at_time=start,
                entity=entity,
                entity_class=str(entities[entity]),
                entity_version=f"v{n}",
            )
            for entity in touched
        ]

    activity = Activity(
        id=iri,
        started_at_time=start,
        ended_at_time=start,
        was_associated_with=[ADA.id],
        generations=parts(Generation, *entities),
        invalidations=parts(Invalidation, B1) if B1 in entities else None,
    )
    stated = activity_triples(activity, [v.ACTIVITY, kind])
    stated += [(URIRef(iri), p, URIRef(o)) for p, o in [(v.USED, B1), *own]]
    return skolemised(PROVENANCE, stated)


async def seed(store: Store, divided: str, whole: str) -> None:
    """Store ``RECORDS`` pending records in both databases: divided in the one, whole in the other."""
    kept, apart = list[Triple](), list[Triple]()
    for n in range(RECORDS):
        record = a_record(n)
        halves = placed(record)
        kept += halves.kept
        apart += halves.apart
        mark = (record[0][0], v.PENDING_SINCE, Literal(START + timedelta(minutes=n)))
        (apart if halves.home_is_apart else kept).append(mark)
    await store.put_graph(divided, PROVENANCE, graph_of(kept))
    await store.put_graph(divided, COMMENTS, graph_of(apart))
    await store.put_graph(whole, PROVENANCE, graph_of(kept + apart))


async def history(outbox: Outbox) -> int:
    return (await outbox.history(B1, limit=RECORDS, offset=0))[1]


async def pending(outbox: Outbox) -> int:
    return len(await outbox.pending_activities())


async def test_reading_two_graphs_costs_at_most_three_times_reading_one(
    store, databases, request, capsys
):
    await seed(store, *databases)
    outboxes = [session_for(store, name).outbox for name in databases]
    about_the_book = sum(n % 3 != 0 for n in range(RECORDS))
    factors = {}
    for run, expected in ((history, about_the_book), (pending, RECORDS)):
        best = [float("inf"), float("inf")]
        for repeat in range(WARM_UPS + REPEATS):
            for i, outbox in enumerate(outboxes):  # alternated, so the machine's load falls on both
                started = time.perf_counter()
                found = await run(outbox)
                spent = time.perf_counter() - started
                assert found == expected, "each read gives every record it selects"
                if repeat >= WARM_UPS:
                    best[i] = min(best[i], spent)
        divided, whole = best
        factors[run.__name__] = divided / whole
        with capsys.disabled():
            print(
                f"\nRISK-2 {request.node.name} {run.__name__}: divided {divided * 1000:.1f} ms, "
                f"whole {whole * 1000:.1f} ms, factor {divided / whole:.2f}, "
                f"load {os.getloadavg()[0]:.1f}"
            )
    assert max(factors.values()) <= MOST, f"times the reading of whole records: {factors}"
