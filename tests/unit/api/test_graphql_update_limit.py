"""GraphQL stores no document larger than the body the HTTP API accepts, however small the request (#1324)."""

import json
from functools import partial
from typing import Any

import httpx
import pytest
from rdflib import RDF, Namespace

from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.session import Session
from tests.feature.protected_slots_steps import policy_with
from tests.scene import Scene
from tests.toy_service import ADA, DUNE_BODY
from tests.unit.api.graphql_attacks import one_book_caller, stored_text
from tests.unit.api.graphql_writes import (
    library,
    made,
    post,
    problems,
    rest,
    same_problem,
    version_of,
)
from tests.unit.api.subclass_issue import store

LIB = Namespace("https://example.org/ns/library#")
LIMIT = 4000
SMALL = {"max_body_bytes": LIMIT}
UPDATE = """mutation($id: ID!, $v: String!, $set: BookPatch!) {
  updateBook(id: $id, version: $v, set: $set) { version }
}"""
CREATE = "mutation($t: String!) { createAuthor(input: {label: $t, description: $t}) { id } }"

SPEC = partial(
    pytest.mark.spec, "rp-graphql-surface", "GraphQL stores no document too large for the HTTP API"
)
GROWN = SPEC("a document grown past the limit")


def compact(body: dict[str, Any]) -> bytes:
    return json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()


async def sendable(scene: Scene, iri: str, path: str = "books") -> dict[str, Any]:
    """What a client reads at ``iri`` and must send to replace it: all but the root's ``id`` and ``type``."""
    read = (await rest(scene, path, iri)).json()
    return {key: value for key, value in read.items() if key not in ("id", "type")}


async def put(
    scene: Scene, iri: str, version: str, body: dict[str, Any], path: str = "books"
) -> httpx.Response:
    return await scene.http.put(
        f"{scene.tenant}/{path}/{iri.rsplit('/', 1)[1]}",
        content=compact(body),
        headers=scene.headers(
            ADA, **{"Content-Type": "application/json", "If-Match": f'"{version}"'}
        ),
    )


async def book(scene: Scene, label: str = "Dune") -> tuple[str, str]:
    iri = await made(scene, "books", {**DUNE_BODY, "label": label})
    return iri, await version_of(scene, "books", iri)


@GROWN
@pytest.mark.parametrize("letter", ["d", "é"], ids=["ASCII", "two bytes a letter"])
@pytest.mark.parametrize("over", [0, 1], ids=["at the limit", "one byte over"])
async def test_an_update_is_bounded_as_the_replacement_of_the_read_document(
    over: int, letter: str
) -> None:
    async with library(toy_args=SMALL) as scene:
        (iri, version), (other, its_version) = await book(scene, "l" * 2000), await book(scene)
        whole = {**await sendable(scene, iri), "description": ""}
        room, width = LIMIT - len(compact(whole)) + over, len(letter.encode())
        text = letter * (room // width) + "d" * (room % width)
        theirs = {**await sendable(scene, other), "label": whole["label"], "description": text}
        assert len(compact(theirs)) == LIMIT + over, "the HTTP API's own count"
        replaced = await put(scene, other, its_version, theirs)
        assert replaced.status_code == (413 if over else 200), replaced.text
        before = await stored_text(scene)
        answer = await post(scene, UPDATE, id=iri, v=version, set={"description": text})
        if over:
            assert str(LIMIT) in answer["errors"][0]["extensions"]["problem"]["detail"], answer
            same_problem(answer, replaced)
            assert await stored_text(scene) == before, "nothing is stored"
        else:
            assert "errors" not in answer, answer
            assert (await rest(scene, "books", iri)).json()["description"] == text


@GROWN
async def test_a_class_without_a_path_is_bounded_alike() -> None:
    async with library(toy_args=SMALL) as scene:
        body = {"label": "l" * 2000, "description": "Described."}
        issue = await store(scene, "SpecialIssue", body)
        whole = {**await sendable(scene, issue.iri, "magazines"), "description": ""}
        text = "d" * (LIMIT - len(compact(whole)))
        update = partial(
            post, scene, UPDATE.replace("Book", "SpecialIssue"), id=issue.iri, v=issue.version
        )
        refused = await update(set={"description": text + "d"})
        assert problems(refused) == [(["updateSpecialIssue"], "payload-too-large")], refused
        answer = await update(set={"description": text})
        assert "errors" not in answer, answer
        version = await version_of(scene, "magazines", issue.iri)
        sent = await put(scene, issue.iri, version, {**whole, "description": text}, "magazines")
        assert sent.status_code == 200, "a client can send back what it read"


@SPEC("a document brought back under the limit")
async def test_a_document_already_too_large_can_only_be_brought_back_under() -> None:
    async with library() as scene:
        iri, version = await book(scene, "l" * 6000)
        scene.service.kit.max_body_bytes = LIMIT
        still = await post(scene, UPDATE, id=iri, v=version, set={"label": "l" * 5000})
        assert problems(still) == [(["updateBook"], "payload-too-large")], still
        answer = await post(scene, UPDATE, id=iri, v=version, set={"label": "Dune"})
        assert "errors" not in answer, answer


@GROWN
async def test_a_stale_update_of_a_document_grown_too_large_is_a_conflict() -> None:
    async with library(toy_args=SMALL) as scene:
        iri, version = await book(scene)
        late = {"description": "d" * 2500}  # too large only with the label it has not seen
        sent = {**await sendable(scene, iri), **late}
        grown = await post(scene, UPDATE, id=iri, v=version, set={"label": "l" * 2500})
        assert "errors" not in grown, grown
        refused = await put(scene, iri, version, sent)
        assert refused.status_code == 409, refused.text
        same_problem(await post(scene, UPDATE, id=iri, v=version, set=late), refused)


@GROWN
async def test_a_version_newer_than_the_one_measured_is_a_conflict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The update reads an older version than the one the client sends: nothing goes unmeasured."""
    async with library(toy_args=SMALL) as scene:
        iri, version = await book(scene, "l" * 2500)
        read = Session.stored_graph

        async def older(self: Session, asked: str) -> Stored:
            monkeypatch.undo()
            graph, graph_iri, _ = await read(self, asked)
            return graph, graph_iri, "older"

        monkeypatch.setattr(Session, "stored_graph", older)  # X2
        answer = await post(scene, UPDATE, id=iri, v=version, set={"description": "d" * 2500})
        assert problems(answer) == [(["updateBook"], "conflict")], answer
        assert await version_of(scene, "books", iri) == version, "nothing is stored"


@GROWN
async def test_the_size_counts_and_tells_nothing_of_a_hidden_slot() -> None:
    """mia changes her one book; ``description`` is for cataloguers."""
    rules = policy_with("description")
    async with library(toy_args={"rules": rules}) as scene:
        own = await one_book_caller(scene)
        scene.service.kit.max_body_bytes = LIMIT  # the grants above are larger
        whole = {**await sendable(scene, own), "description": "d" * 2500}
        put_ = await put(scene, own, await version_of(scene, "books", own), whole)
        assert put_.status_code == 200, put_.text
        update = partial(post, scene, UPDATE, headers=scene.headers("mia"), id=own)
        version = await version_of(scene, "books", own)
        named = await update(v=version, set={"label": "l" * 2500, "description": "e" * 2500})
        assert problems(named) == [(["updateBook"], "forbidden")], named
        answer = await update(v=version, set={"label": "l" * 2500})
        assert "errors" not in answer, "what mia may read is under the limit"


@SPEC("a document the HTTP API cannot read")
async def test_a_part_stored_as_the_abstract_class_can_still_be_repaired() -> None:
    async with library(toy_args=SMALL) as scene:
        kit = scene.service.kit
        iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
        body = {"id": iri, **DUNE_BODY, "formats": [{"type": "PrintFormat", "pages": 3}]}
        graph = kit.documents.expand(body, kit.view.get_class("Book"))
        (part,) = graph.subjects(RDF.type, LIB.PrintFormat)
        graph.set((part, RDF.type, LIB.Format))
        async with kit.session(scene.tenant_iri, "ada") as session:
            version = await session.add_graph(iri, graph)
        assert (await rest(scene, "books", iri)).status_code == 500, "no plain JSON to measure"
        kept = await post(scene, UPDATE, id=iri, v=version, set={"label": "x"})
        assert problems(kept) == [(["updateBook"], "invalid-body")], kept
        detail = kept["errors"][0]["extensions"]["problem"]["detail"]
        assert "a Format is abstract: name one of" in detail, "the update says what to mend"
        answer = await post(scene, UPDATE, id=iri, v=version, set={"formats": None})
        assert "errors" not in answer, answer
        assert "formats" not in (await rest(scene, "books", iri)).json(), "stored"


@SPEC("a create that repeats a variable")
async def test_a_create_that_uses_one_variable_twice_is_bounded() -> None:
    async with library(toy_args=SMALL) as scene:
        half = (LIMIT - len(compact({"label": "", "description": ""}))) // 2
        before = await stored_text(scene)
        answer = await post(scene, CREATE, t="t" * (half + 1))
        assert problems(answer) == [(["createAuthor"], "payload-too-large")], answer
        assert await stored_text(scene) == before, "nothing is stored"
        assert "errors" not in await post(scene, CREATE, t="t" * half), "at the limit"
