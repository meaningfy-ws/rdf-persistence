"""``after_removal``: consumer callbacks told of a stored file once its removal is committed (file-hooks D-4)."""

import logging
from typing import Any
from uuid import UUID

import httpx
import pytest
from rdflib import Literal, URIRef

from rdf_persistence import FileChange, FileCommit
from tests.logs import records_of
from tests.scene import Scene
from tests.tenancy_world import FILE_KEY
from tests.toy_service import ToyService, principal_of
from tests.unit.api.file_scene import document, served, uploaded
from tests.unit.api.graphql_files import DELETE, scan
from tests.unit.api.graphql_writes import library, post

REQUIREMENT = "A callback runs after a file is removed"


async def deleted(scene: Scene, url: str, version: str) -> httpx.Response:
    return await scene.http.delete(url, headers=scene.headers("ada", **{"If-Match": version}))


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a key that is no file class")
@pytest.mark.parametrize(
    ("hooks", "error"),
    [({"Book": [print]}, ValueError), ({"Scan": [None]}, TypeError)],
    ids=["not-a-file-class", "not-callable"],
)
def test_a_wrong_key_or_callback_stops_the_start_up(
    hooks: dict[str, Any], error: type[Exception]
) -> None:
    with pytest.raises(error, match="after_removal"):
        ToyService(after_removal=hooks)


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a removal calls its callback")
@pytest.mark.spec(
    "rp-file-store",
    "A callback runs after a file commit",
    "a removal calls no after_commit callback",
)
async def test_a_removal_calls_its_callback_with_the_removed_aggregate() -> None:
    removed: list[FileCommit] = []
    committed: list[FileCommit] = []
    async with served(
        after_removal={"Scan": [removed.append]}, after_commit={"Scan": [committed.append]}
    ) as scene:
        created = await uploaded(scene, doc=document(scene, label="Dune, removed"))
        etag = created.headers["etag"]
        answer = await deleted(scene, created.headers["location"], etag)
        assert answer.status_code == 204, answer.text
    [record] = removed
    assert record.change == FileChange.REMOVE, "the change is a removal"
    assert f'"{record.version}"' == etag, "the version is the one the file had"
    assert record.aggregate == created.json()["id"], "the aggregate is the removed one"
    assert record.principal == principal_of("ada"), "the principal is the caller"
    assert record.previous.label == "Dune, removed", "previous is the removed aggregate"
    assert [c.change for c in committed] == [FileChange.UPLOAD], "after_commit saw the upload only"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a removal over GraphQL")
async def test_a_removal_over_graphql_calls_its_callback() -> None:
    removed: list[FileCommit] = []
    async with library(toy_args={"after_removal": {"Scan": [removed.append]}}) as scene:
        iri, version = await scan(scene)
        answer = await post(scene, DELETE, id=iri, v=version)
        assert answer == {"data": {"deleteScan": {"id": iri}}}
    assert [c.change for c in removed] == [FileChange.REMOVE], "called once, as over the HTTP API"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a refused removal calls nothing")
async def test_a_refused_removal_calls_nothing() -> None:
    removed: list[FileCommit] = []
    async with served(after_removal={"Scan": [removed.append]}) as scene:
        created = await uploaded(scene)
        answer = await deleted(scene, created.headers["location"], '"stale"')
        assert answer.status_code == 409, answer.text
    assert removed == [], "nothing was removed, so nothing is called"


@pytest.mark.spec(
    "rp-file-store", REQUIREMENT, "a failing removal callback does not change the answer"
)
async def test_a_failing_removal_callback_is_logged_and_the_next_one_still_runs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    removed: list[FileCommit] = []

    def boom(commit: FileCommit) -> None:
        raise KeyError("boom")

    async with served(after_removal={"Scan": [boom, removed.append]}) as scene:
        created = await uploaded(scene)
        with caplog.at_level(logging.WARNING):
            answer = await deleted(scene, created.headers["location"], created.headers["etag"])
        assert answer.status_code == 204, "the answer is as without the callback"
    [record] = records_of(caplog, "after-commit-failed")
    assert record.levelno == logging.WARNING, "the failure is a warning"
    assert len(removed) == 1, "the second callback ran"


@pytest.mark.spec("rp-file-store", REQUIREMENT)
async def test_a_removal_of_no_file_calls_nothing() -> None:
    removed: list[FileCommit] = []
    ada = principal_of("ada")
    async with served(after_removal={"Scan": [removed.append]}) as scene:
        kit = scene.service.kit
        untyped = f"{scene.tenant_iri}/{UUID(int=2)}"
        async with kit.session(scene.tenant_iri, ada) as session:
            version = await session.add_graph(untyped, [(URIRef(untyped), FILE_KEY, Literal("k1"))])
        book_version = scene.book_etag.strip('"')
        await kit.remove_with_files(scene.tenant_iri, ada, scene.book_iri, book_version)
        await kit.remove_with_files(scene.tenant_iri, ada, untyped, version)
    assert removed == [], "neither a book nor an aggregate of no served class is a file"
