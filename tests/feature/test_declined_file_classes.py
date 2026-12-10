"""Steps of ``declined_file_classes.feature``: a consumer serves a declined class's upload itself (rp-service-api)."""

import asyncio
from collections.abc import Awaitable

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from tests.toy_service import ToyService

REQUIREMENT = "A consumer may decline the file routes of named classes"
SPEC_SCENARIOS = {
    "One class declined, the others served": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "one class declined, the others served"
    ),
    "The consumer serves the declined class": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "the consumer serves the declined class"
    ),
}

scenarios("declined_file_classes.feature")

UPLOADS = {"scans": "/libraries/{t}/scans", "catalogue files": "/libraries/{t}/catalogue-files"}


async def consumer_upload() -> dict:
    return {"mine": True}


class Run:
    """One service that declines ``Scan``, and what the steps saw."""

    def __init__(self) -> None:
        self.toy: ToyService
        self.answer: httpx.Response
        self.started = False

    def do[T](self, step: Awaitable[T]) -> T:
        return asyncio.run(step)

    def uploads(self) -> set[str]:
        """The paths of the ``POST`` operations of the OpenAPI document."""
        paths = self.toy.app.openapi()["paths"]
        return {path for path, item in paths.items() if "post" in item}

    async def start(self) -> None:
        async with self.toy.app.router.lifespan_context(self.toy.app):
            self.started = True


@pytest.fixture
def run() -> Run:
    return Run()


@given("a service that declines the file routes of scans")
def _service(run: Run) -> None:
    run.toy = ToyService(declined_file_classes={"Scan"})


@given("a consumer upload route for scans added after the service is installed")
def _own_route(run: Run) -> None:
    run.toy.app.add_api_route(UPLOADS["scans"], consumer_upload, methods=["POST"])


@when("the service starts")
def _start(run: Run) -> None:
    run.do(run.start())


@when("a caller posts to scans")
def _post(run: Run) -> None:
    async def post() -> httpx.Response:
        async with run.toy.app.router.lifespan_context(run.toy.app):
            run.started = True
            async with run.toy.client() as http:
                return await http.post("/libraries/t1/scans")

    run.answer = run.do(post())


@then(parsers.parse("it serves no upload route on {name}"))
def _no_upload(run: Run, name: str) -> None:
    assert UPLOADS[name] not in run.uploads(), f"{name} has an upload operation"


@then(parsers.parse("it serves the toolkit's upload route on {name}"))
def _upload(run: Run, name: str) -> None:
    assert UPLOADS[name] in run.uploads(), f"{name} has no upload operation"


@then("the consumer route answers")
def _consumer_answers(run: Run) -> None:
    assert run.answer.json() == {"mine": True}, run.answer.text


@then("the service started without error")
def _started(run: Run) -> None:
    assert run.started, "the lifespan ran to its end of start-up"
