"""A mutation that is stored but whose answer fails is answered as applied (graphql-applied-answer)."""

import logging
from typing import Any

import pytest

from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.media import JSON
from tests.scene import Scene
from tests.toy_service import DUNE_BODY
from tests.unit.api.graphql_writes import (
    FailingStore,
    library,
    made,
    post,
    problems,
    rest,
    version_of,
)
from tests.unit.api.subclass_issue import store
from tests.unit.api.transition_scene import unread_after_write

APPLIED = "An applied mutation is answered as applied"
WRITES = "GraphQL writes aggregates as the HTTP API does"
pytestmark = pytest.mark.spec("rp-graphql-surface", APPLIED)
FAILED = "the mutation is applied, but its answer failed: read the rest"


def break_render(
    monkeypatch: pytest.MonkeyPatch, scene: Scene, error: Exception, *broken: str
) -> None:
    """Rendering an answer of a class in ``broken`` raises ``error``; an update's own JSON-LD does not."""
    documents = scene.service.kit.documents
    render = documents.render

    async def failing(stored: Any, graph: Any, cls: Any, media: str) -> Any:
        if media == JSON and cls.name in broken:
            raise error
        return await render(stored, graph, cls, media)

    monkeypatch.setattr(documents, "render", failing)


def applied_of(answer: dict[str, Any], field: str) -> dict[str, str]:
    """What the one error at ``field`` says is applied; it carries no problem, as nothing is refused."""
    (error,) = [e for e in answer["errors"] if e["path"][0] == field]
    assert (error["message"], error["path"]) == (FAILED, [field])
    assert set(error["extensions"]) == {"applied"}, error
    return error["extensions"]["applied"]


@pytest.mark.spec("rp-graphql-surface", APPLIED, "an applied mutation whose answer fails")
@pytest.mark.parametrize(
    "error", [RuntimeError("secret"), NotFound("secret")], ids=lambda e: type(e).__name__
)
async def test_a_stored_create_whose_answer_fails_is_answered_as_applied(
    error: Exception, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with library() as scene:
        with monkeypatch.context() as patch:
            break_render(patch, scene, error, "Book")
            with caplog.at_level(logging.ERROR):
                answer = await post(
                    scene,
                    "mutation($i: BookInput!, $no: Boolean = false) { createBook(input: $i)"
                    " { ...F label chapters { number } gone: id @include(if: $no) } }"
                    " fragment F on Book { kind: __typename iri: id v: version }",
                    i={**DUNE_BODY, "label": "Kept", "chapters": [{"number": 1}]},
                )
        left = applied_of(answer, "createBook")
        assert answer["data"]["createBook"] == {
            "kind": "Book",
            "iri": left["id"],
            "v": left["version"],
            "label": None,
            "chapters": None,
        }
        assert "secret" not in str(answer), "never its text"
        (logged,) = [r for r in caplog.records if r.message == "internal error answered"]
        assert logged.exc_info is not None
        cause = logged.exc_info[1]
        assert cause is not None
        assert error in (cause, cause.__cause__), "the cause is logged, itself where it can be"
        assert (cause is error) == isinstance(error, RuntimeError)
        assert left["version"] == await version_of(scene, "books", left["id"])
        assert (await rest(scene, "books", left["id"])).json()["label"] == "Kept"
        page = await post(scene, "{ bookPage { total } }")
        assert page["data"]["bookPage"]["total"] == 2, "once"


async def test_only_the_applied_of_several_mutations_are_answered_as_applied(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        gone = await made(scene, "books", {**DUNE_BODY, "isbn": "9780441172719"})
        version = await version_of(scene, "books", gone)
        break_render(monkeypatch, scene, RuntimeError("secret"), "Book")
        answer = await post(
            scene,
            "mutation($gone: ID!, $v: String!) {"
            ' failed: createBook(input: {label: "a", description: "d"}) { label }'
            ' whole: createAuthor(input: {label: "Ann"}) { label }'
            ' stale: updateBook(id: $gone, version: "stale", set: {label: "x"}) { id }'
            " bye: deleteBook(id: $gone, version: $v) { id }"
            ' missing: updateBook(id: $gone, version: $v, set: {label: "x"}) { id } }',
            gone=gone,
            v=version,
        )
        assert answer["data"] == {
            "failed": {"label": None},
            "whole": {"label": "Ann"},  # in full: only the failed one is cut
            "stale": None,
            "bye": {"id": gone},
            "missing": None,
        }
        assert set(applied_of(answer, "failed")) == {"id", "version"}
        refused = [e for e in answer["errors"] if e["path"] != ["failed"]]
        assert problems({"errors": refused}) == [
            (["stale"], "conflict"),
            (["missing"], "not-found"),
        ]


async def test_a_mutation_whose_commit_fails_after_an_applied_one_is_not_applied(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        store_ = scene.service.store
        assert isinstance(store_, FailingStore)
        documents = scene.service.kit.documents

        async def failing(*_: Any) -> Any:
            store_.fails_with = RuntimeError("secret")  # the store fails from here on
            raise RuntimeError("secret")

        monkeypatch.setattr(documents, "render", failing)
        answer = await post(
            scene,
            'mutation { a: createAuthor(input: {label: "a"}) { id }'
            ' b: createAuthor(input: {label: "b"}) { id } }',
        )
        assert answer["data"] == {"a": {"id": applied_of(answer, "a")["id"]}, "b": None}
        refused = [e for e in answer["errors"] if e["path"] == ["b"]]
        assert problems({"errors": refused}) == [(["b"], "internal-error")]


async def test_a_failed_answer_keeps_the_stored_class(monkeypatch: pytest.MonkeyPatch) -> None:
    async with library() as scene:
        issue = await store(
            scene,
            "SpecialIssue",
            {"type": "SpecialIssue", "label": "one", "description": "d", "theme": "Trees"},
        )
        version = await version_of(scene, "magazines", issue.iri)
        break_render(monkeypatch, scene, RuntimeError("secret"), "SpecialIssue")
        answer = await post(
            scene,
            "mutation($i: ID!, $v: String!) {"
            ' updateMagazine(id: $i, version: $v, set: {label: "two"})'
            " { __typename id ... on SpecialIssue { theme } } }",
            i=issue.iri,
            v=version,
        )
        assert answer["data"]["updateMagazine"] == {
            "__typename": "SpecialIssue",
            "id": issue.iri,
            "theme": None,
        }, answer


async def test_a_failed_answer_beside_one_too_large_is_applied_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library(max_result_bytes=1000) as scene:
        break_render(monkeypatch, scene, RuntimeError("secret"), "Book")
        answer = await post(
            scene,
            "mutation($long: String!) {"
            ' failed: createBook(input: {label: "a", description: "d"}) { id label }'
            " long: createAuthor(input: {label: $long}) { id label } }",
            long="x" * 2000,
        )
        large = "the mutation is applied, but the answer passed 1000 bytes: read the rest"
        assert [(e["path"], e["message"]) for e in answer["errors"]] == [
            (["failed"], FAILED),
            (["long"], large),
        ]
        for error in answer["errors"]:
            (field,) = error["path"]
            left = error["extensions"]["applied"]
            assert answer["data"][field] == {"id": left["id"], "label": None}


@pytest.mark.spec("rp-graphql-surface", WRITES, "a move whose answer cannot be read")
@pytest.mark.parametrize(
    "error", [RuntimeError("secret"), NotFound("secret")], ids=lambda e: type(e).__name__
)
async def test_a_stored_move_whose_read_fails_is_answered_as_applied(error: Exception) -> None:
    async with library() as scene:
        before = scene.book_etag.strip('"')
        async with unread_after_write(scene, error):
            answer = await post(
                scene,
                "mutation($i: ID!, $v: String!) {"
                ' moveBook(id: $i, version: $v, to: "in_review")'
                " { __typename id version workflow_status } }",
                i=scene.book_iri,
                v=before,
            )
        assert answer["data"]["moveBook"] is not None, f"null says refused: {answer}"
        version = await version_of(scene, "books", scene.book_iri)
        assert version != before, "the move is stored"
        assert answer["data"]["moveBook"] == {
            "__typename": "Book",
            "id": scene.book_iri,
            "version": version,
            "workflow_status": None,
        }
        assert applied_of(answer, "moveBook") == {"id": scene.book_iri, "version": version}
        assert "secret" not in str(answer), "never its text"
        now = (await rest(scene, "books", scene.book_iri)).json()
        assert now["workflow_status"] == "review:in_review", "REST shows the new state"
