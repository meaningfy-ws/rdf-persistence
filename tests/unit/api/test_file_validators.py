"""``file_validators``: consumer rules that see a file's bytes before they are stored (file-routes-per-class D-6)."""

import threading
from typing import Any

import pytest

from rdf_persistence import InvalidBody
from rdf_persistence.api.services.file_hooks import FileHooks
from tests.toy_service import ToyService
from tests.unit.api.file_scene import blobs, document, send, served, uploaded

REQUIREMENT = "A file validator sees the bytes before they are stored"
CATALOGUE = {"url": "{tenant}/catalogue-files", "doc": {"label": "Catalogue"}, "name": "cat.ttl"}


def upload_args(scene: Any, **more: Any) -> dict[str, Any]:
    return {**CATALOGUE, "url": f"{scene.tenant}/catalogue-files", **more}


async def refuse_empty(name: str | None, media_type: str, content: bytes) -> None:
    if not content:
        raise InvalidBody("the file is empty")


def crash(name: str | None, media_type: str, content: bytes) -> None:
    raise KeyError("boom")


async def nothing_stored(scene: Any) -> None:
    assert scene.service.files.sent("write_from") == [], "no blob was put"
    assert await blobs(scene) == [], "no blob is kept"
    listing = await scene.http.get(f"{scene.tenant}/catalogue-files", headers=scene.headers("ada"))
    assert listing.json()["total"] == 0, "no aggregate was created"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator refuses the bytes")
async def test_tc_2_3a_a_validator_refusing_with_invalid_body_answers_422_and_stores_nothing() -> (
    None
):
    async with served(file_validators={"CatalogueFile": [refuse_empty]}) as scene:
        refused = await send(scene, **upload_args(scene, data=b""))
        assert refused.status_code == 422, refused.text
        assert "empty" in refused.json()["detail"], "the refusal's reason is the detail"
        await nothing_stored(scene)


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator that crashes")
async def test_tc_2_3b_a_validator_that_raises_answers_500_and_stores_nothing() -> None:
    async with served(file_validators={"CatalogueFile": [crash]}) as scene:
        crashed = await send(scene, **upload_args(scene))
        assert crashed.status_code == 500, "the crash is the server's"
        await nothing_stored(scene)


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator that crashes")
async def test_tc_2_3b_the_runtime_error_names_the_validator_and_chains_the_cause() -> None:
    hooks = hooks_of({"CatalogueFile": [crash]})
    with pytest.raises(RuntimeError, match="crash") as raised:
        await hooks.validate("CatalogueFile", "a.ttl", "text/turtle", b"x")
    assert isinstance(raised.value.__cause__, KeyError), "the validator's own error is the cause"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator that crashes")
async def test_tc_2_3c_a_validator_returning_a_value_is_a_type_error_naming_it() -> None:
    def returns_one(name: str | None, media_type: str, content: bytes) -> Any:
        return 1

    hooks = hooks_of({"CatalogueFile": [returns_one]})
    with pytest.raises(TypeError, match="returns_one"):
        await hooks.validate("CatalogueFile", "a.ttl", "text/turtle", b"x")


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator refuses the bytes")
async def test_tc_2_3d_the_rules_of_the_chain_run_most_general_first_on_the_stored_values() -> None:
    seen: list[tuple[str, str | None, str, bytes]] = []

    def rule(label: str) -> Any:
        def validate(name: str | None, media_type: str, content: bytes) -> None:
            seen.append((label, name, media_type, content))

        return validate

    rules = {"StoredFile": [rule("StoredFile")], "CatalogueFile": [rule("CatalogueFile")]}
    async with served(file_validators=rules) as scene:
        await uploaded(scene, **upload_args(scene, data=b"<a> <b> <c> ."))
        expected = ("cat.ttl", "text/turtle", b"<a> <b> <c> .")  # the extension's type, as stored
        assert seen == [("StoredFile", *expected), ("CatalogueFile", *expected)], (
            "the StoredFile rule first, both given (name, media type, bytes) as stored"
        )


@pytest.mark.spec("rp-file-store", REQUIREMENT, "an unknown key")
@pytest.mark.parametrize(
    ("key", "rule", "error"),
    [
        ("Book", crash, ValueError),
        ("Nope", crash, ValueError),
        ("CatalogueFile", "not callable", TypeError),
    ],
    ids=["no-file-class", "unknown", "not-callable"],
)
def test_tc_2_3e_a_key_that_is_no_file_class_or_a_rule_that_is_no_callable_stops_the_install(
    key: str, rule: Any, error: type[Exception]
) -> None:
    with pytest.raises(error, match=key if error is ValueError else "not callable"):
        ToyService(file_validators={key: [rule]})


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator refuses the bytes")
async def test_tc_2_3f_a_bytes_replace_runs_the_validators_and_a_document_change_runs_none() -> (
    None
):
    calls: list[bytes] = []

    def record(name: str | None, media_type: str, content: bytes) -> None:
        calls.append(content)

    async with served(file_validators={"Scan": [record]}) as scene:
        created = await uploaded(scene, data=b"first")
        assert calls == [b"first"], "the upload ran the validator"
        replaced = await send(
            scene,
            "PUT",
            f"{created.headers['location']}/content",
            data=b"second",
            **{"If-Match": created.headers["etag"]},
        )
        assert replaced.status_code == 200, replaced.text
        assert calls == [b"first", b"second"], "the bytes replace ran it again"
        changed = await scene.http.put(
            created.headers["location"],
            json=document(scene, label="Again"),
            headers=scene.headers("ada", **{"If-Match": replaced.headers["etag"]}),
        )
        assert changed.status_code == 200, changed.text
        assert calls == [b"first", b"second"], "the document change ran none"


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator refuses the bytes")
@pytest.mark.parametrize("asynchronous", [False, True], ids=["sync-off-the-loop", "async-on-it"])
async def test_a_sync_validator_runs_in_a_worker_thread_and_an_async_one_on_the_loop(
    asynchronous: bool,
) -> None:
    ran_in: list[int] = []

    def sync_rule(name: str | None, media_type: str, content: bytes) -> None:
        ran_in.append(threading.get_ident())

    async def async_rule(name: str | None, media_type: str, content: bytes) -> None:
        ran_in.append(threading.get_ident())

    hooks = hooks_of({"CatalogueFile": [async_rule if asynchronous else sync_rule]})
    await hooks.validate("CatalogueFile", "a.ttl", "text/turtle", b"x")
    assert (ran_in == [threading.get_ident()]) is asynchronous, (
        "a sync rule runs off the event loop's thread, an async one on it"
    )


@pytest.mark.spec("rp-file-store", REQUIREMENT, "a validator refuses the bytes")
async def test_the_format_check_of_a_graph_class_comes_before_its_validators() -> None:
    called: list[bytes] = []

    def record(name: str | None, media_type: str, content: bytes) -> None:
        called.append(content)

    async with served(file_validators={"CatalogueFile": [record]}) as scene:
        refused = await send(scene, **upload_args(scene, name="cat.pdf", data=b"%PDF-1.7"))
        assert refused.status_code == 415, "a type that is no RDF format is refused"
        assert called == [], "the validator never saw the bytes"


def hooks_of(rules: dict[str, Any]) -> FileHooks:
    return FileHooks(ToyService().kit.view, rules, served={"CatalogueFile"})
