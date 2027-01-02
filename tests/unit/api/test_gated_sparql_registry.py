"""Gated SPARQL offers the graphs of served records only, whatever the registry of a restored tenant lists (rp-sparql-surface)."""

import json
from collections.abc import AsyncIterator, Callable

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    SparqlSettings,
    ToolkitSettings,
)
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.schema.services import vocabulary as v
from tests.dump_helpers import GRAPHS, edited
from tests.scene import Scene, ban_reading
from tests.toy import graph_of
from tests.toy_service import ADA, DUNE_BODY, EXAMPLE_POLICY, ToyService, principal_of

pytestmark = pytest.mark.spec(
    "rp-sparql-surface", "A gated SPARQL endpoint answers from the graphs the caller may read"
)

BOOK = URIRef("http://purl.org/ontology/bibo/Book")


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    """A tenant with one book, gated SPARQL on, whose service lets the role ``restorer`` restore."""
    toy = ToyService(toolkit=ToolkitSettings(sparql=SparqlSettings(enabled=True)))
    toy.kit.settings.tenant_restorer_roles = ["restorer"]
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def loaded_graph(scene: Scene) -> str:
    """A file loaded for the scene's book and registered as its loaded graph."""
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        book = scene.book_iri
        data = f"<{book}> <{v.ENTITY}> <{book}> .".encode()
        loaded = await session.load_graph(book, data, rdf_format=RdfFormat.TURTLE)
        graph, _, version = await session.get_graph(book)
        await session.replace_graph(book, list(graph), version, loaded_graphs=[loaded])
    return str(loaded)


async def restored_listing(scene: Scene, graph: str, book: str) -> Scene:
    """The scene's tenant dumped and restored over HTTP, its registry listing ``graph`` as an aggregate of
    ``book``, which ``graph`` types as a book."""
    registry = scene.service.kit.iris.registry(scene.tenant_iri)
    lines = (
        f"<{graph}> <{v.REGISTRY_KIND}> <{v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]}> <{registry}> .\n"
        f"<{graph}> <{v.REGISTRY_OWNED_BY}> <{book}> <{registry}> .\n"
        f"<{book}> <{RDF.type}> <{BOOK}> <{graph}> .\n"
    )
    dump = await scene.http.get(f"{scene.tenant}/dump", headers=scene.headers(ADA))
    made = await scene.http.post(
        "/libraries/restore",
        content=edited(dump.content, GRAPHS, lambda quads: quads + lines.encode()),
        headers=scene.headers(ADA, "restorer"),
    )
    assert made.status_code == 201, made.text
    copy = Scene(scene.service, scene.http)
    copy.tenant, copy.tenant_iri = made.headers["location"], made.json()["id"]
    return copy


async def rows_in(scene: Scene, graph: str) -> list[dict]:
    """What Ada reads over the gated SPARQL route of the typed subjects of ``graph``."""
    text = f"SELECT ?s ?t WHERE {{ GRAPH <{graph}> {{ ?s a ?t }} }}"
    answer = await scene.http.get(
        f"{scene.tenant}/rp-sparql", params={"query": text}, headers=scene.headers(ADA)
    )
    assert answer.status_code == 200, answer.text
    return json.loads(answer.text)["results"]["bindings"]


async def comment_graph(scene: Scene) -> str:
    """The graph of a comment for librarians only on the scene's book."""
    made = await scene.http.post(
        f"{scene.book}/comments",
        json={"body_value": "for librarians", "comment_audience": ["librarian"]},
        headers=scene.headers(ADA),
    )
    assert made.status_code == 201, made.text
    return graph_of(made.json()["id"])


GRAPH_OF: dict[str, Callable[[Iris, str], URIRef]] = {
    "provenance": Iris.provenance,
    "registry": Iris.registry,
    "meta": Iris.meta,
}


@pytest.mark.parametrize(
    ("name", "hides"),
    [
        pytest.param("provenance", True, id="provenance-one-hidden"),
        pytest.param("registry", True, id="registry-one-hidden"),
        pytest.param("registry", False, id="registry-nothing-hidden"),
        pytest.param("meta", True, id="meta-one-hidden"),
        pytest.param("meta", False, id="meta-nothing-hidden"),
        pytest.param("loaded", True, id="loaded-one-hidden"),
        pytest.param("loaded", False, id="loaded-nothing-hidden"),
        pytest.param("comment", True, id="comment-one-hidden"),
        pytest.param("comment", False, id="comment-nothing-hidden"),
    ],
)
async def test_a_restored_registry_adds_only_graphs_of_served_records(
    scene: Scene, name: str, hides: bool
) -> None:
    iris = scene.service.kit.iris
    made = await scene.http.post(
        f"{scene.tenant}/books", json=DUNE_BODY, headers=scene.headers(ADA)
    )
    read = made.json()["id"]
    if name == "loaded":
        graph = await loaded_graph(scene)
    elif name == "comment":
        graph = await comment_graph(scene)
    else:
        graph = str(GRAPH_OF[name](iris, scene.tenant_iri))
    copy = await restored_listing(scene, graph, read)

    def moved(iri: str) -> str:
        return iri.replace(iris.tenant_id_of(scene.tenant_iri), iris.tenant_id_of(copy.tenant_iri))

    if hides:
        await ban_reading(copy, moved(scene.book_iri))
    assert await rows_in(copy, graph_of(moved(read))), "the readable book's own graph is offered"
    assert await rows_in(copy, moved(graph)) == [], f"the {name} graph is not offered"


async def test_a_record_s_own_graph_is_offered_under_an_iri_policy_of_the_service() -> None:
    """No template of a policy names a record's own graph: `layout.graph_iri` does, under each."""
    toy = ToyService(
        iri_policy=EXAMPLE_POLICY, toolkit=ToolkitSettings(sparql=SparqlSettings(enabled=True))
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        assert await rows_in(scene, graph_of(scene.book_iri)), "the book's own graph is offered"
