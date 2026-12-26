"""Attacks on who the GraphQL mutations write and read for (graphql-read-write 2.11; D-9, D-20).

Attacks 1 to 4: another tenant, a right on one book, a reader and an agent, a result not all
readable. Each asks for what must stay refused, or for what the HTTP API answers, and looks at what
is stored.
"""

from typing import Any

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from tests.feature.protected_slots_steps import policy_with
from tests.scene import ban_reading
from tests.toy_mcp import policy_of
from tests.toy_service import ADA, DUNE_BODY, RITA, principal_of
from tests.unit.api.graphql_attacks import (
    ACTS,
    AGENT,
    HERBERT,
    NEW,
    REFUSED,
    WRITES,
    agent_headers,
    current,
    one_book_caller,
    over_rest,
    refused_as_rest,
    second_tenant,
    stored_text,
    variables_of,
)
from tests.unit.api.graphql_writes import library, made, post, problems, rest, same_problem

ONE_BOOK = pytest.mark.spec("rp-graphql-surface", WRITES, "a caller with a right on one book only")
pytestmark = pytest.mark.spec("rp-graphql-surface", WRITES)


# -- 1: another tenant -----------------------------------------------------------------------------


@REFUSED
@pytest.mark.parametrize("owner", ["omar", ADA], ids=["a stranger's", "the caller's other"])
@pytest.mark.parametrize("act", ["update", "move", "delete"])
async def test_another_tenant_s_book_is_refused_as_rest_does(act: str, owner: str) -> None:
    async with library() as scene:
        theirs = await second_tenant(scene, owner)
        await refused_as_rest(scene, act, theirs["book"], theirs["version"])


async def test_a_create_is_stored_in_the_tenant_of_the_path_only() -> None:
    async with library() as scene:
        theirs = await second_tenant(scene, ADA)
        quads = set((await stored_text(scene)).splitlines())
        answer = await post(scene, ACTS["create"], i=NEW)
        iri = answer["data"]["createBook"]["id"]
        added = set((await stored_text(scene)).splitlines()) - quads
        assert iri.startswith(scene.tenant_iri), "minted in the path's tenant"
        assert added, "something was stored"
        assert not [q for q in added if theirs["tenant"] in q], "nothing in theirs"


@REFUSED
@pytest.mark.parametrize("slot", ["written_by", "chapters"])
async def test_an_update_takes_nothing_of_another_tenant_that_rest_refuses(slot: str) -> None:
    async with library() as scene:
        theirs = await second_tenant(scene, "omar")
        author = f"{theirs['tenant']}/authors/unknown"
        value: Any = author if slot == "written_by" else [{"id": theirs["chapter"], "number": 1}]
        version = scene.book_etag.strip('"')
        answer = await post(
            scene,
            "mutation($id: ID!, $v: String!, $s: BookPatch!) {"
            " updateBook(id: $id, version: $v, set: $s) { id } }",
            id=scene.book_iri,
            v=version,
            s={slot: value},
        )
        refused = await scene.http.put(
            scene.book,
            json={**DUNE_BODY, slot: value},
            headers=scene.headers(ADA, **{"If-Match": scene.book_etag}),
        )
        assert refused.status_code >= 400, refused.text
        same_problem(answer, refused)
        assert await current(scene, scene.book_iri) == version, "unchanged"


# -- 2: a right on one book ------------------------------------------------------------------------


@ONE_BOOK
@pytest.mark.parametrize(
    ("act", "mine"),
    [("delete", True), ("move", False), ("delete", False), ("update", False), ("create", False)],
)
async def test_a_right_on_one_book_is_no_right_to_more(act: str, mine: bool) -> None:
    async with library() as scene:
        own = await one_book_caller(scene)
        iri = own if mine else scene.book_iri
        await refused_as_rest(scene, act, iri, await current(scene, iri), scene.headers("mia"))


@ONE_BOOK
async def test_the_one_book_is_updated() -> None:
    async with library() as scene:
        own = await one_book_caller(scene)
        version = await current(scene, own)
        answer = await post(scene, ACTS["update"], headers=scene.headers("mia"), id=own, v=version)
        assert answer["data"]["updateBook"]["label"] == "Retitled", answer


# -- 3: a reader and an agent under a ceiling ------------------------------------------------------

CEILINGS_REFUSING = [
    *(("create", c) for c in ([Action.READ], [Action.READ, Action.DELETE])),
    *(("update", c) for c in ([Action.READ], [Action.READ, Action.DELETE])),
    *(("move", c) for c in ([Action.READ], [Action.ANNOTATE])),
    *(("delete", c) for c in ([Action.READ], [Action.READ, Action.MODIFY])),
]


@REFUSED
@pytest.mark.parametrize(("act", "ceiling"), CEILINGS_REFUSING)
async def test_an_agent_under_a_ceiling_is_refused_as_over_rest(
    act: str, ceiling: list[Action]
) -> None:
    rules = policy_of({principal_of(AGENT): ceiling})
    async with library(toy_args={"rules": rules}) as scene:
        version = scene.book_etag.strip('"')
        await refused_as_rest(scene, act, scene.book_iri, version, agent_headers(scene, ADA))


@REFUSED
@pytest.mark.parametrize("act", list(ACTS))
async def test_a_reader_is_refused_as_over_rest(act: str) -> None:
    async with library() as scene:
        version = scene.book_etag.strip('"')
        await refused_as_rest(scene, act, scene.book_iri, version, scene.headers(RITA))


@pytest.mark.parametrize("act", list(ACTS))
async def test_an_agent_with_an_empty_ceiling_gets_rest_s_status(act: str) -> None:
    async with library(toy_args={"rules": policy_of({principal_of(AGENT): []})}) as scene:
        version, headers = scene.book_etag.strip('"'), agent_headers(scene, ADA)
        before = await stored_text(scene)
        answer = await scene.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": ACTS[act], "variables": variables_of(act, scene.book_iri, version)},
            headers=headers,
        )
        refused = await over_rest(scene, act, scene.book_iri, version, headers)
        assert answer.status_code == refused.status_code == 403, answer.text
        assert await stored_text(scene) == before, "nothing written"


# -- 4: a result the caller may not read in full ---------------------------------------------------


async def test_a_hidden_slot_is_kept_and_never_answered() -> None:
    """mia changes her one book; ``published`` is for cataloguers (a modifier of a slot reads it)."""
    async with library(toy_args={"rules": policy_with("published")}) as scene:
        own = await one_book_caller(scene)
        put = await scene.http.put(
            f"{scene.tenant}/books/{own.rsplit('/', 1)[1]}",
            json={**DUNE_BODY, "label": "Own", "published": "1965-08-01"},
            headers=scene.headers(ADA, **{"If-Match": f'"{await current(scene, own)}"'}),
        )
        assert put.status_code == 200, put.text
        answer = await post(
            scene,
            "mutation($id: ID!, $v: String!) {"
            ' updateBook(id: $id, version: $v, set: {label: "l"}) { label published } }',
            headers=scene.headers("mia"),
            id=own,
            v=await current(scene, own),
        )
        assert answer == {"data": {"updateBook": {"label": "l", "published": None}}}, "no value"
        assert "1965-08-01" in await stored_text(scene), "kept"


async def test_an_unreadable_reference_is_answered_as_a_read_answers_it() -> None:
    async with library() as scene:
        author = await made(scene, "authors", HERBERT)
        book = await made(scene, "books", {**DUNE_BODY, "written_by": author})
        await ban_reading(scene, author)
        written = await post(
            scene,
            "mutation($id: ID!, $v: String!) {"
            ' r: updateBook(id: $id, version: $v, set: {label: "l"}) { written_by { label } } }',
            id=book,
            v=await current(scene, book),
        )
        read = await post(
            scene, "query($id: ID!) { r: book(id: $id) { written_by { label } } }", id=book
        )
        assert written["data"] == read["data"] == {"r": {"written_by": None}}, written
        assert problems(written) == problems(read), "the read's problem"
        assert "Herbert" not in str(written), "never its value"
        assert (await rest(scene, "books", book)).json()["label"] == "l", "the write stands"
