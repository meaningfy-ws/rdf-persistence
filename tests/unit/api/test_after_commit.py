"""``after_commit``: consumer callbacks told of a stored file once it is committed (file-routes-per-class D-8)."""

import json
import logging
from typing import Any

import pytest

from rdf_persistence import FileChange, FileCommit
from tests.toy_service import ToyService, principal_of
from tests.unit.api.file_scene import document, send, served, uploaded

REQUIREMENT = "A callback runs after a file commit"


def recorder(into: list[FileCommit]) -> Any:
    async def after(commit: FileCommit) -> None:
        into.append(commit)

    return after


@pytest.mark.spec("rp-file-store", REQUIREMENT, "an upload calls the callback once")
async def test_tc_2_5a_an_upload_a_bytes_replace_and_a_document_change_call_once_each() -> None:
    seen: list[FileCommit] = []
    async with served(after_commit={"Scan": [recorder(seen)]}) as scene:
        created = await uploaded(scene)
        url, etag = created.headers["location"], created.headers["etag"]
        assert [c.change for c in seen] == [FileChange.UPLOAD], "the upload called once"
        assert f'"{seen[0].version}"' == etag, "the version is the answer's ETag"
        assert seen[0].principal == principal_of("ada"), "the principal is the caller"
        assert seen[0].aggregate.endswith(url.rsplit("/", 1)[1]), "the aggregate is the new one"
        assert seen[0].tenant, "the tenant is named"

        replaced = await send(scene, "PUT", f"{url}/content", **{"If-Match": etag})
        assert replaced.status_code == 200, replaced.text
        assert [c.change for c in seen] == [FileChange.UPLOAD, FileChange.REPLACE]
        assert seen[1].aggregate == seen[0].aggregate, "the replacement is of the same aggregate"
        assert f'"{seen[1].version}"' == replaced.headers["etag"], "the new version is announced"

        body = json.dumps(document(scene, label="Retitled")).encode()
        changed = await scene.http.put(
            url,
            content=body,
            headers=scene.headers(
                "ada", **{"Content-Type": "application/json", "If-Match": replaced.headers["etag"]}
            ),
        )
        assert changed.status_code == 200, changed.text
        assert [c.change for c in seen][2:] == [FileChange.DOCUMENT], "the document change called"
        assert f'"{seen[2].version}"' == changed.headers["etag"], "its version is announced"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a refused upload calls nothing")
async def test_tc_2_5b_a_refused_upload_calls_no_callback() -> None:
    seen: list[FileCommit] = []
    async with served(after_commit={"Scan": [recorder(seen)]}) as scene:
        refused = await send(scene, doc=document(scene, file_name="mine.pdf"))
        assert refused.status_code == 422, refused.text
        assert seen == [], "nothing was committed, so nothing is called"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "an upload calls the callback once")
async def test_each_callback_gets_its_own_copy_of_the_commit() -> None:
    seen: list[FileCommit] = []

    def vandal(commit: FileCommit) -> None:
        commit.tenant = "changed by a callback"

    async with served(after_commit={"StoredFile": [vandal], "Scan": [recorder(seen)]}) as scene:
        await uploaded(scene)
        assert seen[0].tenant != "changed by a callback", "a callback's change stays its own"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a failing callback does not change the answer")
async def test_tc_2_5c_a_failing_callback_is_logged_and_the_next_one_still_runs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    seen: list[FileCommit] = []

    def boom(commit: FileCommit) -> None:
        raise KeyError("boom")

    async with served(after_commit={"StoredFile": [boom], "Scan": [recorder(seen)]}) as scene:
        with caplog.at_level(logging.WARNING):
            answer = await send(scene)
        assert answer.status_code == 201, "the answer is as without the callback"
        assert len(seen) == 1, "the second callback ran"
        steps = [
            getattr(r, "rp.step", None) for r in caplog.records if r.levelno == logging.WARNING
        ]
        assert "after-commit-failed" in steps, "the failure is a warning with its step"


@pytest.mark.spec("rp-file-store", REQUIREMENT)
@pytest.mark.parametrize(
    ("hooks", "error"),
    [({"Book": [recorder([])]}, ValueError), ({"Scan": [None]}, TypeError)],
    ids=["not-a-file-class", "not-callable"],
)
def test_tc_2_5e_a_key_or_callback_that_is_wrong_stops_the_start_up(
    hooks: dict[str, Any], error: type[Exception]
) -> None:
    with pytest.raises(error, match="after_commit"):
        ToyService(after_commit=hooks)


@pytest.mark.spec("rp-file-store", REQUIREMENT)
async def test_tc_2_5d_a_delete_calls_no_callback() -> None:
    seen: list[FileCommit] = []
    async with served(after_commit={"Scan": [recorder(seen)]}) as scene:
        created = await uploaded(scene)
        seen.clear()
        removed = await scene.http.delete(
            created.headers["location"],
            headers=scene.headers("ada", **{"If-Match": created.headers["etag"]}),
        )
        assert removed.status_code == 204, removed.text
        assert seen == [], "a removal calls none"
