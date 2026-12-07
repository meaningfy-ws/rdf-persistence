"""Steps of ``mcp_surface.feature``: an assistant reads a book for its user over MCP (rp-mcp-surface).

One toy service with its MCP endpoint and one event loop per scenario. A tool call is the SDK's
client over an ASGI transport with a bearer for the endpoint's own audience; the 401 answers are
plain HTTP. Stage 1 serves ``read_aggregate``, so the listing half of "hidden from the user" is not
run here (stage 2).
"""

import asyncio
from collections.abc import Iterator

import httpx
import pytest
from mcp.types import CallToolResult
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from tests.scene import Scene, ban_reading
from tests.toy_mcp import mcp_http, mcp_scene, read_aggregate
from tests.toy_service import MCP_RESOURCE

PROTECTED = "The MCP surface is a protected resource that acts through an agent"
CHECKED = "Every MCP call is checked as REST checks it"
REFUSED = "A refused MCP call carries REST's problem"
SPEC_SCENARIOS = {
    "no token": pytest.mark.spec("rp-mcp-surface", PROTECTED, "no token"),
    "a token for the HTTP API": pytest.mark.spec(
        "rp-mcp-surface", PROTECTED, "a token for the HTTP API"
    ),
    "the configured agent": pytest.mark.spec("rp-mcp-surface", PROTECTED, "the configured agent"),
    "an agent the policy does not know": pytest.mark.spec(
        "rp-mcp-surface", PROTECTED, "an agent the policy does not know"
    ),
    "hidden from the user": pytest.mark.spec("rp-mcp-surface", CHECKED, "hidden from the user"),
    "arguments are checked before any read": pytest.mark.spec(
        "rp-mcp-surface",
        "The tools are built from the model at start-up",
        "arguments are checked before any read",
    ),
    "not found": pytest.mark.spec("rp-mcp-surface", REFUSED, "not found"),
}

scenarios("mcp_surface.feature")

NAME = r'"(?P<{}>[^"]+)"'
WHO = r"(?P<who>Ada|Omar)"
METADATA = "https://toy.example/.well-known/oauth-protected-resource/mcp"


class World:
    """One toy service with its MCP endpoint, its scene and what the scenario's client got."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.http_answer: httpx.Response | None = None
        self.result: CallToolResult | None = None
        self.queries_sent = 0
        self._ready = asyncio.Event()
        self._stop = asyncio.Event()
        self._served = self.loop.create_task(self._serve())
        waiting = self.loop.create_task(self._ready.wait())
        self.run(asyncio.wait({self._served, waiting}, return_when=asyncio.FIRST_COMPLETED))
        if self._served.done():
            self._served.result()  # the start-up failed: say why

    async def _serve(self) -> None:
        """Hold the service's lifespan in one task: the SDK's session manager must be left by the task that entered it."""
        async with mcp_scene() as scene:
            self.scene: Scene = scene
            self._ready.set()
            await self._stop.wait()

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self._stop.set()
        self.run(self._served)
        self.loop.close()

    def problem(self) -> dict:
        assert self.result is not None, "the assistant made a call"
        assert self.result.is_error, "the call was refused as a tool error"
        assert self.result.structured_content is not None, "the tool error carries a problem"
        return self.result.structured_content


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


# --- given ---------------------------------------------------------------------------------------


@given(
    parsers.re(
        rf"a library with the book {NAME.format('name')}, made by Ada, "
        rf"served over MCP with the agent ceiling {NAME.format('ceiling')}$"
    )
)
def _library(world: World, name: str, ceiling: str) -> None:
    """The background: the scene holds the book, and the MCP agent's ceiling is ``read``."""
    assert (name, ceiling) == ("b1", "read"), "the scene holds one book under a read-only agent"


@given(parsers.re(rf"a Prohibition of read on the book {NAME.format('name')} for Ada$"))
def _prohibition(world: World, name: str) -> None:
    world.run(ban_reading(world.scene, world.scene.book_iri))


# --- when ----------------------------------------------------------------------------------------


@when("a client calls the MCP endpoint without a token")
def _no_token(world: World) -> None:
    async def call() -> httpx.Response:
        async with mcp_http(world.scene.service) as http:
            return await http.post(MCP_RESOURCE, json={})

    world.http_answer = world.run(call())


@when("a client calls the MCP endpoint with a token for the HTTP API")
def _rest_token(world: World) -> None:
    async def call() -> httpx.Response:
        async with mcp_http(world.scene.service, world.scene.headers("ada")) as http:
            return await http.post(MCP_RESOURCE, json={})

    world.http_answer = world.run(call())


@when(
    parsers.re(
        rf"the assistant reads the book {NAME.format('name')} for {WHO}"
        rf"(?: through the agent {NAME.format('agent')})?$"
    )
)
def _reads(world: World, name: str, who: str, agent: str | None = None) -> None:
    assert name == "b1", "the scene holds one book"
    service = world.scene.service
    headers = service.mcp_bearer(who.lower(), agent)
    arguments = {"tenant": world.scene.tenant_iri.rsplit("/", 1)[-1], "iri": world.scene.book_iri}
    world.result = world.run(read_aggregate(service, headers, arguments))


@when("the assistant reads a book without giving its IRI")
def _reads_without_iri(world: World) -> None:
    service = world.scene.service
    before = len(service.store.sent("query"))
    arguments = {"tenant": world.scene.tenant_iri.rsplit("/", 1)[-1]}
    world.result = world.run(read_aggregate(service, service.mcp_bearer("ada"), arguments))
    world.queries_sent = len(service.store.sent("query")) - before


# --- then ----------------------------------------------------------------------------------------


@then(parsers.re(r"the answer is (?P<status>\d+)$"))
def _status(world: World, status: str) -> None:
    assert world.http_answer is not None, "a client called the endpoint"
    assert world.http_answer.status_code == int(status), world.http_answer.text


@then("the answer names where the endpoint's metadata is")
def _names_metadata(world: World) -> None:
    assert world.http_answer is not None, "a client called the endpoint"
    challenge = world.http_answer.headers["www-authenticate"]
    assert f'resource_metadata="{METADATA}"' in challenge, challenge


@then("the book is read")
def _book_read(world: World) -> None:
    assert world.result is not None, "the assistant made a call"
    assert not world.result.is_error, world.result
    read = AggregateRead.model_validate(world.result.structured_content)
    assert read.iri == world.scene.book_iri, "the book that was asked for"
    assert read.class_name == "Book", "its served class"


@then(parsers.re(rf"its allowed actions are {NAME.format('actions')}$"))
def _allowed(world: World, actions: str) -> None:
    assert world.result is not None, "the assistant made a call"
    read = AggregateRead.model_validate(world.result.structured_content)
    assert list(read.allowed_actions or []) == actions.split(", "), (
        "the user's rights cut by the agent's ceiling"
    )


@then(
    parsers.re(
        rf"the tool error is {NAME.format('slug')} with status (?P<status>\d+)$",
    )
)
def _tool_error(world: World, slug: str, status: str) -> None:
    problem = world.problem()
    assert problem["type"].endswith(f"problems/{slug}"), f"the problem type: {problem['type']}"
    assert problem["status"] == int(status), "REST's status is in the problem"


@then(parsers.re(rf"the error names {NAME.format('field')}$"))
def _names(world: World, field: str) -> None:
    assert field in world.problem()["detail"], "the detail names the argument"


@then("nothing was read from the store")
def _nothing_read(world: World) -> None:
    assert world.queries_sent == 0, "the arguments were refused before any query"
