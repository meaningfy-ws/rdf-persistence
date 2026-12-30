"""A comment is told to its audience whatever class its record names: a class below ``Comment`` with an
IRI of its own, no class, or several.

Every stream ends with a change of the book, which must be the last thing to arrive.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.discussion.domain.generated.rp_discussion import PostReply
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from tests.events_follow import another_book, replace
from tests.relay_helpers import triples
from tests.scene import Scene, commenting_rules
from tests.toy import toy_mapper
from tests.toy_service import ADA, RITA, ToyService, principal_of
from tests.unit.api.test_comment_class_followed import REMARK_IRI, library_with_remark
from tests.unit.api.test_comment_events import first_id, following, last_of_the_history, sent
from tests.unit.collaboration.collaboration_data import OA, RP, annotation

FOREIGN = URIRef("http://a.example/Note")  # sorts before every class of the schema
TYPES = {
    "a class of its own": (REMARK_IRI,),
    "no class": (),
    "both classes": (v.ANNOTATION, REMARK_IRI),
    "a class of its own and a foreign one": (REMARK_IRI, FOREIGN),
}
KINDS = pytest.mark.parametrize("types", TYPES.values(), ids=TYPES.keys())
SURFACES = pytest.mark.parametrize("surface", ["rest", "graphql"])


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


@pytest.fixture
async def scene(tmp_path: Path) -> AsyncIterator[Scene]:
    settings = ToolkitSettings(graphql=GraphqlSettings(enabled=True))
    toy = ToyService(
        schema=library_with_remark(tmp_path), rules=commenting_rules(), toolkit=settings
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        made = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        yield made


def minted(scene: Scene) -> str:
    return str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "comment", "comments"))


def said(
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


async def stored(
    scene: Scene, types: tuple, *audience: str, parent: str | None = None, **links: str
) -> str:
    """The IRI of a comment on the scene's book, stored by a commit of its own."""
    new = minted(scene)
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        await session.add_graph(new, said(scene, new, types, *audience, parent=parent, **links))
    return new


@pytest.mark.spec(
    "rp-events", "The event stream follows a comment's audience", "a comment of any class"
)
@SURFACES
@KINDS
async def test_each_follower_is_sent_the_comments_of_any_class_its_roles_may_see(
    scene: Scene, streams: set[asyncio.Task], surface: str, types: tuple
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    live = {
        who: await following(streams, scene, surface, who, n) for who, n in ((ADA, 4), (RITA, 2))
    }
    limited = await stored(scene, types, "librarian")
    below = await stored(scene, types, parent=limited)
    everyone = await stored(scene, types)
    await scene.service.kit.relay.run_once()
    resumed = {
        who: await following(streams, scene, surface, who, n, **back)
        for who, n in ((ADA, 4), (RITA, 2))
    }
    await replace(scene, scene.book, scene.book_etag, "After")
    for who, told in ((ADA, [limited, below, everyone]), (RITA, [everyone])):
        for opened in (await live[who], await resumed[who]):
            *comments, last = sent(opened)
            assert len(comments) == len(told), who
            assert all(c in data for c, data in zip(told, comments, strict=True)), who
            assert scene.book_iri in last, f"the book's change comes last for {who}"


@pytest.mark.spec(
    "rp-events", "The event stream follows a comment's audience", "a comment of any class"
)
@KINDS
async def test_a_comment_of_any_class_deleted_since_is_sent_to_nobody(
    scene: Scene, streams: set[asyncio.Task], types: tuple
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    gone = await stored(scene, types)
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(gone)
        await session.remove(gone, version)
    await scene.service.kit.relay.run_once()
    resumed = await following(streams, scene, "rest", ADA, 1, **back)
    await replace(scene, scene.book, scene.book_etag, "After")
    (data,) = sent(await resumed)
    assert scene.book_iri in data
    assert gone not in data


@pytest.mark.spec(
    "rp-service-api",
    "An aggregate's history follows a comment's audience",
    "a comment saved with a book",
)
@SURFACES
@KINDS
@pytest.mark.parametrize("limited", ["the reply", "the comment answered"])
async def test_the_history_tells_of_a_comment_of_any_class_to_its_audience(
    scene: Scene, surface: str, types: tuple, limited: str
) -> None:
    kit, book, new = scene.service.kit, scene.book_iri, minted(scene)
    parent = await stored(scene, types, *(["librarian"] if limited != "the reply" else []))
    post = PostReply(id=new_activity_id(), used_resource=book, replies_to=parent)
    audience = ["librarian"] if limited == "the reply" else []
    async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(book)
        async with session.transaction(served=toy_mapper().served(post)) as transaction:
            await transaction.replace_graph(book, triples(book), version)
            await transaction.add_graph(new, said(scene, new, types, *audience, parent=parent))
    for who in (ADA, RITA):
        item = await last_of_the_history(scene, surface, who)
        assert book in item, f"the book's change is in the history {who} reads"
        found = {s for s in ("PostReply", "used_resource", "replies_to", parent) if s in item}
        assert bool(found) == (who == ADA), f"{who} is given {found}"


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


@pytest.mark.spec(
    "rp-reverse-references", "Referrers the caller may not read are counted, not listed"
)
@SURFACES
@KINDS
async def test_a_comment_of_any_class_is_a_listed_referrer_for_its_audience(
    scene: Scene, surface: str, types: tuple
) -> None:
    other, path, _ = await another_book(scene)
    limited = await stored(scene, types, "librarian", comment_references=other)
    below = await stored(scene, types, parent=limited, comment_references=other)
    everyone = await stored(scene, types, comment_references=other)
    listed, hidden = {}, {}
    for who in (ADA, RITA):
        for at, iri in ((path, other), (scene.book, scene.book_iri)):
            page = await referrers(scene, surface, who, at, iri)
            listed[who, iri] = json.dumps(page["referrers"])
            hidden[who, iri] = page["hidden_count"]
    for iri in (other, scene.book_iri):
        assert not [c for c in (limited, below) if c in listed[RITA, iri]]
        assert hidden[ADA, iri] == 0
    if types:  # a record with no class is no referrer
        assert all(c in listed[ADA, other] for c in (limited, below, everyone))
        assert everyone in listed[RITA, other]
        assert hidden[RITA, other] == 2


@pytest.mark.spec(
    "rp-discussion",
    "A comment follows its audience whatever class it names",
    "a record that is no valid comment",
)
@SURFACES
async def test_an_annotation_with_no_text_is_a_listed_referrer_unless_it_names_an_audience(
    scene: Scene, surface: str
) -> None:
    other, path, _ = await another_book(scene)
    limited, own = minted(scene), minted(scene)
    link = (v.predicate("comment_references"), URIRef(other))
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        await session.add_graph(
            limited, annotation(limited, link, (RP.audience, Literal("librarian")))
        )
        await session.add_graph(own, annotation(own, link))
    for who in (ADA, RITA):
        page = await referrers(scene, surface, who, path, other)
        assert [item["referrer"] for item in page["referrers"]] == [own]
        assert page["hidden_count"] == 1


@pytest.mark.spec("rp-discussion", "A comment follows its audience whatever class it names")
@SURFACES
async def test_a_record_with_no_class_that_is_no_comment_is_sent_as_any_aggregate(
    scene: Scene, streams: set[asyncio.Task], surface: str
) -> None:
    live = await following(streams, scene, surface, RITA, 1)
    own = minted(scene)
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        await session.add_graph(own, annotation(own, (OA.bodyValue, Literal("a note")), types=()))
    await scene.service.kit.relay.run_once()
    (data,) = sent(await live)
    assert own in data
