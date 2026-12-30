"""The activities of a comment are kept apart whatever class its root states (comment-activity-graph D-2, D-7)."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from rdflib import RDF, Dataset, Literal, URIRef

from rdf_persistence import Action
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    SparqlSettings,
    ToolkitSettings,
)
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.provenance.services.provenance import Served
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.migration_runner import migrate_database
from rdf_persistence.testkit import FakeStore, open_event_stream
from tests.events_follow import TIMEOUT, WEEK, events_of
from tests.relay_helpers import triples
from tests.scene import Scene, ban_reading
from tests.toy import ShelveBooks, dune, toy_mapper
from tests.toy_service import ADA, RITA, ToyService, principal_of
from tests.unit.activity_helpers import BOOK
from tests.unit.api.test_comment_class_followed import REMARK_IRI, library_with_remark
from tests.unit.collaboration.collaboration_data import OA, RP, annotation, version
from tests.unit.migrations.comment_activity_fixture import TO_VERSION_FOUR

PLACED = "The toolkit's migration to version 5 places stored comment activities by every class of a comment"
NO_ACTIVITY = "Gated SPARQL offers no comment activity"
NAMES_ONE = "a command that names a comment of an earlier commit"
KEPT = "The record of a commit is kept across the provenance graph and the comment activity graph"
DECIDES = "the class in the part decides"
TOLD = "The event stream sends a command to its comment's audience"
HISTORY = "An aggregate's history follows a comment's audience"
UNKNOWN = URIRef("http://a.example/Note")  # it sorts before the schema's own classes
KNOWN = URIRef("https://example.org/ns/library#Note")  # the schema's, sorted before lib:Remark
CLASSES = [
    pytest.param((v.ANNOTATION,), id="toolkit-class"),
    pytest.param((REMARK_IRI,), id="own-class-below-comment"),
    pytest.param((), id="no-class"),
    pytest.param((UNKNOWN,), id="class-the-schema-does-not-know"),
    pytest.param((UNKNOWN, REMARK_IRI), id="own-class-and-one-the-schema-does-not-know"),
    pytest.param((KNOWN, REMARK_IRI), id="own-class-and-one-that-is-no-comments"),
]


def minted(scene: Scene) -> str:
    return str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "remark", "remarks"))


def remark(scene: Scene, iri: str, text: str, types: tuple[URIRef, ...]) -> list:
    """The triples of a comment for librarians on the scene's book, its root of ``types``."""
    return annotation(
        iri,
        (v.HAS_TARGET, URIRef(scene.book_iri)),
        (OA.bodyValue, Literal(text)),
        (OA.motivatedBy, OA.commenting),
        (RP.audience, Literal("librarian")),
        types=types,
    )


async def commented(scene: Scene, types: tuple[URIRef, ...]) -> set[str]:
    """Add, change and remove a comment for librarians, and add another in the commit that replaces
    the book; the IRIs of the two."""
    kit, tenant, book = scene.service.kit, scene.tenant_iri, scene.book_iri
    removed, joined = minted(scene), minted(scene)

    def said(iri: str, text: str) -> list:
        return remark(scene, iri, text, types)

    async with kit.session(tenant, principal_of(ADA)) as session:
        await session.add_graph(removed, said(removed, "one"))
        await session.replace_graph(removed, said(removed, "two"), await version(session, removed))
        await session.remove(removed, await version(session, removed))
        async with session.transaction() as transaction:
            triples = toy_mapper().to_triples(dune(book))
            await transaction.replace_graph(book, triples, await version(session, book))
            await transaction.add_graph(joined, said(joined, "three"))
    return {removed, joined}


async def back_at(scene: Scene, version: str) -> None:
    """Keep the tenant's activity records as ``version`` of the toolkit's layout did: at 3 whole in the
    provenance graph, at 4 as the step from 3 divided them."""
    kit = scene.service.kit
    await _back_at_version_three(scene)
    if version == "4":
        await migrate_database(
            scene.service.store,
            kit.tenancy.database_of(scene.tenant_iri),
            TO_VERSION_FOUR,
            kit.tenancy.stamps_graph,
            registry=kit.iris.registry(scene.tenant_iri),
        )


async def _back_at_version_three(scene: Scene) -> None:
    kit, store = scene.service.kit, scene.service.store
    database = kit.tenancy.database_of(scene.tenant_iri)
    provenance = kit.iris.provenance(scene.tenant_iri)
    comments, stamps = f"{provenance}/comments", kit.tenancy.stamps_graph
    toolkit = f"<{kit.chains[0][0]}> <{v.DATA_SCHEMA_VERSION}>"
    await store.update(
        database,
        f"INSERT {{ GRAPH <{provenance}> {{ ?s ?p ?o }} }} WHERE {{ GRAPH <{comments}> {{ ?s ?p ?o }} }} ; "
        f"DELETE WHERE {{ GRAPH <{comments}> {{ ?s ?p ?o }} }} ; "
        f"DELETE WHERE {{ GRAPH <{stamps}> {{ {toolkit} ?any }} }} ; "
        f'INSERT DATA {{ GRAPH <{stamps}> {{ {toolkit} "3" }} }}',
    )


async def answered(toy: ToyService, http: httpx.AsyncClient, tenant: str, who: str) -> set[str]:
    """Every subject and object that ``who`` finds with a query over any one stored and served predicate."""
    quads = Dataset()
    database = toy.kit.tenancy.database_of(tenant)
    quads.parse(data=await toy.store.export_quads(database), format="nquads")
    path = f"/libraries/{tenant.rsplit('/', 1)[1]}/rp-sparql"
    found = set()
    for predicate in {str(p) for _, p, _, _ in quads.quads()} & toy.kit.sparql.served_predicates:
        text = f"SELECT ?s ?o WHERE {{ ?s <{predicate}> ?o }}"
        answer = await http.get(path, params={"query": text}, headers=toy.bearer(who))
        assert answer.status_code == 200, answer.text
        for row in json.loads(answer.text)["results"]["bindings"]:
            found |= {row["s"]["value"], row["o"]["value"]}
    return found


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a posted comment")
@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, "a removed comment")
@pytest.mark.spec("rp-schema-migrations", PLACED, "a dump at version 3 or 4 is restored")
@pytest.mark.parametrize("types", CLASSES)
@pytest.mark.parametrize(
    "stored",
    ["written", "upgraded from 3", "upgraded from 4", "restored from 3", "restored from 4"],
)
async def test_no_answer_names_a_comment_whatever_its_class(
    tmp_path: Path, types: tuple[URIRef, ...], stored: str
) -> None:
    store, schema = FakeStore(), library_with_remark(tmp_path)
    toolkit = ToolkitSettings(sparql=SparqlSettings(enabled=True))
    toy = ToyService(store=store, schema=schema, toolkit=toolkit)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        comments = await commented(scene, types)
        if stored != "written":
            await back_at(scene, stored[-1])
        dump = BytesIO()
        await toy.kit.dump_tenant(scene.tenant_iri, dump)

    # the start-up migrates what is stored, a restore what is dumped
    toy = ToyService(store=store, files=toy.files, schema=schema, toolkit=toolkit)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        tenant, book, who = scene.tenant_iri, scene.book_iri, RITA
        if stored.startswith("restored"):
            dump.seek(0)
            made = await toy.kit.restore_tenant(dump, principal_of(ADA))
            comments = {c.replace(tenant, made.id) for c in comments}
            tenant, book, who = made.id, book.replace(tenant, made.id), ADA
        found = await answered(toy, http, tenant, who)

    assert book in found, "the activities on the book are answered"
    assert sorted(found & comments) == [], "no answer holds a comment's IRI"
    assert not {str(REMARK_IRI), str(UNKNOWN)} & found, "nor the class of one"


@pytest.mark.spec("rp-messages", KEPT, DECIDES)
@pytest.mark.parametrize(
    ("types", "named"),
    [
        ((KNOWN, REMARK_IRI, v.ANNOTATION), v.ANNOTATION),
        ((KNOWN, UNKNOWN, REMARK_IRI), REMARK_IRI),
        ((UNKNOWN, BOOK), BOOK),
        ((KNOWN, BOOK), min(KNOWN, BOOK)),
        ((URIRef("http://b.example/Note"), UNKNOWN), UNKNOWN),
        ((), None),
    ],
    ids=["annotation", "own-comment-class", "known", "two-known", "two-unknown", "none"],
)
async def test_a_part_names_the_class_that_tells_most_of_a_record_with_several(
    scene: Scene, types: tuple[URIRef, ...], named: URIRef | None
) -> None:
    kit, iri = scene.service.kit, minted(scene)
    async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        said = [
            (URIRef(iri), OA.bodyValue, Literal("x")),
            *((URIRef(iri), RDF.type, t) for t in types),
        ]
        at = await session.add_graph(iri, said)
        at = await session.replace_graph(iri, said, at)
        await session.remove(iri, at)
        graphs, _ = await session.outbox.history(iri, limit=9, offset=0)
    records = [set(graph.objects(None, v.ENTITY_CLASS)) for graph in graphs.values()]
    assert records == [set() if named is None else {named}] * 3, "the add, the replace, the remove"


@pytest.mark.spec("rp-messages", KEPT, DECIDES)
async def test_the_activities_of_a_book_with_a_class_beside_the_schemas_are_answered(
    scene: Scene,
) -> None:
    kit = scene.service.kit
    iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
    async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        await session.add_graph(iri, [*triples(iri), (URIRef(iri), RDF.type, UNKNOWN)])
    query = f"SELECT ?part WHERE {{ ?part <{v.ENTITY}> <{iri}> }}"
    answer = await scene.http.get(
        f"{scene.tenant}/rp-sparql", params={"query": query}, headers=scene.headers(RITA)
    )
    assert len(answer.json()["results"]["bindings"]) == 1, "its add"


@pytest.fixture
async def scene(tmp_path: Path) -> AsyncIterator[Scene]:
    toolkit = ToolkitSettings(sparql=SparqlSettings(enabled=True))
    toy = ToyService(store=FakeStore(), schema=library_with_remark(tmp_path), toolkit=toolkit)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def stored_before(scene: Scene, types: tuple[URIRef, ...] | None) -> str:
    """The IRI of what a commit of its own adds: a comment of ``types``, another book for None."""
    kit, tenant = scene.service.kit, scene.tenant_iri
    if types is None:
        iri = str(kit.iris.mint_aggregate(tenant, "book", "books"))
        graph = triples(iri)
    else:
        iri = minted(scene)
        graph = remark(scene, iri, "one", types)
    async with kit.session(tenant, principal_of(ADA)) as session:
        await session.add_graph(iri, graph)
    return iri


def shelving(**slots: str) -> Served:
    return toy_mapper().served(ShelveBooks(id=new_activity_id(), **slots))


async def shelved(
    scene: Scene, served: Served, fault: int | None = None, *, checked: bool = False
) -> list[str]:
    """Commit ``served`` with a change of the book, in ada's ``checked`` session or a trusted one; the
    reads of the commit, of which the one at ``fault`` fails."""
    store, kit = scene.service.store, scene.service.kit
    ada = VerifiedCaller(principal=principal_of(ADA), global_roles=None)
    opened = (
        kit.caller_session(ada, scene.tenant_iri.rsplit("/", 1)[1], Action.MODIFY)
        if checked
        else kit.session(scene.tenant_iri, principal_of(ADA))
    )
    async with opened as session:
        at = await version(session, scene.book_iri)
        async with session.transaction(served=served) as transaction:
            await transaction.replace_graph(scene.book_iri, triples(scene.book_iri), at)
            before = len(store.sent("query"))
            if fault is not None:
                store.on("query", StoreUnavailable("no answer"), after=fault)
    return store.sent("query")[before:]


async def naming(scene: Scene, iri: str) -> set[str]:
    """The graphs that hold a statement of a ``ShelveBooks`` whose object is ``iri``."""
    quads = Dataset()
    database = scene.service.kit.tenancy.database_of(scene.tenant_iri)
    quads.parse(data=await scene.service.store.export_quads(database), format="nquads")
    commands = {s for s, _, o, _ in quads.quads((None, RDF.type, None, None)) if "Shelve" in o}
    assert commands, "the premise: the command is recorded"
    return {str(g) for s, _, o, g in quads.quads() if s in commands and str(o) == iri}


@pytest.mark.spec("rp-sparql-surface", NO_ACTIVITY, NAMES_ONE)
@pytest.mark.spec("rp-messages", KEPT, "a command that names an aggregate of an earlier commit")
@pytest.mark.parametrize("slot", ["used_resource", "shelf_note"])
@pytest.mark.parametrize("types", [*CLASSES, pytest.param(None, id="a-book")])
async def test_a_command_names_a_comment_of_an_earlier_commit_in_the_comment_activity_graph(
    scene: Scene, types: tuple[URIRef, ...] | None, slot: str
) -> None:
    named = await stored_before(scene, types)
    await shelved(scene, shelving(**{slot: named}))
    provenance = str(scene.service.kit.iris.provenance(scene.tenant_iri))
    kept = provenance if types is None else f"{provenance}/comments"
    assert await naming(scene, named) == {kept}
    found = await answered(scene.service, scene.http, scene.tenant_iri, RITA)
    assert scene.book_iri in found, "the change of the book is answered"
    assert (named in found) == (types is None)


@pytest.mark.spec("rp-messages", KEPT, "a command that names an aggregate of an earlier commit")
async def test_a_command_names_a_comment_deleted_since_in_the_comment_activity_graph(
    scene: Scene,
) -> None:
    named = await stored_before(scene, (v.ANNOTATION,))
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        await session.remove(named, await version(session, named))
    await shelved(scene, shelving(used_resource=named))
    provenance = scene.service.kit.iris.provenance(scene.tenant_iri)
    assert await naming(scene, named) == {f"{provenance}/comments"}


@pytest.mark.spec("rp-messages", KEPT, "a command that names an aggregate of an earlier commit")
async def test_a_commit_reads_once_for_all_that_its_command_names_outside_it(scene: Scene) -> None:
    comment, book = await stored_before(scene, (v.ANNOTATION,)), await stored_before(scene, None)
    plain = len(await shelved(scene, shelving()))
    reads = {
        "text": len(await shelved(scene, shelving(shelf_note="top"))),
        "own book": len(await shelved(scene, shelving(used_resource=scene.book_iri))),
        "comment": len(await shelved(scene, shelving(used_resource=comment))),
        "both": len(await shelved(scene, shelving(used_resource=comment, shelf_note=book))),
    }
    more = {name: count - plain for name, count in reads.items()}
    assert more == {"text": 0, "own book": 0, "comment": 1, "both": 1}


@pytest.mark.spec("rp-messages", KEPT, "a command that names an aggregate of an earlier commit")
async def test_a_commit_reads_twice_for_any_number_of_named_aggregates_not_stored(
    scene: Scene,
) -> None:
    plain = len(await shelved(scene, shelving()))
    for slots in ({"used_resource"}, {"used_resource", "shelf_note"}):
        named = {slot: minted(scene) for slot in slots}
        assert len(await shelved(scene, shelving(**named))) == plain + 2
        for iri in named.values():
            [home] = await naming(scene, iri)
            assert home == str(scene.service.kit.iris.provenance(scene.tenant_iri))


async def without_records(scene: Scene) -> None:
    """Drop what is in the comment activity graph, so its comments are as an import stores them."""
    kit = scene.service.kit
    comments = f"{kit.iris.provenance(scene.tenant_iri)}/comments"
    database = kit.tenancy.database_of(scene.tenant_iri)
    await scene.service.store.update(
        database, f"DELETE WHERE {{ GRAPH <{comments}> {{ ?s ?p ?o }} }}"
    )


async def turned_into_a_comment(scene: Scene) -> str:
    """The IRI of a note that a second commit replaced by a comment for librarians."""
    named = await stored_before(scene, (KNOWN,))
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        said = remark(scene, named, "one", (v.ANNOTATION,))
        await session.replace_graph(named, said, await version(session, named))
    return named


@pytest.mark.spec("rp-messages", KEPT, "a command that names an aggregate of an earlier commit")
@pytest.mark.parametrize("types", [(v.ANNOTATION,), (REMARK_IRI,), (UNKNOWN,), ()])
async def test_a_command_names_an_imported_comment_in_the_comment_activity_graph(
    scene: Scene, types: tuple[URIRef, ...]
) -> None:
    named = await stored_before(scene, types)
    await without_records(scene)
    await shelved(scene, shelving(used_resource=named))
    provenance = scene.service.kit.iris.provenance(scene.tenant_iri)
    assert await naming(scene, named) == {f"{provenance}/comments"}


@pytest.mark.spec("rp-messages", KEPT, "a command that names an aggregate of an earlier commit")
@pytest.mark.parametrize("known_as", ["imported", "a note before"])
async def test_what_the_writer_may_read_does_not_place_a_statement(
    scene: Scene, known_as: str
) -> None:
    if known_as == "imported":
        named = await stored_before(scene, (v.ANNOTATION,))
        await without_records(scene)
    else:
        named = await turned_into_a_comment(scene)
    await ban_reading(scene, named)
    await shelved(scene, shelving(used_resource=named), checked=True)
    provenance = scene.service.kit.iris.provenance(scene.tenant_iri)
    assert await naming(scene, named) == {f"{provenance}/comments"}


@pytest.mark.spec("rp-messages", KEPT, "a command that names an aggregate of an earlier commit")
async def test_a_deleted_aggregate_is_known_by_its_newest_record(scene: Scene) -> None:
    named = await turned_into_a_comment(scene)
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        await session.remove(named, await version(session, named))
    await shelved(scene, shelving(used_resource=named))
    provenance = scene.service.kit.iris.provenance(scene.tenant_iri)
    assert await naming(scene, named) == {f"{provenance}/comments"}


@pytest.mark.spec("rp-events", TOLD, "a command that names a comment stored before")
@pytest.mark.spec("rp-service-api", HISTORY, "a command that names a comment stored before")
async def test_a_reader_banned_from_an_imported_comment_is_not_told_its_iri(scene: Scene) -> None:
    kit, headers = scene.service.kit, scene.headers(ADA)
    named = await stored_before(scene, (v.ANNOTATION,))
    await without_records(scene)
    await ban_reading(scene, named)
    await kit.relay.run_once()
    async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        [since], _ = await session.outbox.history(scene.book_iri, limit=1, offset=0)
    await shelved(scene, shelving(shelf_note=named))
    await kit.relay.run_once()
    stream = await open_event_stream(
        scene.service.app,
        events_of(scene, ""),
        headers={**headers, "Last-Event-ID": since},
        events=1,
        timeout=TIMEOUT * 3,
    )
    history = await scene.http.get(f"{scene.book}/history", headers=headers)
    for told in (stream.events[0].data or "", history.text):
        assert scene.book_iri in told, "the change of the book is told"
        assert named not in told


@pytest.mark.spec("rp-messages", KEPT, "the read of what a command names fails")
async def test_a_commit_whose_read_of_what_it_names_fails_stores_nothing_and_can_be_sent_again(
    scene: Scene,
) -> None:
    named, store = await stored_before(scene, (v.ANNOTATION,)), scene.service.store
    reads = await shelved(scene, shelving(used_resource=named))
    [at] = [n for n, text in enumerate(reads) if named in text]
    database = scene.service.kit.tenancy.database_of(scene.tenant_iri)
    before, sent = await store.export_quads(database), len(store.sent("update"))
    served = shelving(used_resource=named)
    async with scene.service.kit.relay.paused():
        with pytest.raises(StoreUnavailable):
            await shelved(scene, served, fault=at)
        assert len(store.sent("update")) == sent, "nothing is sent"
        assert sorted((await store.export_quads(database)).splitlines()) == sorted(
            before.splitlines()
        )
    await shelved(scene, served)  # the command is not spent


async def told(scene: Scene, comments: set[str], since: str, events: int) -> tuple[list, ...]:
    """What ada, who may see everything, reads: the ``events`` after ``since``, the history of the
    book, and beneath them the activities relayed after ``since`` and those of each comment."""
    toy, headers = scene.service, scene.headers(ADA)
    async with toy.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        later = await session.outbox.relayed_since(since, WEEK, datetime.now(UTC)) or []
        found = [await session.outbox.history(c, limit=50, offset=0) for c in sorted(comments)]
    stream = await open_event_stream(
        toy.app,
        events_of(scene, ""),
        headers={**headers, "Last-Event-ID": since},
        events=events,
        timeout=TIMEOUT * 3,
    )
    book = await scene.http.get(f"{scene.book}/history", headers=headers)
    assert book.status_code == 200, book.text
    apart = [({iri: set(graph) for iri, graph in one.items()}, chosen) for one, chosen in found]
    sent = [(e.id, e.event, e.data) for e in stream.events]
    return sent, book.json()["items"], [(iri, set(graph)) for iri, graph in later], apart


@pytest.mark.spec("rp-schema-migrations", PLACED, "a stream resumed across the step")
@pytest.mark.parametrize("types", CLASSES)
async def test_a_stream_resumed_after_the_step_from_four_sends_the_same_events(
    tmp_path: Path, types: tuple[URIRef, ...]
) -> None:
    store, schema = FakeStore(), library_with_remark(tmp_path)
    toy = ToyService(store=store, schema=schema)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        async with toy.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
            history, _ = await session.outbox.history(scene.book_iri, limit=1, offset=0)
        [since] = history
        await toy.kit.relay.run_once()
        comments = await commented(scene, types)
        alone = minted(scene)
        async with toy.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
            await session.add_graph(alone, remark(scene, alone, "four", types))
        await toy.kit.relay.run_once()
        await back_at(scene, "4")
        # the book's change and the stored comment's, which has ada in its audience; a removed one has none
        before = await told(scene, {*comments, alone}, since, 2)
    assert len(before[2]) == 5, "the premise: every commit after the first is relayed"
    assert alone in before[0][1][2], "the premise: ada is told of the comment"

    toy = ToyService(store=store, files=toy.files, schema=schema)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene.service, scene.http = toy, http
        assert await told(scene, {*comments, alone}, since, 2) == before, "all as before"
