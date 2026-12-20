"""Steps of ``file_class_hooks.feature``: a consumer's file validators over REST (rp-file-store)."""

import asyncio
from collections.abc import Awaitable

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import InvalidBody
from tests.toy_service import ToyService
from tests.unit.api.file_scene import blobs, send, served

REQUIREMENT = "A file validator sees the bytes before they are stored"
SPEC_SCENARIOS = {
    "A validator refuses the bytes": pytest.mark.spec(
        "rp-file-store", REQUIREMENT, "a validator refuses the bytes"
    ),
    "A validator that crashes": pytest.mark.spec(
        "rp-file-store", REQUIREMENT, "a validator that crashes"
    ),
    "A key that is no file class": pytest.mark.spec("rp-file-store", REQUIREMENT, "an unknown key"),
}

scenarios("file_class_hooks.feature")


def refuse_empty(name: str | None, media_type: str, content: bytes) -> None:
    if not content:
        raise InvalidBody("the file is empty")


def crash(name: str | None, media_type: str, content: bytes) -> None:
    raise KeyError("boom")


class Run:
    """One service, the answer of an upload and what the store holds."""

    def __init__(self) -> None:
        self.rules: dict = {}
        self.answer: httpx.Response
        self.kept: tuple[list[str], int]
        self.error: Exception | None = None

    def do[T](self, step: Awaitable[T]) -> T:
        return asyncio.run(step)

    def upload(self, data: bytes) -> None:
        async def post() -> None:
            async with served(file_validators=self.rules) as scene:
                self.answer = await send(
                    scene,
                    url=f"{scene.tenant}/catalogue-files",
                    name="cat.ttl",
                    data=data,
                    doc={"label": "Catalogue"},
                )
                listing = await scene.http.get(
                    f"{scene.tenant}/catalogue-files", headers=scene.headers("ada")
                )
                self.kept = (await blobs(scene), listing.json()["total"])

        self.do(post())


@pytest.fixture
def run() -> Run:
    return Run()


@given("a service whose catalogue file validator refuses an empty file")
def _refusing(run: Run) -> None:
    run.rules = {"CatalogueFile": [refuse_empty]}


@given("a service whose catalogue file validator raises KeyError")
def _crashing(run: Run) -> None:
    run.rules = {"CatalogueFile": [crash]}


@when("an empty catalogue file is uploaded")
def _upload_empty(run: Run) -> None:
    run.upload(b"")


@when("a catalogue file is uploaded")
def _upload(run: Run) -> None:
    run.upload(b"<a> <b> <c> .")


@when(parsers.parse("a service is installed with a validator keyed by {key}"))
def _install(run: Run, key: str) -> None:
    try:
        ToyService(file_validators={key: [crash]})
    except ValueError as error:
        run.error = error


@then(parsers.parse("the answer is {status:d}"))
def _answer(run: Run, status: int) -> None:
    assert run.answer.status_code == status, run.answer.text


@then("neither a blob nor an aggregate is stored")
def _nothing(run: Run) -> None:
    assert run.kept == ([], 0), f"the blobs and the number of aggregates kept: {run.kept}"


@then(parsers.parse("the install stops with a ValueError naming {key}"))
def _stopped(run: Run, key: str) -> None:
    assert run.error is not None, "the install raised a ValueError"
    assert key in str(run.error), f"the error names the key: {run.error}"
