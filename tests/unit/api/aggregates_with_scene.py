"""A tenant of authors and books for the reads by slot value, over the toy service (both tiers)."""

import httpx
from rdflib import URIRef

from rdf_persistence.api.entrypoints.kit import ServiceKit
from tests.toy_service import DUNE_BODY, ToyService, principal_of


async def author_at(http: httpx.AsyncClient, toy: ToyService, tenant: str, label: str) -> str:
    """The IRI of a new author of the tenant at the path ``tenant``."""
    made = await http.post(
        f"{tenant}/authors", json={"label": label, "description": "d"}, headers=toy.bearer("ada")
    )
    assert made.status_code == 201, made.text
    return str(made.json()["id"])


async def book_at(
    http: httpx.AsyncClient, toy: ToyService, tenant: str, label: str, written_by: str
) -> str:
    """The IRI of a new book written by ``written_by``."""
    made = await http.post(
        f"{tenant}/books",
        json={**DUNE_BODY, "label": label, "written_by": written_by},
        headers=toy.bearer("ada"),
    )
    assert made.status_code == 201, made.text
    return str(made.json()["id"])


async def share_a_chapter(kit: ServiceKit, tenant_iri: str, owner: str, other: str) -> str:
    """Store ``owner``'s chapter in ``other``'s graph too (RISK-11); the chapter's IRI."""
    async with kit.session(tenant_iri, principal_of("ada")) as session:
        stored, graph, _ = await session.get_graph(owner)
        parts = {s for s in stored.subjects() if s not in (URIRef(owner), graph)}
        links = [(p, o) for s, p, o in stored if s == URIRef(owner) and o in parts]
        own, other_graph, version = await session.get_graph(other)
        kept = [(s, p, o) for s, p, o in own if s != other_graph]
        shared = [(URIRef(other), p, o) for p, o in links]
        part_triples = [(s, p, o) for s, p, o in stored if s in parts]
        await session.replace_graph(other, [*kept, *shared, *part_triples], version)
    return str(links[0][1])
