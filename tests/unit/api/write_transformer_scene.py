"""The scene of the write-transformer tests: books whose label is derived from their author (generic-write-contract design.md, worked example).

Shared by the route tests of the single routes and of the batch (a test module is imported by no other).
"""

from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from typing import Any

from rdflib import Graph, URIRef

from rdf_persistence.collaboration.services.aggregate_validators import WriteTransformer
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, ToyService

ISBN = "0441013597"
NO_LABEL = {k: v for k, v in DUNE_BODY.items() if k != "label"}


async def label_from_author(old: Any, body: dict, principal: Any, reader: Any) -> dict | None:
    """The transformer of design.md's worked example: the label of a book from the author it names."""
    author = await reader.aggregate(body["written_by"]) if body.get("written_by") else None
    return {"label": f"{body['isbn']} by {author.label}"} if author else None


def derives_nothing(old: Any, body: dict, principal: Any, reader: Any) -> None:
    return None


class SwitchableRule:
    """A transformer installed once, whose ``rule`` a scenario swaps; it keeps what it was called with."""

    def __init__(self, rule: WriteTransformer = derives_nothing) -> None:
        self.rule = rule
        self.calls: list[tuple[Any, dict]] = []

    async def __call__(self, old: Any, body: dict, principal: Any, reader: Any) -> Any:
        self.calls.append((old, body))
        result = self.rule(old, body, principal, reader)
        return await result if hasattr(result, "__await__") else result


def without_minted(value: Any) -> Any:
    """A read of a book without what differs between two writes of it: ids and times."""
    if isinstance(value, dict):
        skipped = {"id", "created", "modified", "contributor"}
        return {k: without_minted(v) for k, v in value.items() if k not in skipped}
    if isinstance(value, list):
        return [without_minted(v) for v in value]
    return value


def shape_of(graph: Graph, iri: str) -> Graph:
    """``graph`` as it is up to the IRI minted for its aggregate, its head's record and the stamps of its write."""
    stamps = {"created", "modified", "contributor"}
    anchor = URIRef("urn:minted")
    shaped = Graph()
    for s, p, o in graph:
        if s == URIRef(f"{iri}/graph") or str(p).rsplit("/", 1)[-1].rsplit("#", 1)[-1] in stamps:
            continue
        shaped.add((anchor if s == URIRef(iri) else s, p, anchor if o == URIRef(iri) else o))
    return shaped


@asynccontextmanager
async def scene_keyed(
    mapping: Mapping[str, Sequence[WriteTransformer]], **service: Any
) -> AsyncIterator[tuple[Scene, str]]:
    """As ``scene_with``, for transformers keyed by any class (a parent of the one written, for instance)."""
    toy = ToyService(write_transformers=mapping, **service)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        author = await http.post(
            f"{scene.tenant}/authors",
            json={"label": "Frank Herbert", "description": "An author."},
            headers=scene.headers("ada"),
        )
        for rules in mapping.values():
            for rule in rules:
                calls = getattr(rule, "calls", None)
                if isinstance(calls, list):
                    calls.clear()
        yield scene, author.json()["id"]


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
