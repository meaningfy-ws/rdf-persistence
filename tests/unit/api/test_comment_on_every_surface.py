"""One comment of an application's own class, limited to a role and stored with a move of a book: every
place that tells of the commit names the comment to its audience only, and gated SPARQL to nobody."""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    SparqlSettings,
    ToolkitSettings,
)
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.workflow.domain.generated.rp_workflow import Transition
from tests.events_follow import another_book, replace
from tests.relay_helpers import triples
from tests.scene import Scene, commenting_rules
from tests.toy import toy_mapper
from tests.toy_service import ADA, RITA, ToyService, principal_of
from tests.unit.api.comment_scene import (
    MOVE,
    REMARK_IRI,
    REVIEW,
    SURFACES,
    answered,
    first_id,
    following,
    last_of_the_history,
    library_with_remark,
    minted,
    referrers,
    said_as,
    sent,
)
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS, written


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


async def moves(scene: Scene, surface: str, who: str) -> str:
    """The moves of the scene's book, as ``surface`` gives them to ``who``."""
    headers = scene.headers(who)
    if surface == "rest":
        answer = await scene.http.get(f"{scene.book}/transitions", headers=headers)
    else:
        query = f'{{ rpTransitions(id: "{scene.book_iri}") {{ total transitions {{ {MOVE} }} }} }}'
        path = f"{scene.tenant}/rp-graphql"
        answer = await scene.http.post(path, json={"query": query}, headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.text


async def moved_with_a_remark(scene: Scene, other: str) -> str:
    """One commit moves the book and stores a remark for librarians, which refers to ``other``; its IRI."""
    book, remark = scene.book_iri, minted(scene)
    move = Transition(
        id=new_activity_id(),
        used_resource=book,
        from_state_iri=f"{REVIEW}/draft",
        to_state_iri=f"{REVIEW}/in_review",
        transition_comment=remark,
    )
    about = said_as(scene, remark, (REMARK_IRI,), "librarian", comment_references=other)
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(book)
        async with session.transaction(served=toy_mapper().served(move)) as transaction:
            version = await transaction.replace_graph(book, triples(book), version)
            await transaction.add_graph(remark, about)
    scene.book_etag = f'"{version}"'
    await scene.service.kit.relay.run_once()
    return remark


@pytest.mark.spec("rp-discussion", "A comment follows its audience whatever class it names")
@pytest.mark.spec("rp-sparql-surface", "Gated SPARQL offers no comment activity")
@SURFACES
async def test_a_comment_of_an_own_class_is_named_to_its_audience_only_wherever_it_is_read(
    tmp_path: Path,
    streams: set[asyncio.Task],
    surface: str,
) -> None:
    toy = ToyService(
        schema=library_with_remark(tmp_path),
        rules=commenting_rules(),
        toolkit=ToolkitSettings(
            graphql=GraphqlSettings(enabled=True), sparql=SparqlSettings(enabled=True)
        ),
        workflows=[written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS)],
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        other, path, _ = await another_book(scene)
        back = {"Last-Event-ID": await first_id(streams, scene)}
        live = {who: await following(streams, scene, surface, who, 1) for who in (ADA, RITA)}
        remark = await moved_with_a_remark(scene, other)

        lived = {who: "".join(sent(await task)) for who, task in live.items()}  # all have left

        told: dict[str, dict[str, str]] = {}
        for who in (ADA, RITA):
            resumed = await following(streams, scene, surface, who, 2, **back)
            told[who] = {
                "the moves": await moves(scene, surface, who),
                "the history": await last_of_the_history(scene, surface, who),
                "the referrers": json.dumps(
                    [
                        await referrers(scene, surface, who, scene.book, scene.book_iri),
                        await referrers(scene, surface, who, path, other),
                    ]
                ),
                "the live stream": lived[who],
            }
            await replace(scene, path, await etag_of(scene, path), "Persuasion")
            told[who]["the resumed stream"] = "".join(sent(await resumed))
        queried = await answered(toy, http, scene.tenant_iri, RITA)

    names = (remark, str(REMARK_IRI))
    assert not [place for place, text in told[RITA].items() if any(n in text for n in names)]
    assert not queried & set(names), "gated SPARQL"
    assert scene.book_iri in queried, "the premise: the move of the book is found"
    named = {place for place, text in told[ADA].items() if remark in text}
    history = {"the history"} if surface == "rest" else set()  # rpHistory gives no slot of a move
    assert named >= {"the moves", "the referrers", "the live stream", "the resumed stream"}
    assert named >= history, "a librarian is told everywhere"


async def etag_of(scene: Scene, path: str) -> str:
    return (await scene.http.get(path, headers=scene.headers(ADA))).headers["etag"]
