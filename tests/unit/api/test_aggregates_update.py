"""``Aggregates.update``: REST's replace of the caller's read with the named keys changed (graphql-read-write D-8)."""

from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.core.domain.exceptions import Conflict, Forbidden, InvalidBody
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    TENANT,
    TITLE,
    TOY_SCHEMA,
    book_iri,
    caller,
    dune,
    encoded,
    graph_of,
    held,
    role,
    toy_mapper,
)
from tests.unit.api.iri_policy_helpers import TenancyDouble

ADA = Principal(id="https://example.org/people/ada")
SLOTS = Path(__file__).parents[2] / "fixtures" / "library" / "library.slots.policy.yaml"
POLICY = AccessPolicy.from_document(load_policy(SLOTS)).with_slot_rules(load_schema(TOY_SCHEMA))
B1 = book_iri(1)
AUTHOR = f"{TENANT}/authors/{UUID(int=7)}"
OTHER = f"{TENANT}/authors/{UUID(int=8)}"
LIB = "https://example.org/ns/library#"
LABEL = URIRef("http://www.w3.org/2004/02/skos/core#prefLabel")
ISBN = URIRef("http://purl.org/ontology/bibo/isbn")
DESCRIPTION = URIRef("http://purl.org/dc/terms/description")
WRITTEN_BY = URIRef(f"{LIB}writtenBy")
CHAPTER = URIRef(f"{LIB}chapter")
PUBLISHED = URIRef("http://purl.org/dc/terms/issued")
BOOK_ONLY = held(role("editor", graph_of(B1)))  # may change b1, may not read the tenant


SPEC = partial(pytest.mark.spec, "rp-graphql-surface", "An update changes only what it names")
pytestmark = SPEC("only the title changes", confidence="medium")


class World:
    """b1 stored in system reach, and a service whose sessions carry the guard of the call."""

    def __init__(self, documents: Documents, transformers: WriteTransformers | None = None) -> None:
        self.documents = documents
        self.store = FakeStore()
        self.session: Session | None = None
        self.aggregates = Aggregates(
            documents,
            TenancyDouble(lambda: self.session),  # type: ignore[arg-type]
            transformers=transformers,
        )
        self.books = documents.aggregates["books"]

    def open(self, check: CallerGuard | None = None) -> Session:
        return Session(
            self.store,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=ADA,
            clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
            iris=DEFAULT_IRIS,
            guard=check,
        )

    def guard(self) -> CallerGuard:
        """The guard of a caller with one book, with the reader the commit check on slots asks."""

        async def unfiltered(root: str) -> Graph:
            return (await self.stored(root))[0]

        return CallerGuard(POLICY, caller(), BOOK_ONLY, stored=unfiltered)

    async def seed(self) -> str:
        """b1 with an ISBN, a chapter, a publication date and an author nothing stores; its version."""
        await self.store.create_dataset(FAKE_DATABASE)
        book = dune(B1, chapters=1, isbn="1", published="2020-01-01", written_by=AUTHOR)
        await self.open().add_graph(B1, toy_mapper().to_triples(book))
        return (await self.stored())[2]

    async def stored(self, iri: str = B1) -> Stored:
        return await self.open().stored_graph(iri)

    async def quads(self) -> set[tuple[Any, ...]]:
        """Every statement of the database, activities included."""
        query = "SELECT ?g ?s ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } }"
        return {tuple(row) for row in await self.store.query(FAKE_DATABASE, query)}

    async def update(
        self,
        patch: dict[str, Any],
        version: str,
        guarded: bool = False,
        cls: ClassDefinition | None = None,
        iri: str = B1,
    ) -> Stored:
        check = self.guard() if guarded else None
        self.session = self.session or self.open(check)
        try:
            return await self.aggregates.update(
                TENANT, ADA, cls or self.books, iri, patch, version, guard=check
            )
        finally:
            self.session = None


@pytest.fixture
def world(documents: Documents) -> World:
    return World(documents)


def said(graph: Graph, predicate: URIRef) -> set[str]:
    return {str(o) for o in graph.objects(URIRef(B1), predicate)}


@SPEC("only the title changes")
@pytest.mark.parametrize("guarded", [False, True], ids=["no guard", "a caller with one book"])
async def test_only_the_named_slots_change(world: World, guarded: bool) -> None:
    """Design example 2: the title is set, the ISBN cleared, and all else stays, hidden values too."""
    version = await world.seed()
    before, _, _ = await world.stored()

    await world.update({"label": "Messiah", "isbn": None}, version, guarded)

    after, _, made = await world.stored()
    assert made != version, "a new version"
    assert said(after, LABEL) == {"Messiah"}, "the title is set"
    assert said(after, ISBN) == set(), "null clears"
    for predicate in (DESCRIPTION, TITLE, WRITTEN_BY, CHAPTER, PUBLISHED):
        assert said(after, predicate) == said(before, predicate), f"{predicate} stays"
    assert set(before.subjects()) == set(after.subjects()), "the parts keep their IRIs"


async def test_an_empty_update_makes_a_new_version(world: World) -> None:
    version = await world.seed()

    _, _, made = await world.update({}, version)

    assert made != version, "an update is a write, whatever it names"


async def test_null_on_a_required_slot_is_the_replacements_refusal(world: World) -> None:
    version = await world.seed()

    with pytest.raises(InvalidBody, match="prefLabel"):
        await world.update({"label": None}, version)

    assert (await world.stored())[2] == version, "nothing changed"


@SPEC("a version newer than the one merged")
@pytest.mark.parametrize("read_late", [False, True], ids=["sent the old", "sent the newer"])
async def test_a_stale_version_changes_nothing(world: World, read_late: bool) -> None:
    """A reference to nothing rides along: a stale update is refused before references are checked."""
    version = await world.seed()
    snapshot = await world.stored()
    _, _, newer = await world.update({"label": "Theirs"}, version)
    before = await world.quads()
    if read_late:  # the update reads v1, then another writer's v2 is what is stored
        world.session = world.open()

        async def old(iri: str) -> Stored:
            return snapshot

        world.session.stored_graph = old  # type: ignore[method-assign]

    with pytest.raises(Conflict, match="changed by someone else"):
        await world.update({"written_by": OTHER}, newer if read_late else version)

    assert await world.quads() == before, "the other writer's change stands, with no activity"


async def test_a_body_fault_on_a_stale_version_is_told_first(world: World) -> None:
    await world.seed()

    with pytest.raises(InvalidBody):
        await world.update({"label": None}, "stale")


@pytest.mark.parametrize("stored_author", [False, True], ids=["deleted", "unreadable"])
async def test_a_reference_already_there_is_not_checked_again(
    world: World, stored_author: bool
) -> None:
    version = await world.seed()
    if stored_author:
        await store_author(world, AUTHOR)

    await world.update({"label": "Messiah"}, version, guarded=True)

    assert said((await world.stored())[0], WRITTEN_BY) == {AUTHOR}, "the author stays"


@pytest.mark.parametrize("stored_author", [False, True], ids=["missing", "unreadable"])
async def test_a_newly_named_reference_is_checked(world: World, stored_author: bool) -> None:
    version = await world.seed()
    if stored_author:
        await store_author(world, OTHER)

    with pytest.raises(InvalidBody, match="written_by"):
        await world.update({"written_by": OTHER}, version, guarded=True)


async def store_author(world: World, iri: str) -> None:
    author = world.documents.aggregates["authors"]
    body = encoded({"label": "F", "description": "d"})
    graph, _ = await world.documents.parse(body, JSON, author, iri, creating=True, tenant=TENANT)
    await world.open().add_graph(iri, list(graph))


@SPEC("naming a hidden slot")
@pytest.mark.parametrize("value", ["2001-01-01", None], ids=["a value", "null"])
@pytest.mark.parametrize("is_stored", [True, False], ids=["stored", "not stored"])
async def test_naming_a_hidden_slot_is_forbidden(
    world: World, value: str | None, is_stored: bool
) -> None:
    version = await world.seed()
    if not is_stored:
        _, _, version = await world.update({"published": None}, version)
    before = await world.quads()

    with pytest.raises(Forbidden, match="modify is not permitted"):
        await world.update({"published": value}, version, guarded=True)

    assert await world.quads() == before, "nothing changed"


def derived(old: Any, body: dict, principal: Any, reader: Any) -> dict:
    """A transformer that derives the description, and names an author when the title asks for one."""
    wanted = {"written_by": OTHER} if body["label"] == "Signed" else {}
    return {"description": f"About {body['label']}", **wanted}


def transformed_world(documents: Documents) -> World:
    transformers = WriteTransformers(
        load_schema(TOY_SCHEMA),
        {"Book": [derived]},
        TOY_SCHEMA.parent,
        decode=lambda *args: None,
        written=["Book"],
        tenant_root="Library",
    )
    return World(documents, transformers)


async def test_a_transformer_runs_and_its_derived_slot_is_stored(documents: Documents) -> None:
    world = transformed_world(documents)
    version = await world.seed()

    await world.update({"label": "Messiah"}, version)

    assert said((await world.stored())[0], DESCRIPTION) == {"About Messiah"}, "derived and stored"


async def test_a_reference_a_transformer_adds_is_checked(documents: Documents) -> None:
    world = transformed_world(documents)
    version = await world.seed()

    with pytest.raises(InvalidBody, match="written_by"):
        await world.update({"label": "Signed"}, version)


async def test_an_update_through_the_parent_class_keeps_the_subclass_slot(world: World) -> None:
    await world.store.create_dataset(FAKE_DATABASE)
    magazines = world.documents.aggregates["magazines"]
    body = {"type": "SpecialIssue", "label": "Spring", "description": "d", "theme": "Trees"}
    world.session = world.open()
    iri, (_, _, version) = await world.aggregates.create(
        TENANT, ADA, magazines, "magazines", encoded(body), JSON, guard=None
    )
    world.session = None

    await world.update({"label": "Summer"}, version, cls=magazines, iri=iri)

    graph, _, _ = await world.stored(iri)
    assert (URIRef(iri), URIRef(f"{LIB}theme"), Literal("Trees")) in graph, "the theme stays"
    assert (URIRef(iri), RDF.type, URIRef(f"{LIB}SpecialIssue")) in graph, "still a special issue"
