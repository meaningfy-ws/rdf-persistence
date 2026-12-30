"""A commit writes its record across the provenance and comment activity graphs (D-2 to D-4, INV-2),
and an activity id is one id across the two (INV-5)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.discussion.domain.generated.rp_discussion import PostReply
from rdf_persistence.iris.domain.layout import comment_activities, graph_iri
from rdf_persistence.persistence.services.write_request import ID_TAKEN, RECORDED
from rdf_persistence.provenance.domain.generated.rp_provenance import Add, Replace
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.fixtures.library.domain.generated.books import Genre
from tests.toy import ADA, ROLES, dune, role, toy_mapper
from tests.unit.activity_helpers import (
    B1,
    B2,
    BOOK,
    PROVENANCE,
    X,
    book,
    opened,
    stored_graph,
    stored_records,
)
from tests.unit.collaboration.collaboration_data import (
    T0,
    collab,
    comments_on,
    go,
    put,
    regenre,
    version,
)
from tests.unit.collaboration.collaboration_data import before as before_call
from tests.unit.collaboration.collaboration_data import opened as library_session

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


KEPT = "The record of a commit is kept across the provenance graph and the comment activity graph"
RULES = AccessRules(load_role_definitions(ROLES))


@pytest.fixture
async def ada(store: FakeStore) -> AsyncIterator[Collaboration]:
    """Ada, a librarian, on a tenant with the book ``B1``."""
    async with library_session(store, {"t": T0}, ADA, RULES) as session:
        await put(session, dune(B1, chapters=1))
        yield collab(RULES, session, ADA, role("librarian"))


@dataclass(frozen=True)
class Written:
    """What one commit added to the provenance graph and to the comment activity graph."""

    kept: Graph
    apart: Graph
    request: str

    @property
    def record(self) -> list[str]:
        """The operations of the request that store the record: those with the pending mark."""
        return [o for o in self.request.split(";\n") if str(v.PENDING_SINCE) in o]


@asynccontextmanager
async def one_commit(store: FakeStore) -> AsyncIterator[list[Written]]:
    """Put what the block's one commit wrote in the list it gives."""
    before = [await stored_graph(store, g) for g in (PROVENANCE, COMMENTS)]
    sent, found = len(store.sent("update")), list[Written]()
    yield found
    kept, apart = [
        await stored_graph(store, g) - old
        for g, old in zip((PROVENANCE, COMMENTS), before, strict=True)
    ]
    [request] = store.sent("update")[sent:]  # one update request per commit
    found.append(Written(kept, apart, request))


def the_activity(home: Graph) -> URIRef:
    [activity] = home.subjects(RDF.type, v.ACTIVITY)
    return activity


def entities(graph: Graph, link: URIRef) -> set[str]:
    """What the parts linked by ``link`` are about, where one graph holds the link and the part."""
    return {str(e) for part in graph.objects(None, link) for e in graph.objects(part, v.ENTITY)}


def assert_no_comment(kept: Graph, apart: Graph, comment: str) -> None:
    """The provenance graph refers neither to the comment nor to its part (INV-2)."""
    [part] = apart.subjects(v.ENTITY, URIRef(comment))
    for node in (part, URIRef(comment)):
        assert (node, None, None) not in kept, f"{node} is no subject"
        assert (None, None, node) not in kept, f"{node} is no object"


@pytest.mark.spec("rp-messages", KEPT, "a comment-only record")
async def test_the_record_of_a_comment_is_kept_in_the_comment_activity_graph(store, ada):
    async with one_commit(store) as commits:
        comment = await ada.comment(B1, "x")
    [written] = commits

    assert not written.kept, "the provenance graph holds no statement of the record"
    activity = the_activity(written.apart)
    assert set(written.apart.predicates(activity)) == {
        RDF.type,
        v.ACTIVITY_STARTED,
        v.ACTIVITY_ENDED,
        v.ASSOCIATED_WITH,
        v.USED,
        v.HAS_GENERATION,
        v.PENDING_SINCE,
    }, "the comment activity graph holds the whole activity and its pending mark"
    assert entities(written.apart, v.HAS_GENERATION) == {comment}, "and the comment's part"
    assert f"GRAPH <{PROVENANCE}>" not in written.record[0], "an empty half has no block"


@pytest.mark.spec("rp-messages", KEPT, "a mixed record")
async def test_the_record_of_a_move_with_a_comment_is_divided(store, ada):
    async with one_commit(store) as commits:
        await go(ada, ada.session, "in_review", comment="x")
    [written], [comment] = commits, await comments_on(ada.session, B1)
    kept, apart = written.kept, written.apart

    activity = the_activity(kept)
    assert (activity, RDF.type, v.TRANSITION) in kept, "the move stays"
    assert entities(kept, v.HAS_GENERATION) == entities(kept, v.HAS_INVALIDATION) == {B1}
    assert_no_comment(kept, apart, comment)
    assert (None, v.TRANSITION_COMMENT, None) not in kept, "nor is a comment stated"
    assert set(apart.predicates(activity)) == {v.TRANSITION_COMMENT, v.HAS_GENERATION}, (
        "the comment's statements alone, with no second mark"
    )
    assert (activity, v.PENDING_SINCE, None) in kept, "the mark is in the home graph"
    [insert] = written.record
    assert insert.count("INSERT") == 1, "one INSERT stores the record"
    assert f"GRAPH <{COMMENTS}>" in insert, "in both graphs"


@pytest.mark.spec("rp-messages", KEPT, "a comment command in a transaction that replaces a book")
@pytest.mark.spec("rp-messages", KEPT, "a comment command whose transaction stores no comment")
@pytest.mark.parametrize("stores", [True, False], ids=["with-its-comment", "with-no-comment"])
async def test_the_record_of_a_reply_that_joins_a_replacement_is_divided(store, ada, stores):
    first = await ada.comment(B1, "x")
    command = toy_mapper().served(PostReply(id=X, used_resource=B1, replies_to=first))
    held = await version(ada.session, B1)
    async with (
        one_commit(store) as commits,
        ada.session.transaction(served=command) as transaction,
    ):
        await transaction.replace_graph(B1, book(B1), held)
        if stores:
            reply = await ada.comment(B1, "y", reply_to=first, transaction=transaction)
    [written] = commits
    kept, apart, activity = written.kept, written.apart, URIRef(X)

    assert the_activity(kept) == activity, "the provenance graph is the home graph"
    assert entities(kept, v.HAS_GENERATION) == entities(kept, v.HAS_INVALIDATION) == {B1}
    if stores:
        assert_no_comment(kept, apart, reply)
    assert set(kept.objects(activity, RDF.type)) == {v.ACTIVITY}, "no type of the command stays"
    said = {(p, o) for p, o in apart.predicate_objects(activity) if p != v.HAS_GENERATION}
    assert said == {
        (RDF.type, v.POST_REPLY),
        (RDF.type, v.POST_COMMENT),
        (v.REPLIES_TO, URIRef(first)),
        (v.USED, URIRef(B1)),
    }, "the types,what it replies to and the book it was about are kept apart"
    assert not {v.REPLIES_TO, v.USED} & set(kept.predicates(activity)), "and are not stated twice"


@pytest.mark.spec("rp-messages", KEPT, "a record with no comment")
async def test_the_record_of_a_replacement_is_kept_in_the_provenance_graph(store, ada):
    held = await version(ada.session, B1)
    async with one_commit(store) as commits:
        await ada.session.replace_graph(B1, book(B1), held)
    [written] = commits

    assert (the_activity(written.kept), v.PENDING_SINCE, None) in written.kept, "the whole record"
    assert not written.apart, "the comment activity graph holds nothing"
    assert f"GRAPH <{COMMENTS}>" not in written.record[0], "an empty half has no block"


@pytest.mark.spec(
    "rp-messages",
    "A record reads the same wherever its statements are kept",
    "the same activities for a consumer",
    part=True,
)
@pytest.mark.parametrize("becomes", [v.ANNOTATION, BOOK], ids=["annotation", "book"])
async def test_a_replacement_that_changes_the_class_reads_back_whole(store, becomes):  # INV-3
    """One entity has a part of each class in one record; each part still names it."""
    was = BOOK if becomes == v.ANNOTATION else v.ANNOTATION
    root = URIRef(B1)
    async with opened(store) as session:
        held = await session.add_graph(B1, [(root, RDF.type, was)])
        async with session.transaction(served=toy_mapper().served(Replace(id=X))) as transaction:
            await transaction.replace_graph(B1, [(root, RDF.type, becomes)], held)
        found, _ = await session.outbox.history(B1, limit=10, offset=0)

    graph = found[X]
    parts = {
        o for link in (v.HAS_GENERATION, v.HAS_INVALIDATION) for o in graph.objects(None, link)
    }
    assert len(parts) == 2, "the new version and the old one"
    unnamed = {part for part in parts if (part, v.ENTITY, root) not in graph}
    assert not unnamed, "each part names its entity"


@pytest.mark.spec("rp-messages", KEPT, "a refused commit")
async def test_a_refused_move_leaves_its_record_in_neither_graph(store, ada):
    before_call(store, "update", lambda: regenre(store, B1, Genre.POETRY))
    with pytest.raises(Conflict):
        await go(ada, ada.session, "in_review", comment="x")

    assert (None, RDF.type, v.TRANSITION) not in await stored_records(store), "no move"
    assert not await stored_graph(store, COMMENTS), "and nothing about its comment"
