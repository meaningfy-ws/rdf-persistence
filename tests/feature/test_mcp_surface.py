"""Steps of ``mcp_surface.feature``: an assistant reads a book for its user over MCP (rp-mcp-surface).

One toy service with its MCP endpoint and one event loop per scenario. A tool call is the SDK's
client over an ASGI transport with a bearer for the endpoint's own audience; the 401 answers are
plain HTTP. Stage 1 serves ``read_aggregate``, so the listing half of "hidden from the user" is not
run here (stage 2).
"""

import asyncio
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

import httpx
import pytest
from mcp.types import CallToolResult
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregatePage,
    AggregateRead,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import McpSettings
from tests.scene import Scene, ban_reading
from tests.toy_mcp import (
    MCP_AGENT,
    MCP_SETTINGS,
    READ_ONLY,
    WRITES,
    add_book,
    assignable_review,
    call_tool,
    list_aggregates,
    mcp_http,
    mcp_scene,
    read_aggregate,
)
from tests.toy_service import DUNE_BODY, MCP_RESOURCE, principal_of

PROTECTED = "The MCP surface is a protected resource that acts through an agent"
ACTING = "Every MCP call acts through an agent"
SWITCHED = "Read-only unless the service allows more"
CHECKED = "Every MCP call is checked as REST checks it"
REFUSED = "A refused MCP call carries REST's problem"
SPEC_SCENARIOS = {
    "no token": pytest.mark.spec("rp-mcp-surface", PROTECTED, "no token"),
    "a token for the HTTP API": pytest.mark.spec(
        "rp-mcp-surface", PROTECTED, "a token for the HTTP API"
    ),
    "the configured agent": pytest.mark.spec("rp-mcp-surface", ACTING, "the configured agent"),
    "an agent the policy does not know": pytest.mark.spec(
        "rp-mcp-surface", ACTING, "an agent the policy does not know"
    ),
    "hidden from the user": pytest.mark.spec("rp-mcp-surface", CHECKED, "hidden from the user"),
    "arguments are checked before any read": pytest.mark.spec(
        "rp-mcp-surface",
        "The tools are built from the model at start-up",
        "arguments are checked before any read",
    ),
    "not found": pytest.mark.spec("rp-mcp-surface", REFUSED, "not found"),
    "what is pending for me": pytest.mark.spec(
        "rp-mcp-surface", "Read-only unless the service allows more", "what is pending for me"
    ),
    "hidden from the user in a listing": pytest.mark.spec(
        "rp-mcp-surface", CHECKED, "hidden from the user"
    ),
    "a tenant the user cannot see": pytest.mark.spec(
        "rp-mcp-surface", CHECKED, "a tenant the user cannot see"
    ),
    "an assistant replaces a book for its editor": pytest.mark.spec("rp-mcp-surface", SWITCHED),
    "allowed to the user, not to the agent": pytest.mark.spec(
        "rp-mcp-surface", CHECKED, "allowed to the user, not to the agent"
    ),
    "a stale version": pytest.mark.spec("rp-mcp-surface", SWITCHED, "a stale version"),
    "a body that breaks the shapes": pytest.mark.spec(
        "rp-mcp-surface", REFUSED, "a body that breaks the shapes"
    ),
}
NEW_LABEL = "Dune Messiah"
IN_REVIEW = "review:in_review"  # the workflow's compact state, as REST takes it (DD-6)

scenarios("mcp_surface.feature")

NAME = r'"(?P<{}>[^"]+)"'
WHO = r"(?P<who>Ada|Omar)"
METADATA = "https://toy.example/.well-known/oauth-protected-resource/mcp"


class World:
    """One toy service with its MCP endpoint, its scene and what the scenario's client got."""

    def __init__(self, folder: Path) -> None:
        self.workflows = [assignable_review(folder)]
        self.books: dict[str, str] = {}  # a book's name in the scenario to its IRI
        self.loop = asyncio.new_event_loop()
        self.http_answer: httpx.Response | None = None
        self.result: CallToolResult | None = None
        self.queries_sent = 0
        self.start(READ_ONLY, MCP_SETTINGS)

    def start(self, ceilings: Mapping[str, Sequence[Action]], settings: McpSettings) -> None:
        """Serve a fresh library under the agent ``ceilings`` and the endpoint's ``settings``, with the book "b1"."""
        self.books = {}
        self._ready = asyncio.Event()
        self._stop = asyncio.Event()
        self._served = self.loop.create_task(self._serve(ceilings, settings))
        waiting = self.loop.create_task(self._ready.wait())
        self.run(asyncio.wait({self._served, waiting}, return_when=asyncio.FIRST_COMPLETED))
        if self._served.done():
            self._served.result()  # the start-up failed: say why

    async def _serve(self, ceilings: Mapping[str, Sequence[Action]], settings: McpSettings) -> None:
        """Hold the service's lifespan in one task: the SDK's session manager must be left by the task that entered it."""
        async with mcp_scene(ceilings, self.workflows, settings) as scene:
            self.scene: Scene = scene
            self.books["b1"] = scene.book_iri
            self._ready.set()
            await self._stop.wait()

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def stop(self) -> None:
        self._stop.set()
        self.run(self._served)

    def close(self) -> None:
        self.stop()
        self.loop.close()

    def problem(self) -> dict:
        assert self.result is not None, "the assistant made a call"
        assert self.result.is_error, "the call was refused as a tool error"
        assert self.result.structured_content is not None, "the tool error carries a problem"
        return self.result.structured_content


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    made = World(tmp_path)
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
    world.run(ban_reading(world.scene, world.books[name]))


@given(
    parsers.re(
        rf"the book {NAME.format('name')} assigned to (?P<who>Ada|Rita), "
        r"in (?P<state>review|draft)$"
    )
)
def _pending_book(world: World, name: str, who: str, state: str) -> None:
    world.books[name] = world.run(
        add_book(world.scene, name, who.lower(), in_review=state == "review")
    )


@given(parsers.re(rf"writes are switched on and the agent ceiling is {NAME.format('ceiling')}$"))
def _writes_on(world: World, ceiling: str) -> None:
    """Serve the library afresh with the write group on and the agent allowed ``ceiling``."""
    world.stop()
    world.start({MCP_AGENT: [Action(a) for a in ceiling.split(", ")]}, WRITES)


# --- when ----------------------------------------------------------------------------------------


async def _version_of_book(world: World) -> str:
    read = await call_tool(
        world.scene,
        "read_aggregate",
        {"tenant": world.scene.tenant_iri.rsplit("/", 1)[-1], "iri": world.scene.book_iri},
    )
    return AggregateRead.model_validate(read.structured_content).version


def _replace(world: World, name: str, version: str) -> None:
    assert name == "b1", "the scene holds one book"
    arguments = {
        "tenant": world.scene.tenant_iri.rsplit("/", 1)[-1],
        "iri": world.scene.book_iri,
        "version": version,
        "document": {**DUNE_BODY, "label": NEW_LABEL},
    }
    world.result = world.run(call_tool(world.scene, "replace_aggregate", arguments))


@when(
    parsers.re(
        rf"the assistant replaces the book {NAME.format('name')} for Ada naming the version it read$"
    )
)
def _replaces(world: World, name: str) -> None:
    _replace(world, name, world.run(_version_of_book(world)))


@when(
    parsers.re(
        rf"the assistant replaces the book {NAME.format('name')} for Ada naming a stale version$"
    )
)
def _replaces_stale(world: World, name: str) -> None:
    _replace(world, name, "stale")


@when("the assistant creates a book without its title for Ada")
def _creates_untitled(world: World) -> None:
    document = {k: v for k, v in DUNE_BODY.items() if k != "label"}
    arguments = {
        "tenant": world.scene.tenant_iri.rsplit("/", 1)[-1],
        "class_name": "Book",
        "document": document,
    }
    world.result = world.run(call_tool(world.scene, "create_aggregate", arguments))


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


@when(
    parsers.re(
        r"the assistant lists the books(?: assigned to (?P<to>Ada|Rita))? in review "
        r"for (?P<who>Ada|Rita|Omar)$"
    )
)
def _lists(world: World, who: str, to: str | None = None) -> None:
    service = world.scene.service
    query = [{"name": "workflow_status", "value": IN_REVIEW}]
    if to is not None:
        query.append({"name": "assigned_to", "value": principal_of(to.lower())})
    arguments = {
        "tenant": world.scene.tenant_iri.rsplit("/", 1)[-1],
        "class_name": "Book",
        "query": query,
    }
    world.result = world.run(list_aggregates(service, service.mcp_bearer(who.lower()), arguments))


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


@then(parsers.re(rf"the book's label is {NAME.format('label')}$"))
def _label_is(world: World, label: str) -> None:
    assert world.result is not None, "the assistant made a call"
    assert not world.result.is_error, world.result
    read = AggregateRead.model_validate(world.result.structured_content)
    assert read.document["label"] == label, "the replace answers the stored document"


@then("the book keeps its label")
def _label_kept(world: World) -> None:
    read = world.run(
        call_tool(
            world.scene,
            "read_aggregate",
            {"tenant": world.scene.tenant_iri.rsplit("/", 1)[-1], "iri": world.scene.book_iri},
        )
    )
    document = AggregateRead.model_validate(read.structured_content).document
    assert document["label"] == DUNE_BODY["label"], "nothing was written"


@then(parsers.re(rf"the page holds {NAME.format('names')}$"))
def _page_holds(world: World, names: str) -> None:
    assert world.result is not None, "the assistant made a call"
    assert not world.result.is_error, world.result
    page = AggregatePage.model_validate(world.result.structured_content)
    by_iri = {iri: name for name, iri in world.books.items()}
    held = sorted(by_iri[item["id"]] for item in page.items or [])
    assert held == sorted(names.split(", ")), "the books the listing leaves"


@then(parsers.re(r"the page total is (?P<total>\d+)$"))
def _page_total(world: World, total: str) -> None:
    assert world.result is not None, "the assistant made a call"
    page = AggregatePage.model_validate(world.result.structured_content)
    assert page.total == int(total), "counted after the filter and the hidden graphs"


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
