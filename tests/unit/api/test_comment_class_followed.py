"""A comment class of a consumer with an IRI of its own and no path, on the streams of a tenant (#1324)."""

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.schema.services import vocabulary as v
from tests.events_follow import WEEK, listening, opening, replace
from tests.scene import Scene
from tests.toy_service import ADA, RITA, ToyService
from tests.unit.api.test_graphql_subscription_attacks import bodies, changes, follow
from tests.unit.api.transition_scene import library_with
from tests.unit.collaboration.collaboration_data import OA, RP, SECRET, annotation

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
FOLLOW = "subscription { activities { changed { id aggregate { __typename id } } } }"


def library_with_remark(tmp_path: Path) -> Path:
    schema = library_with(tmp_path)
    text = schema.read_text()
    assert "\nclasses:\n" in text, "the fixture still declares its classes"
    schema.write_text(text.replace("\nclasses:\n", REMARK, 1))
    return schema


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


@pytest.mark.spec("rp-discussion", "A thread shows only what the caller's roles may see")
async def test_a_follower_outside_the_audience_is_sent_no_text_audience_or_target(
    tmp_path: Path, streams: set[asyncio.Task]
) -> None:
    settings = ToolkitSettings(graphql=GraphqlSettings(enabled=True))
    toy = ToyService(schema=library_with_remark(tmp_path), toolkit=settings)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        first = await follow(streams, scene, FOLLOW)
        etag = await replace(scene, scene.book, scene.book_etag, "Before")
        seen = str((await first).events[0].id)
        back = {"Last-Event-ID": seen}

        before = toy.kit.hub.followers(scene.tenant_iri)
        rest = opening(streams, scene, RITA, prefix="", events=2)
        await listening(toy.kit.hub, scene.tenant_iri, before + 1)
        graphql = await follow(streams, scene, FOLLOW, events=2)
        remark = str(toy.kit.iris.mint_aggregate(scene.tenant_iri, "remark", "remarks"))
        said = annotation(
            remark,
            (v.HAS_TARGET, URIRef(scene.book_iri)),
            (OA.bodyValue, Literal(SECRET)),
            (RP.audience, Literal("librarian")),
            types=(REMARK_IRI,),
        )
        async with toy.kit.session(scene.tenant_iri, ADA) as session:
            await session.add_graph(remark, said)
        await toy.kit.relay.run_once()
        async with toy.kit.session(scene.tenant_iri, ADA) as session:
            relayed = await session.outbox.relayed_since(seen, WEEK, datetime.now(UTC))
        assert [iri for iri, graph in relayed or [] if URIRef(remark) in graph.objects()], (
            "the premise: the relay handled the remark's change"
        )
        # two changes of the book after it, so each stream gets past the remark
        etag = await replace(scene, scene.book, etag, "Then")
        await replace(scene, scene.book, etag, "After")

        by_rest = [await rest, await opening(streams, scene, RITA, prefix="", events=2, **back)]
        resumed = await follow(streams, scene, FOLLOW, events=2, **back)
        by_graphql = [await graphql, await resumed]
        for opened in (*by_rest, *by_graphql):
            sent = [event.data or "" for event in opened.events]
            assert any(scene.book_iri in data for data in sent), "the stream went on"
            assert not [d for d in sent if SECRET in d or "librarian" in d], "text or audience"
            assert not [d for d in sent if remark in d and scene.book_iri in d], "the target"
        read = [c for o in by_graphql for body in bodies(o) for c in changes(body)]
        assert not [c for c in read if c["id"] == remark and c["aggregate"]], json.dumps(read)
