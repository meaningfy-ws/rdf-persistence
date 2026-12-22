"""The toy service with its MCP endpoint, and a client of it (mcp-surface D-10).

``mcp_scene`` serves the toy with ``install_mcp`` on it, under the agent ceilings a test gives, and
makes the scene's tenant with its book. ``mcp_session`` is the SDK's client over an ASGI transport:
the call goes through the edge, the SDK's app and the toolkit's calls, with no socket.
"""

from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult
from rdflib import Dataset, URIRef
from rdflib.namespace import PROV

from rdf_persistence.access.domain.generated.rp_access import Action, AgentCeiling, PolicyDocument
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api import install_mcp
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    McpSettings,
    ToolkitSettings,
)
from rdf_persistence.schema.services.vocabulary import SERVICE_AGENT
from rdf_persistence.testkit.tokens import ISSUER
from tests.scene import Scene
from tests.toy import REVIEW_WORKFLOW, ROLES
from tests.toy_service import ADA, DUNE_BODY, MCP_ORIGIN, MCP_RESOURCE, ToyService, principal_of
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS

MCP_AGENT = f"{MCP_ORIGIN}/agents/mcp"
MCP_SETTINGS = McpSettings(resource=MCP_RESOURCE, authorization_servers=[ISSUER], agent=MCP_AGENT)
READ_ONLY = {MCP_AGENT: [Action.READ]}
EDITING = {MCP_AGENT: [Action.READ, Action.MODIFY]}
ERASING = {MCP_AGENT: [Action.READ, Action.DELETE]}
WRITES = MCP_SETTINGS.model_copy(update={"allow_writes": True})
DELETES = MCP_SETTINGS.model_copy(update={"allow_writes": True, "allow_deletes": True})


def policy_of(ceilings: Mapping[str, Sequence[Action]]) -> AccessPolicy:
    """The toy's roles with the agent ceilings ``ceilings`` (agent IRI to its actions)."""
    document = PolicyDocument(
        roles=load_role_definitions(ROLES),
        agents=[AgentCeiling(agent=agent, actions=list(a)) for agent, a in ceilings.items()],
    )
    return AccessPolicy.from_document(document)


def assignable_review(folder: Path) -> Path:
    """The toy's ``review`` workflow made assignable, written in ``folder`` (DD-6)."""
    path = folder / "review.yaml"
    path.write_text(REVIEW_FOR_REVIEWERS + "assignable: true\n", encoding="utf-8")
    return path


def mcp_toy(
    ceilings: Mapping[str, Sequence[Action]] = READ_ONLY,
    workflows: Sequence[Path] = (REVIEW_WORKFLOW,),
    settings: McpSettings = MCP_SETTINGS,
    **install: Any,
) -> ToyService:
    """The toy with its MCP endpoint installed, the MCP agent and the others as ``ceilings`` say.

    ``settings`` are the endpoint's (``WRITES`` switches the write group on); ``install`` goes to ``install_service``.
    """
    toy = ToyService(
        rules=policy_of(ceilings),
        toolkit=ToolkitSettings(mcp=settings.model_copy()),
        workflows=workflows,
        **install,
    )
    install_mcp(toy.app, toy.kit, verifier=toy.mcp_verifier())
    return toy


@asynccontextmanager
async def mcp_scene(
    ceilings: Mapping[str, Sequence[Action]] = READ_ONLY,
    workflows: Sequence[Path] = (REVIEW_WORKFLOW,),
    settings: McpSettings = MCP_SETTINGS,
    **install: Any,
) -> AsyncIterator[Scene]:
    """A tenant with a book (made by ada, rita its reader) on the toy with its MCP endpoint, started."""
    toy = mcp_toy(ceilings, workflows, settings, **install)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def add_book(scene: Scene, label: str, assignee: str, *, in_review: bool) -> str:
    """A book ``label`` made by ada, assigned to ``assignee`` and moved to ``in_review`` if asked; its IRI.

    The scene's service runs an assignable ``review`` workflow (``assignable_review``).
    """
    http, ada = scene.http, scene.headers(ADA)
    made = await http.post(f"{scene.tenant}/books", json={**DUNE_BODY, "label": label}, headers=ada)
    assert made.status_code == 201, made.text
    url, etag = made.headers["location"], made.headers["etag"]
    assigned = await http.put(
        f"{url}/assignees",
        json={"assigned_to": [principal_of(assignee)]},
        headers={**ada, "If-Match": etag},
    )
    assert assigned.status_code == 200, assigned.text
    if in_review:
        moved = await http.post(
            f"{url}/transitions",
            json={"target_state": "in_review"},
            headers={**ada, "If-Match": assigned.headers["etag"]},
        )
        assert moved.status_code == 200, moved.text
    return made.json()["id"]


def mcp_http(toy: ToyService, headers: Mapping[str, str] | None = None) -> httpx.AsyncClient:
    """A plain HTTP client of the toy at the MCP endpoint's origin."""
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=toy.app, raise_app_exceptions=False),
        base_url=MCP_ORIGIN,
        headers=dict(headers or {}),
    )


@asynccontextmanager
async def mcp_session(toy: ToyService, headers: Mapping[str, str]) -> AsyncIterator[ClientSession]:
    """The SDK's client of the endpoint, sending ``headers`` (a bearer), initialised."""
    async with (
        mcp_http(toy, headers) as http,
        streamable_http_client(MCP_RESOURCE, http_client=http) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        yield session


async def list_aggregates(
    toy: ToyService, headers: Mapping[str, str], arguments: Mapping[str, object]
) -> CallToolResult:
    """One ``list_aggregates`` call as the assistant makes it."""
    async with mcp_session(toy, headers) as session:
        return await session.call_tool("list_aggregates", dict(arguments))


async def read_aggregate(
    toy: ToyService, headers: Mapping[str, str], arguments: Mapping[str, object]
) -> CallToolResult:
    """One ``read_aggregate`` call as the assistant makes it."""
    async with mcp_session(toy, headers) as session:
        return await session.call_tool("read_aggregate", dict(arguments))


async def call_tool(
    scene: Scene, name: str, arguments: Mapping[str, object], who: str = ADA
) -> CallToolResult:
    """One tool call as ``who``'s assistant, through the endpoint."""
    service = scene.service
    async with mcp_session(service, service.mcp_bearer(who)) as session:
        return await session.call_tool(name, dict(arguments))


def problem_of(result: CallToolResult) -> dict[str, Any]:
    """The problem a refused call carries; the call must be a tool error."""
    assert result.is_error, f"the call was refused: {result}"
    assert result.structured_content is not None, "the tool error carries a problem"
    return result.structured_content


def tenant_of(scene: Scene) -> str:
    """The scene's tenant id, as a tool takes it."""
    return scene.tenant_iri.rsplit("/", 1)[-1]


async def version_of(scene: Scene, iri: str) -> str:
    """The version the assistant reads for ``iri`` (the book's, when read for ada)."""
    read = await call_tool(scene, "read_aggregate", {"tenant": tenant_of(scene), "iri": iri})
    return AggregateRead.model_validate(read.structured_content).version


async def agent_acted(scene: Scene, who: str = ADA) -> bool:
    """True when some stored activity of ``who`` names the MCP agent: associated with both, its service agent, and a delegation from ``who``."""
    store, data = scene.service.store, Dataset()
    for database in await store.list_datasets():
        data.parse(data=await store.export_quads(database), format="nquads")
    user, agent = URIRef(principal_of(who)), URIRef(MCP_AGENT)

    def holds(s: URIRef, p: URIRef, o: URIRef) -> bool:
        return any(
            True for _ in data.quads((s, p, o, None))
        )  # a Dataset's triples() sees the default graph only

    for activity, _, _, _ in data.quads((None, SERVICE_AGENT, agent, None)):
        delegations = [
            d for _, _, d, _ in data.quads((agent, PROV.qualifiedDelegation, None, None))
        ]
        if (
            holds(activity, PROV.wasAssociatedWith, user)
            and holds(activity, PROV.wasAssociatedWith, agent)
            and any(
                holds(d, PROV.agent, user) and holds(d, PROV.hadActivity, activity)
                for d in delegations
            )
        ):
            return True
    return False
