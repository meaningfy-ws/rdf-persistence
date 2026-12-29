"""A slot that refers to a comment is served as the comment's IRI, over HTTP and GraphQL (#1324)."""

from pathlib import Path

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.core.domain.media import JSON, JSON_LD, TURTLE
from rdf_persistence.schema.services import vocabulary as v
from tests.scene import Scene
from tests.toy_service import ADA, DUNE_BODY, RITA, ToyService
from tests.unit.api.transition_scene import library_with
from tests.unit.collaboration.collaboration_data import OA, RP, SECRET, annotation

SHELF = "    slot_uri: lib:shelf\n    range: Shelf\n"


@pytest.mark.spec(
    "rp-generation",
    "A served class holds no comment in its body",
    "a slot that refers to a comment",
)
async def test_a_slot_that_refers_to_a_comment_is_served_as_its_iri(tmp_path: Path) -> None:
    schema = library_with(tmp_path, (SHELF, SHELF.replace("Shelf", "Comment")))
    settings = ToolkitSettings(graphql=GraphqlSettings(enabled=True))
    toy = ToyService(schema=schema, toolkit=settings)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        comment = str(toy.kit.iris.mint_aggregate(scene.tenant_iri, "rp-comment", "rp-comments"))
        said = annotation(
            comment,
            (v.HAS_TARGET, URIRef(scene.book_iri)),
            (OA.bodyValue, Literal(SECRET)),
            (RP.audience, Literal("librarian")),
        )
        async with toy.kit.session(scene.tenant_iri, ADA) as session:
            await session.add_graph(comment, said)
        books, reader = f"{scene.tenant}/books", scene.headers(RITA)
        body = {**DUNE_BODY, "label": "Refers", "shelf": comment}
        made = await http.post(books, json=body, headers=scene.headers(ADA))
        assert made.status_code == 201, made.text

        book = made.headers["location"]
        answers = [
            await http.get(url, headers={**reader, "Accept": accept})
            for url, accept in ((book, JSON), (book, JSON_LD), (book, TURTLE), (books, JSON))
        ]
        query = {"query": "{ bookPage { items { id shelf } } }"}
        answers.append(await http.post(f"{scene.tenant}/rp-graphql", json=query, headers=reader))
        assert answers[0].json()["shelf"] == comment, "the slot's value is the IRI"
        for answer in answers:
            assert answer.status_code == 200, answer.text
            assert comment in answer.text, "the reference is served"
            assert SECRET not in answer.text, "the text is the comment routes' to serve"
