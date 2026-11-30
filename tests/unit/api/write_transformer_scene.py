"""The scene of the write-transformer tests: books whose label is derived from their author (generic-write-contract design.md, worked example).

Shared by the route tests of the single routes and of the batch (a test module is imported by no other).
"""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

from rdf_persistence.collaboration.services.aggregate_validators import WriteTransformer
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, ToyService

ISBN = "0441013597"
NO_LABEL = {k: v for k, v in DUNE_BODY.items() if k != "label"}


async def label_from_author(old: Any, body: dict, principal: Any, reader: Any) -> dict | None:
    """The transformer of design.md's worked example: the label of a book from the author it names."""
    author = await reader.aggregate(body["written_by"]) if body.get("written_by") else None
    return {"label": f"{body['isbn']} by {author.label}"} if author else None


@asynccontextmanager
async def scene_with(
    rules: Sequence[WriteTransformer], **service: Any
) -> AsyncIterator[tuple[Scene, str]]:
    """A scene whose books are transformed by ``rules``; answers it and the IRI of an author, Frank Herbert."""
    toy = ToyService(write_transformers={"Book": rules}, **service)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        author = await http.post(
            f"{scene.tenant}/authors",
            json={"label": "Frank Herbert", "description": "An author."},
            headers=scene.headers("ada"),
        )
        for rule in rules:  # the scene's own book went through the rules: they start afresh
            calls = getattr(rule, "calls", None)
            if isinstance(calls, list):
                calls.clear()
        yield scene, author.json()["id"]
