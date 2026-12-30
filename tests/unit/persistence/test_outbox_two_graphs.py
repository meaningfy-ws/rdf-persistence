"""``Outbox`` over records divided across the provenance and comment activity graphs (D-5, INV-3).

Every read is compared with the same records kept whole in the provenance graph.
"""

from datetime import UTC, datetime, timedelta

import pytest
from rdflib import Graph, Literal, URIRef

from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.persistence.services.stored_triples import skolemised
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Generation,
    Invalidation,
)
from rdf_persistence.provenance.services.provenance import activity_triples
from rdf_persistence.provenance.services.record_placement import placed
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import ADA
from tests.unit.activity_helpers import B1, BOOK, PROVENANCE, opened, stored_graph

REQUIREMENT = "A record reads the same wherever its statements are kept"
pytestmark = pytest.mark.spec(
    "rp-messages", REQUIREMENT, "the same activities for a consumer", part=True
)

COMMENTS = comment_activities(PROVENANCE)
SERVICE = "https://example.org/service"
C1, C2, C3 = (f"https://example.org/comment/{n}" for n in (1, 2, 3))
# The order of the IRIs is not the order of the starts.
REMOVAL, MOVE, ADD, REPLY, JOINED = (
    f"urn:uuid:{n}c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c001" for n in range(1, 6)
)
T0 = datetime(2026, 11, 14, 10, tzinfo=UTC)
NOW, WEEK = datetime(2026, 11, 16, tzinfo=UTC), timedelta(days=7)

type Record = list[Triple]


def record(
    iri: str,
    start: int | None,
    *,
    made: tuple[str, ...] = (),
    ended: tuple[str, ...] = (),
    types: tuple[URIRef, ...] = (),
    own: tuple[tuple[URIRef, str], ...] = (),
    agent: str | None = None,
) -> Record:
    """The stored statements of one record; ``start`` in minutes, none for a record with no start."""

    def parts(kind, entities):
        return [
            kind(
                activity=iri,
                at_time=T0,
                entity=e,
                entity_class=str(BOOK if e == B1 else v.ANNOTATION),
                entity_version="v",
            )
            for e in entities
        ] or None

    activity = Activity(
        id=iri,
        started_at_time=T0 + timedelta(minutes=start or 0),
        ended_at_time=T0,
        was_associated_with=[ADA, *([agent] if agent else [])],
        service_agent=agent,
        generations=parts(Generation, made),
        invalidations=parts(Invalidation, ended),
    )
    stated = activity_triples(activity, [v.ACTIVITY, *types], principal=ADA)
    stated += [(URIRef(iri), p, URIRef(o)) for p, o in own]
    return [
        t for t in skolemised(PROVENANCE, stated) if start is not None or t[1] != v.ACTIVITY_STARTED
    ]


RECORDS = {
    ADD: record(ADD, 5, made=(B1,), types=(v.ADD,)),
    MOVE: record(  # worked example 2; it starts when ADD does
        MOVE,
        5,
        made=(B1, C1),
        ended=(B1,),
        types=(v.TRANSITION,),
        own=((v.USED, B1), (v.TRANSITION_COMMENT, C1)),
    ),
    REPLY: record(  # worked example 1
        REPLY,
        6,
        made=(C2,),
        types=(v.POST_REPLY,),
        own=((v.USED, B1), (v.REPLIES_TO, C1)),
        agent=SERVICE,
    ),
    JOINED: record(  # worked example 4
        JOINED,
        None,
        made=(B1, C3),
        ended=(B1,),
        types=(v.POST_REPLY,),
        own=((v.USED, B1), (v.REPLIES_TO, C1)),
    ),
    REMOVAL: record(REMOVAL, 7, ended=(C1,), types=(v.REMOVE,)),
}


async def seeded(*, divided: bool, mark: URIRef = v.PENDING_SINCE) -> FakeStore:
    """A store holding ``RECORDS``, each with ``mark`` in its home graph, one minute after another."""
    graphs = {PROVENANCE: Graph(), COMMENTS: Graph()}
    for minute, (iri, triples) in enumerate(RECORDS.items()):
        halves = placed(triples)
        kept, apart = (halves.kept, halves.apart) if divided else (triples, [])
        home = COMMENTS if divided and halves.home_is_apart else PROVENANCE
        for graph, half in ((PROVENANCE, kept), (COMMENTS, apart)):
            for triple in half:
                graphs[graph].add(triple)
        graphs[home].add((URIRef(iri), mark, Literal(T0 + timedelta(minutes=minute))))
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    for graph, held in graphs.items():
        if held:
            await store.put_graph(FAKE_DATABASE, graph, held)
    return store


def recorded(*iris: str) -> dict[str, set[Triple]]:
    """What a reader must give of ``iris``: each activity's own statements and those of its parts."""
    links = (v.HAS_GENERATION, v.HAS_INVALIDATION)
    found = {}
    for iri in iris:
        nodes = {URIRef(iri)} | {o for _, p, o in RECORDS[iri] if p in links}
        found[iri] = {t for t in RECORDS[iri] if t[0] in nodes}
    return found


LAYOUTS = pytest.mark.parametrize("divided", [False, True], ids=["whole", "divided"])


@LAYOUTS
@pytest.mark.parametrize(
    ("type_iri", "predicate", "obj", "entity", "expected"),
    [
        pytest.param(v.ACTIVITY, v.USED, B1, None, (MOVE, REPLY, JOINED), id="any record"),
        pytest.param(v.TRANSITION, v.TRANSITION_COMMENT, C1, None, (MOVE,), id="statement apart"),
        pytest.param(v.POST_REPLY, v.USED, B1, None, (REPLY, JOINED), id="type apart"),
        pytest.param(v.ACTIVITY, v.USED, B1, C1, (MOVE,), id="generation apart"),
        pytest.param(v.ACTIVITY, v.USED, B1, B1, (MOVE, JOINED), id="generation kept"),
    ],
)
async def test_activities_gives_each_record_whole(
    divided, type_iri, predicate, obj, entity, expected
):
    async with opened(await seeded(divided=divided)) as session:
        found = await session.outbox.activities(
            type_iri, predicate, URIRef(obj), entity=URIRef(entity) if entity else None
        )

    assert {i: set(g) for i, g in found.items()} == recorded(*expected), "each record, whole"


@LAYOUTS
async def test_pending_activities_gives_each_record_once_and_whole(divided):
    async with opened(await seeded(divided=divided)) as session:
        found = await session.outbox.pending_activities()

    assert [i for i, _ in found] == list(RECORDS), "once each, in the order of the marks"
    assert {i: set(g) for i, g in found} == recorded(*RECORDS), "each record, whole"


@LAYOUTS
async def test_relayed_since_gives_each_record_once_and_whole(divided):
    async with opened(await seeded(divided=divided, mark=v.RELAYED_AT)) as session:
        found = await session.outbox.relayed_since(ADD, WEEK, NOW)

    assert found is not None, "the named activity is found"
    later = [i for i in RECORDS if i != ADD]
    assert [i for i, _ in found] == later, "once each, in the order of the marks"
    assert {i: set(g) for i, g in found} == recorded(*later), "each record, whole"


@LAYOUTS
@pytest.mark.parametrize(
    ("entity", "limit", "offset", "expected"),
    [
        # no start first, then by start, then by IRI
        pytest.param(B1, 1, 0, (JOINED,), id="book, first"),
        pytest.param(B1, 1, 1, (MOVE,), id="book, second"),
        pytest.param(B1, 1, 2, (ADD,), id="book, third"),
        pytest.param(B1, 2, 1, (MOVE, ADD), id="book, a page of two"),
        pytest.param(B1, 10, 0, (JOINED, MOVE, ADD), id="book, all"),
        pytest.param(C1, 1, 0, (MOVE,), id="comment, first"),
        pytest.param(C1, 1, 1, (REMOVAL,), id="comment, second"),
        pytest.param(C1, 10, 0, (MOVE, REMOVAL), id="comment, all"),
    ],
)
async def test_a_page_of_the_history_counts_whole_records(divided, entity, limit, offset, expected):
    async with opened(await seeded(divided=divided)) as session:
        found, selected = await session.outbox.history(entity, limit=limit, offset=offset)

    assert {i: set(g) for i, g in found.items()} == recorded(*expected), "each record, whole"
    assert selected == len(expected), "the page counts records"


@pytest.mark.spec("rp-messages", REQUIREMENT, "a mark relayed twice")
@pytest.mark.parametrize("mark", [v.RELAYED_AT, v.PUBLICATION_FAILED], ids=["relayed", "failed"])
@pytest.mark.parametrize(
    ("divided", "iri", "home"),
    [
        pytest.param(True, REPLY, COMMENTS, id="comment-only"),
        pytest.param(True, MOVE, PROVENANCE, id="mixed"),
        pytest.param(False, REPLY, PROVENANCE, id="comment-only-kept-whole"),
    ],
)
async def test_a_mark_is_replaced_in_the_home_graph_only(divided, iri, home, mark):
    store = await seeded(divided=divided)
    async with opened(store) as session:
        outbox = session.outbox
        set_mark = outbox.mark_relayed if mark == v.RELAYED_AT else outbox.mark_failed

        await set_mark(iri)
        once = {g: await stored_graph(store, g) for g in (PROVENANCE, COMMENTS)}
        await set_mark(iri)
        twice = {g: await stored_graph(store, g) for g in (PROVENANCE, COMMENTS)}

    marks = [
        (g, p) for g in once for p in v.RELAY_PLUMBING for _ in once[g].objects(URIRef(iri), p)
    ]
    assert marks == [(home, mark)], "one mark, in the home graph"
    assert {g: set(t) for g, t in twice.items()} == {g: set(t) for g, t in once.items()}, (
        "a second call changes nothing"
    )


async def test_the_time_a_comment_only_record_was_relayed_reads_back():
    async with opened(await seeded(divided=True)) as session:
        await session.outbox.mark_relayed(REPLY)
        await session.outbox.mark_relayed(MOVE)

        found = await session.outbox.relayed_since(REPLY, WEEK, datetime.now(UTC))

    assert found is not None, "the record's own mark anchors the resume"
    assert [i for i, _ in found] == [MOVE], "the one relayed after it"
