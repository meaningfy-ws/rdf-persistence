"""What a replaced list keeps (graphql-read-write D-8): the facts the how-to states."""

import pytest

from tests.scene import ban_reading
from tests.toy_service import DUNE_BODY
from tests.unit.api.graphql_writes import library, made, post, rest, version_of

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "GraphQL writes aggregates as the HTTP API does"
)

UPDATE_BOOK = (
    "mutation($id: ID!, $v: String!, $s: BookPatch!) {"
    " updateBook(id: $id, version: $v, set: $s) { chapters { id number description } } }"
)


async def test_a_part_sent_is_taken_as_written_and_a_part_left_out_is_removed() -> None:
    async with library() as scene:
        chapters = [{"number": 1, "description": "kept?"}, {"number": 2}]
        iri = await made(scene, "books", {**DUNE_BODY, "chapters": chapters})
        read = await post(
            scene, "query($id: ID!) { book(id: $id) { chapters { id number } } }", id=iri
        )
        first = next(c for c in read["data"]["book"]["chapters"] if c["number"] == 1)
        version = await version_of(scene, "books", iri)
        answer = await post(scene, UPDATE_BOOK, id=iri, v=version, s={"chapters": [first]})
        assert answer["data"]["updateBook"]["chapters"] == [{**first, "description": None}], answer


async def test_a_hidden_reference_left_out_of_a_replaced_list_is_removed() -> None:
    async with library() as scene:
        hidden = await made(scene, "books", {**DUNE_BODY, "label": "hidden"})
        body = {"label": "d", "description": "d", "features": [hidden, scene.book_iri]}
        display = await made(scene, "displays", body)
        await ban_reading(scene, hidden)
        assert hidden in (await rest(scene, "displays", display)).json()["features"], "REST's IRI"
        answer = await post(
            scene,
            "mutation($id: ID!, $v: String!, $s: DisplayPatch!) {"
            " updateDisplay(id: $id, version: $v, set: $s) { id } }",
            id=display,
            v=await version_of(scene, "displays", display),
            s={"features": [scene.book_iri]},
        )
        assert answer["data"]["updateDisplay"], answer
        features = (await rest(scene, "displays", display)).json()["features"]
        assert features == [scene.book_iri], "removed, not refused"
