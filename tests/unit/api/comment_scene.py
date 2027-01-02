"""The comments of a served toy, and every place that tells of them, for the route tests."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from rdflib import Dataset, Literal, URIRef

from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import OpenedStream
from tests.events_follow import follow, listening, opening, replace
from tests.scene import Scene
from tests.toy_service import ADA, ToyService
from tests.unit.api.transition_scene import library_with
from tests.unit.collaboration.collaboration_data import OA, RP, annotation

REMARK = """
classes:
  Remark:
    title: Remark
    description: A comment with a class IRI of its own and no path.
    is_a: Comment
    class_uri: lib:Remark
    annotations:
      database: tenant
"""
REMARK_IRI = URIRef("https://example.org/ns/library#Remark")
REVIEW = "https://example.org/ns/library/workflows/review"
FOLLOW = "subscription { activities { kind changed { id aggregate { __typename id } } } }"
MOVE = "id from_state_iri to_state_iri started_at_time was_associated_with transition_comment"
SURFACES = pytest.mark.parametrize("surface", ["rest", "graphql"])


def library_with_remark(tmp_path: Path) -> Path:
    schema = library_with(tmp_path)
    text = schema.read_text()
    assert "\nclasses:\n" in text, "the fixture still declares its classes"
    schema.write_text(text.replace("\nclasses:\n", REMARK, 1))
    return schema


def minted(scene: Scene) -> str:
    return str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "comment", "comments"))


def said(scene: Scene, iri: str, text: str, *audience: str) -> list:
    """The triples of a comment on the scene's book, as the toolkit stores them."""
    return annotation(
        iri,
        (v.HAS_TARGET, URIRef(scene.book_iri)),
        (OA.bodyValue, Literal(text)),
        (OA.motivatedBy, OA.commenting),
        *((RP.audience, Literal(role)) for role in audience),
    )


def said_as(
    scene: Scene, iri: str, types: tuple, *audience: str, parent: str | None = None, **links: str
) -> list:
    """The triples of a comment on the scene's book whose record names the classes ``types``."""
    return annotation(
        iri,
        (v.HAS_TARGET, URIRef(scene.book_iri)),
        (OA.bodyValue, Literal("noted")),
        (OA.motivatedBy, OA.replying if parent else OA.commenting),
        *((RP.audience, Literal(role)) for role in audience),
        *([(v.REPLIES_TO, URIRef(parent))] if parent else []),
        *((v.predicate(slot), URIRef(iri)) for slot, iri in links.items()),
        types=types,
    )


async def following(
    streams: set[asyncio.Task], scene: Scene, surface: str, who: str, events: int, **headers: str
) -> "asyncio.Task[OpenedStream]":
    """``who`` follows the tenant over ``surface`` until ``events`` came."""
    if surface == "graphql":
        return await follow(streams, scene, FOLLOW, who=who, events=events, **headers)
    hub = scene.service.kit.hub
    before = hub.followers(scene.tenant_iri)
    task = opening(streams, scene, who, prefix="", events=events, **headers)
    await listening(hub, scene.tenant_iri, before + 1)
    return task


def sent(opened: OpenedStream) -> list[str]:
    return [event.data or "" for event in opened.events]


async def first_id(streams: set[asyncio.Task], scene: Scene) -> str:
    """The id of a change of the book, to resume from; the scene keeps the book's new ETag."""
    task = await following(streams, scene, "rest", ADA, 1)
    scene.book_etag = await replace(scene, scene.book, scene.book_etag, "Before")
    return str((await task).events[0].id)


async def thread(scene: Scene, who: str) -> set[str]:
    page = await scene.http.get(f"{scene.book}/comments", headers=scene.headers(who))
    return {c["id"] for c in page.json()["comments"]}


async def last_of_the_history(scene: Scene, surface: str, who: str) -> str:
    """The newest activity of the book's history, as ``surface`` gives it to ``who``."""
    headers = scene.headers(who)
    if surface == "rest":
        page = await scene.http.get(f"{scene.book}/history", headers=headers)
        return json.dumps(page.json()["items"][-1])
    query = f'{{ rpHistory(id: "{scene.book_iri}") {{ items {{ kind changed {{ id }} }} }} }}'
    page = await scene.http.post(
        f"{scene.tenant}/rp-graphql", json={"query": query}, headers=headers
    )
    return json.dumps(page.json()["data"]["rpHistory"]["items"][-1])


async def referrers(scene: Scene, surface: str, who: str, path: str, iri: str) -> dict:
    """The referrers of a book, as ``surface`` gives them to ``who``."""
    headers = scene.headers(who)
    if surface == "rest":
        return (await scene.http.get(f"{path}/referrers", headers=headers)).json()
    query = f'{{ rpReferrers(id: "{iri}") {{ referrers {{ referrer }} hidden_count }} }}'
    page = await scene.http.post(
        f"{scene.tenant}/rp-graphql", json={"query": query}, headers=headers
    )
    return page.json()["data"]["rpReferrers"]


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
