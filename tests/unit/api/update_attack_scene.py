"""The scene and the generated bodies of the attacks on ``Aggregates.update`` (graphql-read-write 2.5)."""

import json
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

from hypothesis import strategies as st
from rdflib import BNode, Graph, URIRef

from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.core.domain.exceptions import Conflict, Forbidden, InvalidBody, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.domain.layout import unskolemised
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, assert_isomorphic
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    GENERATED,
    TENANT,
    TOY_SCHEMA,
    author_iri,
    book_iri,
    caller,
    encoded,
    graph_of,
    held,
    role,
    shelf_iri,
)
from tests.unit.api.iri_policy_helpers import TenancyDouble
from tests.unit.api.write_transformer_scene import derives_nothing, shape_of

ADA = Principal(id="https://example.org/people/ada")
DOCS = Documents(load_schema(TOY_SCHEMA), GENERATED)
BOOKS = DOCS.aggregates["books"]
B1, AUTHOR, SHELF = book_iri(1), author_iri(7), shelf_iri(1)
NAMED = {"label": "n", "description": "d"}
TARGETS = [
    ("authors", AUTHOR, NAMED),
    ("books", book_iri(2), NAMED),
    ("shelves", SHELF, {**NAMED, "member_class": "Book"}),
]


ROLES = """roles:
  - {role: cataloguer, level: tenant, actions: [read, modify]}
  - {role: editor, level: aggregate, actions: [read, modify]}
slots:
"""
PUBLISHED = "  - {class_name: Book, slot_name: published, reader_roles: [cataloguer]}\n"
NOTES = "  - {class_name: Chapter, slot_name: notes, reader_roles: [cataloguer]}\n"


def policy(tmp_path: Path, rules: str) -> AccessPolicy:
    """A policy whose slot ``rules`` hide from an editor, who is no cataloguer."""
    (tmp_path / "policy.yaml").write_text(ROLES + rules)
    document = load_policy(tmp_path / "policy.yaml")
    return AccessPolicy.from_document(document).with_slot_rules(load_schema(TOY_SCHEMA))


class Tenancy(TenancyDouble):
    async def vet_root(self, *args: Any) -> None:
        """The tenant record is not under attack."""


class World:
    """One aggregate in a fake store; with a ``policy``, the caller is an ``editor`` of it only."""

    def __init__(
        self,
        documents: Documents = DOCS,
        cls: Any = BOOKS,
        iri: str = B1,
        *,
        policy: AccessPolicy | None = None,
        transformers: WriteTransformers | None = None,
    ) -> None:
        self.documents, self.cls, self.iri, self.policy = documents, cls, iri, policy
        self.store = FakeStore()
        self.session = self.open()
        self.aggregates = Aggregates(
            documents,
            Tenancy(lambda: self.session),  # type: ignore[arg-type]
            transformers=transformers,
        )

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

    async def graph_of(self, body: dict, iri: str | None = None, cls: Any = None) -> Graph:
        graph, _ = await self.documents.parse(
            encoded(body),
            JSON,
            cls or self.cls,
            iri or self.iri,
            creating=True,
            tenant=TENANT,
        )
        await self.documents.validate(graph)  # only a state REST could have stored
        return graph

    async def seed(self, body: dict | Graph) -> str:
        """Store the aggregate, and for a book what it may refer to; answers its version."""
        await self.store.create_dataset(FAKE_DATABASE)
        if self.documents is DOCS and self.cls is BOOKS:
            for path, iri, target in TARGETS:
                graph = await self.graph_of(target, iri, DOCS.aggregates[path])
                await self.open().add_graph(iri, list(graph))
        graph = body if isinstance(body, Graph) else await self.graph_of(body)
        await self.open().add_graph(self.iri, list(graph))
        return (await self.stored())[2]

    async def stored(self) -> Stored:
        return await self.open().stored_graph(self.iri)

    async def quads(self) -> set[tuple[Any, ...]]:
        """Every statement of the database, activities included."""
        query = "SELECT ?g ?s ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } }"
        return {tuple(row) for row in await self.store.query(FAKE_DATABASE, query)}

    def guard(self) -> CallerGuard | None:
        if self.policy is None:
            return None

        async def unfiltered(root: str) -> Graph:
            return (await self.stored())[0]

        access = held(role("editor", graph_of(self.iri)))
        return CallerGuard(self.policy, caller(), access, stored=unfiltered)

    async def update(self, patch: dict, version: str, session: Session | None = None) -> Stored:
        check = self.guard()
        self.session = session or self.open(check)
        return await self.aggregates.update(
            TENANT, ADA, self.cls, self.iri, patch, version, guard=check
        )

    async def replace(self, body: dict, version: str) -> None:
        """A REST PUT of a JSON body, in system reach."""
        self.session = self.open()
        await self.aggregates.replace(
            TENANT, ADA, self.cls, self.iri, encoded(body), JSON, version, guard=None
        )

    async def put_edited_read(self, patch: dict, version: str) -> None:
        """What a REST client does: PUT the JSON read with the named keys changed."""
        graph, graph_iri, _ = await self.stored()
        read = json.loads(await self.documents.render(graph, graph_iri, self.cls, JSON))
        await self.replace({k: v for k, v in {**read, **patch}.items() if v is not None}, version)

    async def content(self, before: Graph) -> Graph:
        """What is stored now, comparable with ``content_of`` another write of ``before``."""
        return self.content_of((await self.stored())[0], before)

    def content_of(self, graph: Graph, before: Graph) -> Graph:
        """``graph`` without version and stamps; a part new since ``before`` and a skolem IRI are blank."""
        fresh = set(graph.subjects()) - set(before.subjects()) - {URIRef(self.iri)}

        def blank(term: Any) -> Any:
            return BNode(str(term)) if term in fresh else unskolemised(graph_of(self.iri), term)

        shaped = Graph()
        for s, p, o in shape_of(graph, self.iri):
            shaped.add((blank(s), p, blank(o)))
        return shaped


async def assert_all_stays(world: World, body: dict) -> None:
    """An update that names nothing leaves what was stored."""
    version = await world.seed(body)
    before = (await world.stored())[0]

    await world.update({}, version)

    assert_isomorphic(await world.content(before), world.content_of(before, before))


async def refusal(world: World, patch: dict, version: str) -> tuple[type, str] | None:
    """What an update is refused with, if it is; a refused one must have written nothing."""
    before = await world.quads()
    try:
        await world.update(patch, version)
    except (Forbidden, InvalidBody, NotFound, Conflict) as error:
        assert await world.quads() == before, "a refused update writes nothing"
        return type(error), str(error)
    return None


async def chaptered(tmp_path: Path, body: dict) -> tuple[World, str, str]:
    """A book with one chapter whose notes the caller may not read; its version and the chapter."""
    world = World(policy=policy(tmp_path, NOTES))
    version = await world.seed(body)
    chapter_of = URIRef("https://example.org/ns/library#chapter")
    [part] = (await world.stored())[0].objects(URIRef(B1), chapter_of)
    return world, version, str(part)


def transformers() -> WriteTransformers:
    """A transformer that derives nothing: the write takes the framed, plain JSON path."""
    return WriteTransformers(
        load_schema(TOY_SCHEMA),
        {"Book": [derives_nothing]},
        TOY_SCHEMA.parent,
        decode=lambda *args: None,
        written=["Book"],
        tenant_root="Library",
    )


text = st.sampled_from(
    ["a", "lib:x", "@id", "2020-01-01", " padded ", 'q"\\\n', "é€𝄞", "http://e.org/x", "true"]
)
few = partial(st.lists, max_size=2)
small = st.integers(0, 9)


def record(*required: str, **optional: st.SearchStrategy) -> st.SearchStrategy:
    return st.fixed_dictionaries(dict.fromkeys(required, text), optional=optional)


tagged = st.fixed_dictionaries(
    {"@value": text, "@language": st.sampled_from(["en", "fr", "en-GB"])}
)
note = record(
    "label",
    "description",
    "text",
    shade=text,
    about=st.just(book_iri(2)),
    **{"class": few(st.sampled_from(["https://example.org/c", "urn:x:y"]), unique=True)},
)
chapter = st.builds(
    lambda body, number: {**body, "number": number},
    record("description", notes=few(note)),
    st.integers(-1, 2**63),  # from 1e21 on, REST refuses its own read
)
printed = record("description", pages=small, printed_by=st.just(AUTHOR)).map(
    lambda body: {**body, "type": "PrintFormat"}
)
checksum = record("description", "algorithm", "value")
digital = record("description", file_size=small, checksums=few(checksum)).map(
    lambda body: {**body, "type": "DigitalFormat"}
)
OPTIONAL: dict[str, st.SearchStrategy] = {
    "isbn": text,
    "titles": few(tagged, unique_by=str),
    "authors": few(text, unique=True),
    "published": st.dates().map(str),
    "genre": st.sampled_from(["fiction", "poetry"]),
    "chapters": few(chapter),
    "formats": few(st.one_of(printed, digital)),
    "written_by": st.just(AUTHOR),
    "sequel_of": st.just(book_iri(2)),
    "shelf": st.just(SHELF),
    "assigned_to": few(st.sampled_from([ADA.id, "https://example.org/people/mia"]), unique=True),
    "workflow_status": st.sampled_from(["review:draft", "review:in_review"]),
}
books = record("label", "description", **OPTIONAL)
names = st.sets(st.sampled_from(["label", "description", *OPTIONAL]))
