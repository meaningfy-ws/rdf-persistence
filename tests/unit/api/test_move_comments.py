"""The comment of a workflow move is told of to its audience, wherever the move is read: the list of
moves, the history and the event stream. The audience counts when the move is read, not when it is made."""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.workflow.domain.generated.rp_workflow import Transition
from tests.events_follow import replace
from tests.relay_helpers import triples
from tests.scene import Scene, commenting_rules
from tests.toy import toy_mapper
from tests.toy_service import ADA, RITA, ToyService, principal_of
from tests.unit.api.comment_scene import (
    MOVE,
    REVIEW,
    SURFACES,
    first_id,
    following,
    last_of_the_history,
    minted,
    said,
    thread,
)
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS, written

COMMAND = "The event stream sends a command to its comment's audience"
HISTORY = "An aggregate's history follows a comment's audience"
MOVES = "The moves of an aggregate follow a comment's audience"
SINCE = pytest.mark.parametrize(
    ("since", "told"),
    [
        (None, {ADA, RITA}),
        ("limited", {ADA}),
        ("limited in the commit", {ADA}),
        ("removed", set()),
    ],
)


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


@pytest.fixture
async def scene(tmp_path: Path) -> AsyncIterator[Scene]:
    toy = ToyService(
        rules=commenting_rules(),
        toolkit=ToolkitSettings(graphql=GraphqlSettings(enabled=True)),
        workflows=[written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS)],
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        made = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        yield made


async def moved(scene: Scene, since: str | None) -> str:
    """ada moves the book with a comment for everyone, which is ``since`` limited to librarians or
    removed; the comment's IRI."""
    if since == "limited in the commit":
        return await moved_by_the_application(scene)
    done = await scene.http.post(
        f"{scene.book}/transitions",
        json={"target_state": "in_review", "comment": "ready"},
        headers={**scene.headers(ADA), "If-Match": scene.book_etag},
    )
    assert done.status_code == 200, done.text
    scene.book_etag = done.headers["etag"]
    (posted,) = await thread(scene, ADA)
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(posted)
        if since == "limited":
            await session.replace_graph(posted, said(scene, posted, "ready", "librarian"), version)
        elif since == "removed":
            await session.remove(posted, version)
    return posted


async def moved_by_the_application(scene: Scene) -> str:
    """One commit of the application records a move of the book and a comment for librarians; its IRI."""
    book, posted = scene.book_iri, minted(scene)
    move = Transition(
        id=new_activity_id(),
        used_resource=book,
        from_state_iri=f"{REVIEW}/draft",
        to_state_iri=f"{REVIEW}/in_review",
        transition_comment=posted,
    )
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(book)
        async with session.transaction(served=toy_mapper().served(move)) as transaction:
            version = await transaction.replace_graph(book, triples(book), version)
            await transaction.add_graph(posted, said(scene, posted, "ready", "librarian"))
    scene.book_etag = f'"{version}"'
    return posted


def assert_the_move(move: dict, posted: str, *, told: bool) -> None:
    """``move`` says who moved the book, when and to what; it names ``posted`` only when ``told``."""
    assert move["to_state_iri"].endswith("in_review")
    assert move["from_state_iri"]
    assert move["started_at_time"]
    assert move["was_associated_with"] == [principal_of(ADA)]
    assert move.get("transition_comment") == (posted if told else None)
    assert (posted in json.dumps(move)) == told


@pytest.mark.spec("rp-service-api", MOVES, "a move whose comment is limited or removed since")
@SURFACES
@SINCE
async def test_the_moves_name_a_comment_to_whom_its_thread_shows_it(
    scene: Scene, surface: str, since: str | None, told: set[str]
) -> None:
    posted = await moved(scene, since)
    query = f'{{ rpTransitions(id: "{scene.book_iri}") {{ total transitions {{ {MOVE} }} }} }}'
    for who in (ADA, RITA):
        headers = scene.headers(who)
        if surface == "rest":
            answer = await scene.http.get(f"{scene.book}/transitions", headers=headers)
            (move,) = answer.json()["transitions"]
            assert ("transition_comment" in move) == (who in told), "no slot says one was given"
        else:
            answer = await scene.http.post(
                f"{scene.tenant}/rp-graphql", json={"query": query}, headers=headers
            )
            (move,) = answer.json()["data"]["rpTransitions"]["transitions"]
        assert_the_move(move, posted, told=who in told)


@pytest.mark.spec("rp-service-api", HISTORY, "a move whose comment is limited or removed since")
@SURFACES
@SINCE
async def test_the_history_gives_a_move_with_its_comment_to_whom_its_thread_shows_it(
    scene: Scene, surface: str, since: str | None, told: set[str]
) -> None:
    posted = await moved(scene, since)
    for who in (ADA, RITA):
        move = json.loads(await last_of_the_history(scene, surface, who))
        if surface == "rest":
            assert_the_move(move, posted, told=who in told)
            assert ("transition_comment" in move) == (who in told), "no slot says one was given"
        else:  # an item of ``rpHistory`` has no slot of the command
            assert move["kind"] == "Transition"
            assert posted not in json.dumps(move)


@pytest.mark.spec("rp-events", COMMAND, "a move whose comment is limited or removed since")
@SURFACES
@SINCE
async def test_a_follower_is_sent_a_move_with_its_comment_when_its_thread_shows_it(
    scene: Scene,
    streams: set[asyncio.Task],
    surface: str,
    since: str | None,
    told: set[str],
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    # the move, the comment's own change for whom sees it, and the book's change at the end
    events = {ADA: 3 if since == "limited" else 2, RITA: 2}
    live = {who: await following(streams, scene, surface, who, n) for who, n in events.items()}
    async with scene.service.kit.relay.paused():  # so a live event is sent after ``since``
        posted = await moved(scene, since)
    await scene.service.kit.relay.run_once()
    resumed = {
        who: await following(streams, scene, surface, who, n, **back) for who, n in events.items()
    }
    await replace(scene, scene.book, scene.book_etag, "After")
    for who, task in [*live.items(), *resumed.items()]:
        event = (await task).events[0]
        assert scene.book_iri in event.data
        assert "Transition" in f"{event.event} {event.data}"
        assert (posted in event.data) == (who in told), who
        if surface == "rest":
            assert_the_move(json.loads(event.data), posted, told=who in told)
            assert ("transition_comment" in event.data) == (who in told)
