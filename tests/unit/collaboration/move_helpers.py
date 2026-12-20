"""What the move tests share: a book in review assigned to Rita, and the reads around it (mcp-surface D-5)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from tests.scene import Scene
from tests.toy_mcp import WRITES, add_book, call_tool, mcp_scene, tenant_of
from tests.toy_service import ADA, principal_of


async def grant_reviewers(scene: Scene) -> None:
    """Rita and Mia read the tenant and hold the assignee-bound ``reviewer`` role in it."""
    grants = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))
    held = GrantSet.model_validate(grants.json()).grants or []
    scene.access_etag = grants.headers["etag"]
    added = [
        Grant(assignee=principal_of(who), target=scene.tenant_iri, role=role)
        for who in ("rita", "mia")
        for role in ("reviewer", "reader")
        if not (who == "rita" and role == "reader")  # the scene made Rita a reader
    ]
    await scene.set_grants(GrantSet(grants=[*held, *added]))


@asynccontextmanager
async def reviewing(ceilings: dict[str, Any], **install: Any) -> AsyncIterator[tuple[Scene, str]]:
    """The toy with writes on, a book in review assigned to Rita, and the book's version."""
    async with mcp_scene(ceilings, settings=WRITES, **install) as scene:
        await grant_reviewers(scene)
        iri = await add_book(scene, "b2", "rita", in_review=True)
        yield scene, iri


def move_arguments(scene: Scene, iri: str, version: str, **extra: Any) -> dict[str, Any]:
    return {
        "tenant": tenant_of(scene),
        "iri": iri,
        "version": version,
        "target_state": "accepted",
        **extra,
    }


async def read_of(scene: Scene, iri: str) -> AggregateRead:
    """What ada's assistant reads at ``iri``."""
    read = await call_tool(scene, "read_aggregate", {"tenant": tenant_of(scene), "iri": iri})
    return AggregateRead.model_validate(read.structured_content)


async def state_of(scene: Scene, iri: str) -> str:
    return (await read_of(scene, iri)).document["workflow_status"]
