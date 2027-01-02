"""``after_commit``: consumer callbacks told of a stored file once it is committed (file-routes-per-class D-8)."""

import json
import logging
from collections.abc import Callable
from typing import Any

import pytest
from pydantic import TypeAdapter

from rdf_persistence import FileChange, FileCommit, Principal
from rdf_persistence.api.entrypoints.file_commit import tell_committed
from tests.fixtures.library.domain.generated.scans import Scan
from tests.logs import attributes, records_of
from tests.scene import Scene
from tests.toy_service import ToyService, principal_of
from tests.unit.api.file_scene import document, send, served, uploaded

REQUIREMENT = "A callback runs after a file commit"


def recorder(into: list[FileCommit]) -> Any:
    async def after(commit: FileCommit) -> None:
        into.append(commit)

    return after


async def labelled(scene: Scene, url: str, etag: str, label: str) -> str:
    """Change the document of the scan at ``url`` to one labelled ``label``; its new ``ETag``."""
    answer = await scene.http.put(
        url,
        json=document(scene, label=label),
        headers=scene.headers("ada", **{"If-Match": etag}),
    )
    assert answer.status_code == 200, answer.text
    return answer.headers["etag"]


async def written_three_times(scene: Scene) -> None:
    """Upload a scan labelled "first", replace its bytes and label ("second"), then its document ("third")."""
    created = await uploaded(scene, doc=document(scene, label="first"))
    url = created.headers["location"]
    replaced = await send(
        scene,
        "PUT",
        f"{url}/content",
        doc=document(scene, label="second"),
        **{"If-Match": created.headers["etag"]},
    )
    assert replaced.status_code == 200, replaced.text
    await labelled(scene, url, replaced.headers["etag"], "third")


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


@pytest.mark.spec("rp-file-store", REQUIREMENT)
async def test_each_callback_gets_its_own_copy_of_previous() -> None:
    seen: list[str] = []

    def first(commit: FileCommit) -> None:
        commit.previous.id = "urn:b"

    def second(commit: FileCommit) -> None:
        seen.append(commit.previous.id)

    commit = FileCommit(
        tenant="t",
        aggregate="urn:x",
        version="1",
        principal="p",
        change=FileChange.DOCUMENT,
        previous=Principal(id="urn:a"),
    )
    await tell_committed([first, second], commit, logging.getLogger())
    assert seen == ["urn:a"], "a callback's change of the earlier aggregate stays its own"


@pytest.mark.spec("rp-file-store", REQUIREMENT)
def test_the_record_names_a_removal() -> None:
    assert FileChange.REMOVE.value == "remove", "a removal has its own change"
    commit = FileCommit(
        tenant="t", aggregate="urn:x", version="1", principal="p", change=FileChange.UPLOAD
    )
    assert commit.previous is None, "the earlier aggregate may be absent"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a change names what it left behind")
async def test_a_change_names_the_aggregate_it_left_behind() -> None:
    seen: list[FileCommit] = []
    async with served(after_commit={"Scan": [recorder(seen)]}) as scene:
        await written_three_times(scene)
    upload, *changes = [commit.previous for commit in seen]
    assert upload is None, "an upload has no earlier aggregate"
    assert all(isinstance(previous, Scan) for previous in changes), "each is the stored class's"
    assert [previous.label for previous in changes] == ["first", "second"], "as it was before"


def on_decoding_a_scan(
    scene: Scene, monkeypatch: pytest.MonkeyPatch, act: Callable[[], None]
) -> None:
    """Run ``act`` before the kit's mapper decodes a scan; it decodes the tenant's own records as before."""
    decode = scene.service.kit.mapper.from_graph

    def from_graph(cls: Any, *args: Any) -> Any:
        if issubclass(cls, Scan):
            act()
        return decode(cls, *args)

    monkeypatch.setattr(scene.service.kit.mapper, "from_graph", from_graph)  # X2 and X3


def refused_by_the_model() -> None:
    TypeAdapter(int).validate_python("stored-label")


def refused_by_the_mapper() -> None:
    raise ValueError("x")


@pytest.mark.spec("rp-file-store", REQUIREMENT, "an earlier aggregate that does not decode")
@pytest.mark.parametrize(
    ("refuse", "traced"),
    [(refused_by_the_mapper, True), (refused_by_the_model, False)],
    ids=["traced", "quotes-a-value"],
)
async def test_an_earlier_aggregate_that_does_not_decode_is_absent_and_logged(
    refuse: Callable[[], None],
    traced: bool,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    seen: list[FileCommit] = []
    async with served(after_commit={"Scan": [recorder(seen)]}) as scene:
        created = await uploaded(scene, doc=document(scene, label="stored-label"))
        on_decoding_a_scan(scene, monkeypatch, refuse)
        with caplog.at_level(logging.WARNING):
            await labelled(scene, created.headers["location"], created.headers["etag"], "third")
    assert seen[1].change == FileChange.DOCUMENT, "the callback still ran"
    assert seen[1].previous is None, "with no earlier aggregate"
    [record] = records_of(caplog, "previous-undecoded")
    assert record.levelno == logging.WARNING, "the failure is a warning"
    assert str(attributes(record)["error.type"]).endswith("Error"), "it names the error's type"
    assert bool(record.exc_info) is traced, "a traceback only where its text quotes no value"
    assert "stored-label" not in caplog.text, "no record quotes the stored value"


@pytest.mark.spec("rp-file-store", REQUIREMENT)
async def test_without_a_callback_nothing_is_decoded(monkeypatch: pytest.MonkeyPatch) -> None:
    async with served() as scene:
        decoded: list[str] = []
        on_decoding_a_scan(scene, monkeypatch, lambda: decoded.append("Scan"))
        await written_three_times(scene)
    assert decoded == [], "an application without callbacks pays no decoding (INV-4)"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a failing callback does not change the answer")
async def test_a_failing_callback_does_not_change_the_answer_of_a_change(
    caplog: pytest.LogCaptureFixture,
) -> None:
    seen: list[FileCommit] = []

    def boom(commit: FileCommit) -> None:
        if commit.change != FileChange.UPLOAD:
            raise KeyError("boom")

    async with served(after_commit={"Scan": [boom, recorder(seen)]}) as scene:
        with caplog.at_level(logging.WARNING):
            await written_three_times(scene)  # each answer is a success
    assert [r.levelno for r in records_of(caplog, "after-commit-failed")] == [logging.WARNING] * 2
    assert [c.change for c in seen][1:] == [FileChange.REPLACE, FileChange.DOCUMENT], (
        "the second callback ran after both"
    )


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
