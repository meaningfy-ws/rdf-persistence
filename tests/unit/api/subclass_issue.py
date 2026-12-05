"""A magazine or special issue stored straight under the magazines' path, for the subclass route tests."""

from dataclasses import dataclass
from typing import Any

import httpx

from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.aggregate_reads import READ_GRAPH
from tests.scene import Scene


@dataclass
class Issue:
    """A stored aggregate, with the way to reach and to replace it."""

    scene: Scene
    iri: str
    version: str

    @property
    def url(self) -> str:
        return f"{self.scene.tenant}/magazines/{self.iri.rsplit('/', 1)[1]}"

    async def read(self, **headers: str) -> httpx.Response:
        return await self.scene.http.get(self.url, headers=self.scene.headers("ada", **headers))

    async def put(self, body: dict[str, Any]) -> httpx.Response:
        headers = self.scene.headers("ada", **{"If-Match": f'"{self.version}"'})
        return await self.scene.http.put(self.url, json={"id": self.iri, **body}, headers=headers)

    def operation(self, body: dict[str, Any]) -> dict[str, Any]:
        return {
            "method": "PUT",
            "rp_path": "magazines",
            "id": self.iri.rsplit("/", 1)[1],
            "if_match": f'"{self.version}"',
            "body": {"id": self.iri, **body},
        }

    async def batch(self, *operations: dict[str, Any]) -> httpx.Response:
        return await self.scene.http.post(
            f"{self.scene.tenant}/rp-transactions",
            json={"operations": list(operations)},
            headers=self.scene.headers("ada"),
        )


def stored_graph_reads(scene: Scene, iri: str) -> int:
    """How many times the store was asked for the aggregate's graph, as ``Session.get_graph`` asks."""
    text = fill(READ_GRAPH, graph=term(graph_iri(iri)))
    return scene.service.store.sent("query").count(text)  # type: ignore[attr-defined]


def batch_graph_reads(scene: Scene, iris: list[str]) -> int:
    """How many times the store was asked for the graphs of ``iris``, summed over them."""
    return sum(stored_graph_reads(scene, iri) for iri in iris)


async def store(scene: Scene, cls_name: str, body: dict[str, Any]) -> Issue:
    """Write an aggregate of ``cls_name`` under the magazines' path, straight to the store."""
    kit = scene.service.kit
    iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "magazine", "magazines"))
    triples = kit.documents.expand({"id": iri, **body}, kit.view.get_class(cls_name))
    async with kit.session(scene.tenant_iri, "ada") as session:
        version = await session.add_graph(iri, triples)
    return Issue(scene, iri, version)
