"""The gated call (gated-sparql-graphql D-4): the dataset it builds, who it admits, what it answers."""

import json
import threading
from collections.abc import AsyncIterator
from dataclasses import dataclass

import anyio
import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, SKOS, Dataset, Graph, Literal, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
    Visibility,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.domain.generated.rp_tenancy import Grant, TenantState
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import SparqlSettings
from rdf_persistence.api.services import gated_sparql
from rdf_persistence.api.services.gated_sparql import (
    EMPTY_GRAPH,
    GatedSparql,
    served_predicates,
)
from rdf_persistence.core.domain.client_query_text import EXTENSION_NAMESPACES
from rdf_persistence.core.domain.exceptions import (
    Forbidden,
    NotAcceptable,
    QueryRefused,
    StoreUnavailable,
)
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.media import TURTLE
from rdf_persistence.discussion.domain.generated.rp_discussion import PostReply
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.migration_runner import migrate_database
from rdf_persistence.testkit import FakeStore
from tests.scene import Scene
from tests.toy import TENANT, dune, graph_of, toy_mapper
from tests.toy_service import ADA, DUNE_BODY, TENANT_BODY, ToyService, principal_of
from tests.unit.activity_helpers import PROVENANCE
from tests.unit.activity_records import ADD, C1, C2, C3, MOVE, REMOVAL, REPLY
from tests.unit.collaboration.collaboration_data import OA, RP, annotation, stored, version
from tests.unit.migrations.comment_activity_fixture import STORED, TOOLKIT, at_version_three

ANSWERS = "A gated SPARQL endpoint answers from the graphs the caller may read"
CHECKED = "Gated SPARQL runs only a checked subset of queries"
BOUNDED = "Gated SPARQL bounds what a query costs"

pytestmark = pytest.mark.spec("rp-sparql-surface", ANSWERS, "an editor queries every book")

RESULTS = "application/sparql-results+json"
BOOKS = "SELECT ?s WHERE { ?s a ?t }"
EVERYTHING = "SELECT * WHERE { ?s ?p ?o }"
RP_NS = "https://meaningfy.ws/ns/rdf-persistence#"
RELAY = ("pendingSince", "relayedAt", "publicationFailed")


class WaitingStore(FakeStore):
    """A ``FakeStore`` whose ``query_within`` waits for ``release`` once ``block`` is set."""

    def __init__(self) -> None:
        super().__init__()
        self.block = False
        self.started = anyio.Event()
        self.release = anyio.Event()

    async def query_within(self, *args, **kwargs):
        if self.block:
            self.started.set()
            await self.release.wait()
        return await super().query_within(*args, **kwargs)


@dataclass
class World:
    """The toy tenant of design.md's worked example 1: books b1, b2, b3 and the editor ``ada``."""

    toy: ToyService
    scene: Scene
    store: WaitingStore
    books: list[str]
    caller: VerifiedCaller
    access: CallerAccess

    @property
    def sparql(self) -> GatedSparql:
        return self.toy.kit.sparql

    def gated(self, **settings: int) -> GatedSparql:
        """A gated call over the kit's parts with other settings."""
        kit = self.toy.kit
        return GatedSparql(
            kit.tenancy,
            kit.iris,
            SparqlSettings(**settings),
            kit.sparql.served_predicates,
            kit.sparql.targets,
        )

    @property
    def provenance(self) -> str:
        return str(self.toy.kit.iris.provenance(self.scene.tenant_iri))

    def graphs(self, *books: str) -> list[str]:
        return [graph_of(b) for b in books]


@pytest.fixture
async def world() -> AsyncIterator[World]:
    store = WaitingStore()
    toy = ToyService(store=store)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        books = [scene.book_iri]
        for _ in range(2):
            made = await http.post(
                f"{scene.tenant}/books", json=DUNE_BODY, headers=scene.headers(ADA)
            )
            books.append(made.json()["id"])
        checked = await toy.kit.require(
            scene.headers(ADA)["Authorization"], scene.tenant.rsplit("/", 1)[1], Action.READ
        )
        yield World(toy, scene, store, books, toy.kit.caller_of(checked), checked.caller_access)


def everything(world: World) -> Visibility:
    return Visibility(tenant_readable=True, hidden=[])


async def test_dataset_is_the_book_graphs_and_provenance_sorted(world: World) -> None:  # TC-1.5-1
    graphs = await world.sparql.dataset(world.scene.tenant_iri, everything(world))
    assert graphs == sorted([*world.graphs(*world.books), world.provenance]), (
        "the three book graphs and the provenance graph, no registry or meta graph"
    )


@pytest.mark.spec("rp-sparql-surface", ANSWERS, "a hidden book is not in the dataset")
async def test_dataset_leaves_out_a_hidden_book_and_the_provenance(
    world: World,
) -> None:  # TC-1.5-2
    hidden = Visibility(tenant_readable=True, hidden=world.graphs(world.books[0]))
    graphs = await world.sparql.dataset(world.scene.tenant_iri, hidden)
    assert graphs == sorted(world.graphs(*world.books[1:])), "b2 and b3 only, no provenance"


@pytest.mark.spec("rp-sparql-surface", ANSWERS, "a hidden book is not in the dataset")
@pytest.mark.spec("rp-sparql-surface", ANSWERS, "a second graph listed for a book")
async def test_dataset_leaves_out_the_second_graph_of_a_hidden_book(world: World) -> None:
    """Only the own graph is offered, the book hidden or not; an import can bring the second graph."""
    kit, tenant = world.toy.kit, world.scene.tenant_iri
    book = URIRef(world.books[0])
    second = URIRef(graph_of(str(kit.iris.mint_aggregate(tenant, "book", "books"))))
    registry = URIRef(str(kit.iris.registry(tenant)))
    kind = URIRef(str(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]))
    quads = Dataset()
    for cls in sorted(world.sparql.targets):
        quads.add((book, RDF.type, URIRef(cls), quads.graph(second)))
    quads.add((second, v.REGISTRY_KIND, kind, quads.graph(registry)))
    quads.add((second, v.REGISTRY_OWNED_BY, book, quads.graph(registry)))
    await world.store.import_quads(
        kit.tenancy.database_of(tenant), quads.serialize(format="nquads").encode()
    )
    shown = await world.sparql.dataset(tenant, everything(world))
    assert shown == sorted([*world.graphs(*world.books), world.provenance]), (
        "each book's own graph and the provenance graph"
    )
    hidden = Visibility(tenant_readable=True, hidden=world.graphs(world.books[0]))
    graphs = await world.sparql.dataset(tenant, hidden)
    assert graphs == sorted(world.graphs(*world.books[1:])), "b2 and b3 only"


async def test_dataset_of_an_empty_tenant_is_the_no_graph(world: World) -> None:  # TC-1.5-3
    made = await world.scene.http.post(
        "/libraries", json=TENANT_BODY, headers=world.scene.headers(ADA)
    )
    graphs = await world.sparql.dataset(made.json()["id"], everything(world))
    assert graphs == [EMPTY_GRAPH], "never the whole database"


@pytest.mark.spec("rp-sparql-surface", BOUNDED, "a limit")
async def test_dataset_past_max_graphs_is_refused(world: World) -> None:  # TC-1.5-4
    with pytest.raises(QueryRefused, match="more than 2 readable aggregates"):
        await world.gated(max_graphs=2).dataset(world.scene.tenant_iri, everything(world))


@pytest.mark.spec("rp-sparql-surface", ANSWERS, "comments stay with their audience")
async def test_dataset_leaves_out_comments_and_a_reply(world: World) -> None:  # TC-1.5-12
    kit, tenant = world.toy.kit, world.scene.tenant_iri
    comment, reply = (
        str(kit.iris.mint_aggregate(tenant, "rp-comment", "rp-comments")) for _ in "ab"
    )
    async with kit.session(tenant, ADA) as session:
        await session.add_graph(
            comment,
            annotation(
                comment,
                (v.HAS_TARGET, URIRef(world.books[0])),
                (OA.bodyValue, Literal("secret")),
                (RP.audience, Literal("librarian")),
            ),
        )
        await session.add_graph(reply, annotation(reply, (v.HAS_TARGET, URIRef(comment))))
        assert sorted(await stored(session, comment, reply)) == sorted([comment, reply]), (
            "both are registered"
        )
    graphs = await world.sparql.dataset(tenant, everything(world))
    assert graphs == sorted([*world.graphs(*world.books), world.provenance]), (
        "the book graphs and provenance; no comment graph"
    )


NO_ACTIVITY = "Gated SPARQL offers no comment activity"
SHOWS_NOTHING_HIDDEN = "Gated SPARQL shows nothing the HTTP API hides"


async def seeded_comment_activities(world: World) -> str:
    """The test tenant's comment activity graph, holding one statement."""
    graph = str(comment_activities(world.provenance))
    quads = Dataset()
    quads.add((URIRef("urn:uuid:a"), RDF.type, v.ENTITY_CLASS, quads.graph(URIRef(graph))))
    database = world.toy.kit.tenancy.database_of(world.scene.tenant_iri)
    await world.store.import_quads(database, quads.serialize(format="nquads").encode())
    held = await world.store.query(database, f"ASK {{ GRAPH <{graph}> {{ ?s ?p ?o }} }}")
    assert held.askAnswer, "seeded, so an empty answer below means not offered"
    return graph


def visibility_of(world: World, who: str) -> Visibility:
    if who == "nothing-hidden":
        return everything(world)
    if who == "one-hidden":
        return Visibility(tenant_readable=True, hidden=world.graphs(world.books[0]))
    return world.toy.kit.policy.visible_graphs(*one_grant(world))


CALLERS = ["nothing-hidden", "one-hidden", "grant-on-one-aggregate"]


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "the graph named in a query")
@pytest.mark.parametrize("who", CALLERS)
async def test_no_caller_is_offered_the_comment_activity_graph(world: World, who: str) -> None:
    graph = await seeded_comment_activities(world)
    visibility = visibility_of(world, who)
    assert graph not in await world.sparql.dataset(world.scene.tenant_iri, visibility), (
        "not in the dataset"
    )
    text = f"SELECT ?s WHERE {{ GRAPH <{graph}> {{ ?s a ?o }} }}"
    body, _ = await world.sparql.answer(world.access, visibility, text, None)
    assert json.loads(body)["results"]["bindings"] == [], "naming the graph gives no row"


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "the graph named with FROM")
@pytest.mark.parametrize("who", CALLERS)
async def test_from_the_comment_activity_graph_is_refused(world: World, who: str) -> None:
    graph = await seeded_comment_activities(world)
    text = f"SELECT ?s FROM <{graph}> WHERE {{ ?s a ?o }}"
    with pytest.raises(QueryRefused, match="the service names the dataset"):
        await world.sparql.answer(world.access, visibility_of(world, who), text, None)


@dataclass
class Discussed:
    """The commits of ``discussed``: each comment, each comment-only activity, and the move."""

    comments: set[str]
    activities: set[str]
    move: str


async def discussed(world: World) -> Discussed:
    """Post a comment for everyone and a reply, remove a comment, move a book with a comment, and
    reply in a transaction that also replaces a book."""
    scene, kit = world.scene, world.toy.kit
    ada, book = scene.headers(ADA), scene.book_iri

    async def post(text: str, **slots: str) -> str:
        body = {"body_value": text, **slots}
        made = await scene.http.post(f"{scene.book}/comments", json=body, headers=ada)
        assert made.status_code == 201, made.text
        return made.json()["id"]

    first = await post("one")
    comments = {first, await post("two", replies_to=first), removed := await post("three")}
    tenant_id = scene.tenant.rsplit("/", 1)[1]
    checked = await kit.require(ada["Authorization"], tenant_id, Action.MODIFY)
    async with kit.collaboration(checked) as collaboration:
        session = collaboration.session
        await session.remove(removed, await version(session, removed))
        reply = PostReply(id=new_activity_id(), used_resource=book, replies_to=first)
        async with session.transaction(served=toy_mapper().served(reply)) as transaction:
            triples = toy_mapper().to_triples(dune(book))
            await transaction.replace_graph(book, triples, await version(session, book))
            await collaboration.comment(book, "four", reply_to=first, transaction=transaction)
        await collaboration.transition(
            book, "in_review", if_version=await version(session, book), comment="five"
        )
        comments |= {comment.id for comment in await collaboration.thread(book)}
        [move] = await session.outbox.activities(v.TRANSITION, v.USED, URIRef(book))
        waiting = await session.outbox.pending_activities()
    assert len(comments) == 5, "five comments were posted"
    on_comments = {
        iri
        for iri, record in waiting
        if {str(e) for e in record.objects(None, v.ENTITY)} <= comments
    }
    assert len(on_comments) == 4, "three posts and a removal are about comments alone"
    return Discussed(comments, on_comments, str(move))


async def answered(world: World, visibility: Visibility) -> set[str]:
    """Every subject and object that a query over any one stored and served predicate finds."""
    database = world.toy.kit.tenancy.database_of(world.scene.tenant_iri)
    quads = Dataset()
    quads.parse(data=await world.store.export_quads(database), format="nquads")
    stored_predicates = {str(p) for _, p, _, _ in quads.quads()}
    found = set()
    for predicate in sorted(stored_predicates & world.sparql.served_predicates):
        text = f"SELECT ?s ?o WHERE {{ ?s <{predicate}> ?o }}"
        body, _ = await world.sparql.answer(world.access, visibility, text, None)
        for row in json.loads(body)["results"]["bindings"]:
            found |= {row["s"]["value"], row["o"]["value"]}
    return found


@pytest.mark.spec("rp-sparql-surface", SHOWS_NOTHING_HIDDEN, "no answer names a comment")
@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a posted comment")
@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a reply")
@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a removed comment")
@pytest.mark.parametrize("who", CALLERS)
async def test_no_answer_names_a_comment_or_an_activity_on_one(world: World, who: str) -> None:
    done = await discussed(world)
    found = await answered(world, visibility_of(world, who))
    assert found & set(world.books), "the answers hold the books this caller reads"
    assert not found & done.comments, "no answer holds a comment's IRI"
    assert not found & done.activities, "nor an activity on comments alone"


@pytest.mark.spec("rp-sparql-surface", SHOWS_NOTHING_HIDDEN, "no answer names a comment")
async def test_a_migrated_tenant_answers_as_one_whose_records_are_new(world: World) -> None:
    """Probe of D-7 (INV-4): the stored records of the migration's fixture, brought from 3 to 4."""
    kit, tenant = world.toy.kit, world.scene.tenant_iri
    database, stamps = kit.tenancy.database_of(tenant), kit.tenancy.stamps_graph
    quads = Dataset()
    for triple in at_version_three(STORED).graph(PROVENANCE):
        moved = (URIRef(t.replace(TENANT, tenant)) if isinstance(t, URIRef) else t for t in triple)
        quads.graph(URIRef(world.provenance)).add(tuple(moved))
    await world.store.import_quads(database, quads.serialize(format="nquads").encode())
    schema, version = f"<{TOOLKIT[0][0]}>", f"<{v.DATA_SCHEMA_VERSION}>"
    await world.store.update(
        database,
        f"DELETE WHERE {{ GRAPH <{stamps}> {{ {schema} {version} ?any }} }} ; "
        f'INSERT DATA {{ GRAPH <{stamps}> {{ {schema} {version} "3" }} }}',
    )
    assert await migrate_database(world.store, database, TOOLKIT, stamps), "it was at version 3"

    found = await answered(world, everything(world))
    assert {ADD, MOVE} <= found, "the activities on books are answered"
    assert not found & {C1, C2, C3}, "no answer holds a comment's IRI"
    assert not found & {REPLY, REMOVAL}, "nor an activity on comments alone"


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a move stored with a comment")
async def test_a_move_is_found_without_its_comment(world: World) -> None:
    done = await discussed(world)

    async def objects(predicate: URIRef) -> list[str]:
        text = f"SELECT ?e WHERE {{ <{done.move}> <{predicate}> ?part . ?part <{v.ENTITY}> ?e }}"
        body, _ = await world.sparql.answer(world.access, everything(world), text, None)
        return [row["e"]["value"] for row in json.loads(body)["results"]["bindings"]]

    book = [world.scene.book_iri]
    assert await objects(v.HAS_GENERATION) == book, "the book's generation alone"
    assert await objects(v.HAS_INVALIDATION) == book, "the book's invalidation"
    text = f"SELECT ?c WHERE {{ <{done.move}> <{v.TRANSITION_COMMENT}> ?c }}"
    body, _ = await world.sparql.answer(world.access, everything(world), text, None)
    assert json.loads(body)["results"]["bindings"] == [], "the move names no comment"


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a reply")
async def test_a_reply_that_joins_a_replacement_is_found_by_neither_type_nor_book(
    world: World,
) -> None:
    done = await discussed(world)

    async def found(pattern: str) -> set[str]:
        text = f"SELECT ?a WHERE {{ ?a {pattern} }}"
        body, _ = await world.sparql.answer(world.access, everything(world), text, None)
        return {row["a"]["value"] for row in json.loads(body)["results"]["bindings"]}

    assert await found(f"a <{v.POST_REPLY}>") == set(), "no activity is typed a reply"
    assert await found(f"<{v.USED}> <{world.scene.book_iri}>") == {done.move}, (
        "of the activities about the book, the move alone"
    )


async def nodes_of(world: World) -> dict[str, set[str]]:
    """Per stored graph of the tenant, every subject and object its statements have."""
    quads = Dataset()
    database = world.toy.kit.tenancy.database_of(world.scene.tenant_iri)
    quads.parse(data=await world.store.export_quads(database), format="nquads")
    found: dict[str, set[str]] = {}
    for s, _, o, graph in quads.quads():
        found.setdefault(str(graph), set()).update((str(s), str(o)))
    return found


PARTS = f"(<{v.HAS_GENERATION}>|<{v.HAS_INVALIDATION}>)"


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a posted comment")
@pytest.mark.parametrize("who", CALLERS)
@pytest.mark.parametrize(
    ("pattern", "finds"),
    [
        pytest.param(f"?a a <{v.TRANSITION}> ; {PARTS} ?x . ?x <{v.ENTITY}> ?y", True, id="move"),
        pytest.param(f"?x <{v.ASSOCIATED_WITH}> ?y . ?x a ?z", True, id="user"),
        pytest.param(
            f"?y ^<{v.USED}>/{PARTS} ?x . ?x <{v.ENTITY}>|<{v.ENTITY_VERSION}> ?z",
            True,
            id="path-from-a-book",
        ),
        pytest.param(f"GRAPH ?x {{ ?y <{v.ENTITY}> ?z }}", True, id="graph-variable"),
        pytest.param(
            f"?x a <{v.ACTIVITY}> OPTIONAL {{ GRAPH ?y {{ ?x <{v.REPLIES_TO}> ?z }} }}",
            True,
            id="optional-in-any-graph",
        ),
        pytest.param(f"?x <{v.ENTITY_CLASS}> <{v.ANNOTATION}>", False, id="class-of-a-part"),
        pytest.param(f"?x a <{v.POST_COMMENT}>", False, id="class-of-an-activity"),
    ],
)
async def test_no_pattern_reaches_what_only_the_comment_activity_graph_holds(
    world: World, pattern: str, finds: bool, who: str
) -> None:
    done = await discussed(world)
    nodes = await nodes_of(world)
    apart = nodes.pop(str(comment_activities(world.provenance)))
    offered = nodes[world.provenance].union(*(nodes[g] for g in world.graphs(*world.books)))
    text = f"SELECT * WHERE {{ {pattern} }}"
    body, _ = await world.sparql.answer(world.access, visibility_of(world, who), text, None)
    rows = json.loads(body)["results"]["bindings"]
    found = {term["value"] for row in rows for term in row.values()}
    if who == "nothing-hidden":
        assert bool(rows) is finds, "the pattern is one that the offered graphs can match"
    assert not found & (done.comments | apart - offered), "nothing that is kept apart"


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a posted comment")
async def test_a_count_of_activities_counts_no_activity_on_a_comment(world: World) -> None:
    async def counted() -> int:
        text = f"SELECT (COUNT(DISTINCT ?a) AS ?n) WHERE {{ ?a a <{v.ACTIVITY}> }}"
        body, _ = await world.sparql.answer(world.access, everything(world), text, None)
        return int(json.loads(body)["results"]["bindings"][0]["n"]["value"])

    before = await counted()
    await discussed(world)
    assert await counted() == before + 2, "the replacement of the book and its move alone"


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "the graph named in a query")
async def test_the_dataset_never_holds_the_comment_activity_graph(world: World) -> None:
    kit, tenant = world.toy.kit, world.scene.tenant_iri
    graph = URIRef(str(comment_activities(world.provenance)))
    book = URIRef(world.books[0])
    registry = URIRef(str(kit.iris.registry(tenant)))
    kind = URIRef(str(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]))
    quads = Dataset()
    for cls in sorted(world.sparql.targets):
        quads.add((book, RDF.type, URIRef(cls), quads.graph(graph)))
    quads.add((graph, v.REGISTRY_KIND, kind, quads.graph(registry)))
    quads.add((graph, v.REGISTRY_OWNED_BY, book, quads.graph(registry)))
    await world.store.import_quads(
        kit.tenancy.database_of(tenant), quads.serialize(format="nquads").encode()
    )
    graphs = await world.sparql.dataset(tenant, everything(world))
    assert graphs == sorted([*world.graphs(*world.books), world.provenance]), (
        "the book graphs and provenance, whatever the registry lists"
    )


async def test_dataset_text_is_built_from_terms_only(world: World) -> None:  # TC-1.5-13
    await world.sparql.dataset(
        world.scene.tenant_iri, Visibility(tenant_readable=True, hidden=["urn:x:h"])
    )
    text = world.store.sent("query")[-1]
    assert "VALUES ?type {" in text, "the type join"
    assert "NOT IN (<urn:x:h>)" in text, "the hidden graphs as terms"
    assert "$" not in text, "every placeholder is a term"


class Restricting:
    """B5's policy but for a slot set it restricts on every class."""

    def __init__(self, policy) -> None:
        self._policy = policy

    def visible_graphs(self, caller, access):
        return self._policy.visible_graphs(caller, access)

    def readable_slots(self, caller, access, cls, *, target_iri=None):
        return frozenset({"title"})


def one_grant(world: World) -> tuple[VerifiedCaller, CallerAccess]:
    grant = Grant(assignee=principal_of("pat"), target=world.books[1], role="reader")
    access = CallerAccess(tenant=world.scene.tenant_iri, state=TenantState.ACTIVE, grants=[grant])
    return VerifiedCaller(principal=principal_of("pat")), access


@pytest.mark.spec(
    "rp-sparql-surface",
    "Gated SPARQL admits only a caller who may read the whole tenant",
    "who is admitted",
)
@pytest.mark.parametrize(
    ("who", "refusal"),
    [
        pytest.param("editor", None, id="whole-tenant"),
        pytest.param("one-grant", "needs read on the whole tenant", id="grant-on-one-aggregate"),
        pytest.param("restricted", "per-property access", id="slots-restricted"),
    ],
)
async def test_admit(world: World, who: str, refusal: str | None) -> None:  # TC-1.5-5, -6
    kit = world.toy.kit
    caller, access = (world.caller, world.access) if who != "one-grant" else one_grant(world)
    policy = Restricting(kit.policy) if who == "restricted" else kit.policy
    classes = list(kit.documents.aggregates.values())
    if refusal is None:
        visibility = world.sparql.admit(policy, caller, access, classes)
        assert visibility.tenant_readable, "admitted with its visibility"
        return
    with pytest.raises(Forbidden, match=refusal):
        world.sparql.admit(policy, caller, access, classes)


async def test_answer_negotiates_the_form_s_media_type(world: World) -> None:  # TC-1.5-7, -8
    access, everyone = world.access, everything(world)
    with pytest.raises(NotAcceptable):
        await world.sparql.answer(access, everyone, BOOKS, "text/csv")
    body, media = await world.sparql.answer(access, everyone, BOOKS, None)
    found = {row["s"]["value"] for row in json.loads(body)["results"]["bindings"]}
    assert media == RESULTS, "SELECT answers JSON results"
    assert set(world.books) <= found, "the books are in the answer"
    body, media = await world.sparql.answer(
        access, everyone, "CONSTRUCT { ?s a ?t } WHERE { ?s a ?t }", "*/*"
    )
    graph = Graph().parse(data=body, format="turtle")
    assert media == TURTLE, "CONSTRUCT answers Turtle"
    assert (URIRef(world.books[0]), RDF.type, None) in graph, "the graph holds the book"


@pytest.mark.spec("rp-sparql-surface", CHECKED, "a refused query")
async def test_a_refused_query_never_reaches_the_store(world: World) -> None:  # TC-1.5-10
    with pytest.raises(QueryRefused, match="a predicate must be an IRI"):
        await world.sparql.answer(world.access, everything(world), EVERYTHING, None)
    assert world.store.sent("query_within") == [], "no store call"


@pytest.mark.spec("rp-sparql-surface", CHECKED, "a refused query")
async def test_the_store_reads_the_query_the_toolkit_wrote(world: World) -> None:  # TC-4.1-3
    text = f"# mine\nPREFIX v: <{SKOS}> SELECT ?s WHERE {{ ?s v:prefLabel 'x' }}"
    await world.sparql.answer(world.access, everything(world), text, None)
    assert world.store.sent("query_within") == [f'SELECT ?s WHERE {{ ?s <{SKOS}prefLabel> "x" }}']


@pytest.mark.spec("rp-sparql-surface", BOUNDED, "a limit")
async def test_a_second_query_while_one_waits_on_the_store_is_unavailable(
    world: World,
) -> None:  # TC-1.5-9
    gated, access = world.gated(max_concurrent=1), world.access
    world.store.block = True
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(gated.answer, access, everything(world), BOOKS, None)
        await world.store.started.wait()
        with pytest.raises(StoreUnavailable, match="most queries at once"):
            await gated.answer(access, everything(world), BOOKS, None)
        world.store.release.set()


@pytest.mark.spec("rp-sparql-surface", BOUNDED, "a limit")
async def test_a_second_query_while_one_parses_is_unavailable_unparsed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:  # TC-1.5-9b
    entered, proceed, parsed = threading.Event(), threading.Event(), []
    real = gated_sparql.check_client_query

    def waiting(text, *, served_predicates):
        parsed.append(text)
        entered.set()
        proceed.wait(5)
        return real(text, served_predicates=served_predicates)

    monkeypatch.setattr(
        gated_sparql, "check_client_query", waiting
    )  # X2: a hand-off no result shows
    gated, access = world.gated(max_concurrent=1), world.access
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(gated.answer, access, everything(world), BOOKS, None)
        await anyio.to_thread.run_sync(entered.wait, 5)
        with pytest.raises(StoreUnavailable):
            await gated.answer(access, everything(world), "ASK { ?s a ?t }", None)
        proceed.set()
    assert parsed == [BOOKS], "the second text was never parsed"


MODEL = """
id: https://example.org/ns/places
name: places
prefixes:
  ex: https://example.org/ns/places#
  linkml: https://w3id.org/linkml/
  rdfs: http://www.w3.org/2000/01/rdf-schema#
  geo: http://www.opengis.net/ont/geosparql#
  arq: http://jena.apache.org/ARQ/property#
default_prefix: ex
imports: [linkml:types]
classes:
  Place: {attributes: {title: {}, points: {range: Shape, annotations: {owned: true}}, near: {range: Other}}}
  Harbour: {is_a: Place, attributes: {depth: {}}}
  Shape: {abstract: true, attributes: {wkt: {slot_uri: geo:asWKT}, member: {slot_uri: rdfs:member}}}
  Point: {is_a: Shape, attributes: {x: {}, key: {annotations: {internal: true}}, split: {slot_uri: arq:splitIRI}}}
  Other: {attributes: {unreached: {}}}
  Activity: {attributes: {started: {}}}
  Survey: {is_a: Activity, attributes: {surveyor: {}}}
"""


@pytest.mark.spec("rp-sparql-surface", CHECKED, "a refused query")
def test_the_served_predicates_are_those_of_the_served_classes_and_the_activities() -> None:
    """D-31: descendants and owned parts too; no internal slot, no unserved class, none the store computes."""
    view = SchemaView(MODEL)
    served = served_predicates(view, [view.get_class("Place")])
    own = {iri.rpartition("#")[2] for iri in served if iri.startswith("https://example.org/")}
    assert own == {"title", "points", "near", "depth", "x", "started", "surveyor"}
    assert {str(p) for p in (RDF.type, RDF.first, RDF.rest)} <= served
    assert not [iri for iri in served if iri.startswith(EXTENSION_NAMESPACES)]


@pytest.mark.spec("rp-sparql-surface", CHECKED, "a refused query")
async def test_the_kit_serves_no_internal_or_relay_predicate(world: World) -> None:  # TC-1.5-11
    served = world.sparql.served_predicates
    never = {f"{RP_NS}{name}" for name in ("fileKey", "databaseName", "storeName", *RELAY)}
    assert not served & never, "the toy's internal slots and the three relay predicates"
    assert {
        *map(str, v.BOOKKEEPING_PREDICATES),
        *map(str, v.SESSION_FILLED_PREDICATES),
    } <= served, "the bookkeeping and session-filled predicates are served (B-1)"
