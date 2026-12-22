"""The reads the query surfaces share (gated-sparql-graphql D-8): TC-2.2-1 to -3.

TC-2.2-4 (no ``mcp`` import) is held by the ``mcp-only-in-mcp-modules`` import contract.
"""

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregateRead,
    ListArguments,
    ReadArguments,
)
from rdf_persistence.api.entrypoints.mcp_calls import list_aggregates, read_aggregate
from rdf_persistence.api.entrypoints.surface_reads import page_in, read_in
from rdf_persistence.core.domain.exceptions import NotFound
from tests.toy_mcp import MCP_AGENT, mcp_scene
from tests.toy_service import ADA, DUNE_BODY, principal_of

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API"
)

ADAS_ASSISTANT = VerifiedCaller(principal=principal_of(ADA), agent=MCP_AGENT, global_roles=None)


async def read_as_ada(scene, iri: str) -> AggregateRead:
    """``read_in`` in a session checked for ada, as a query surface calls it."""
    kit = scene.service.kit
    tenant = kit.tenant_iri(scene.tenant_iri.rsplit("/", 1)[-1])
    access = await kit.gate.check(ADAS_ASSISTANT, tenant, iri, Action.READ)
    async with kit.checked_session(ADAS_ASSISTANT, access) as session:
        return await read_in(kit, session, ADAS_ASSISTANT, access, iri)


async def test_read_in_answers_what_read_aggregate_answers() -> None:  # TC-2.2-1
    async with mcp_scene() as scene:
        tenant = scene.tenant_iri.rsplit("/", 1)[-1]
        read = await read_as_ada(scene, scene.book_iri)
        expected = await read_aggregate(
            scene.service.kit, ADAS_ASSISTANT, ReadArguments(tenant=tenant, iri=scene.book_iri)
        )
        assert read == expected, "one read for both surfaces"


async def test_page_in_answers_what_list_aggregates_answers() -> None:  # TC-2.2-2
    async with mcp_scene() as scene:
        kit = scene.service.kit
        for label in ("rdf one", "rdf two", "rdf three"):
            made = await scene.http.post(
                f"{scene.tenant}/books",
                json={**DUNE_BODY, "label": label},
                headers=scene.headers(ADA),
            )
            assert made.status_code == 201, made.text
        tenant = scene.tenant_iri.rsplit("/", 1)[-1]
        cls = next(c for c in kit.documents.aggregates.values() if c.name == "Book")
        access = await kit.gate.tenant_access(ADAS_ASSISTANT, tenant, Action.READ)
        pairs = [("label~", "rdf"), ("limit", "2")]
        page = await page_in(kit, ADAS_ASSISTANT, access, cls, pairs)
        arguments = ListArguments.model_validate(
            {
                "tenant": tenant,
                "class_name": "Book",
                "query": [{"name": "label~", "value": "rdf"}],
                "limit": 2,
            }
        )
        expected = await list_aggregates(kit, ADAS_ASSISTANT, arguments)
        assert page == expected, "one page for both surfaces"
        assert (len(page.items or []), page.total) == (2, 3), "filtered, then limited"


async def test_read_in_does_not_find_the_tenant_root() -> None:  # TC-2.2-3
    async with mcp_scene() as scene:
        with pytest.raises(NotFound, match="no served aggregate"):
            await read_as_ada(scene, scene.tenant_iri)
