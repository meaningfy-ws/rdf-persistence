"""The reads the query surfaces share (gated-sparql-graphql D-8): TC-2.2-1 to -3.

TC-2.2-4 (no ``mcp`` import) is held by the ``mcp-only-in-mcp-modules`` import contract.
"""

from typing import Any

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregateRead,
    ListArguments,
    ReadArguments,
)
from rdf_persistence.api.entrypoints.mcp_calls import list_aggregates, read_aggregate
from rdf_persistence.api.entrypoints.surface_reads import (
    held_page_in,
    page_in,
    read_in,
    read_many_in,
    read_of,
)
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page
from tests.scene import Scene
from tests.toy_mcp import MCP_AGENT, mcp_scene
from tests.toy_service import ADA, DUNE_BODY, body_of, nesting_shelf, principal_of
from tests.unit.api.subclass_issue import store

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API"
)
PAGES = pytest.mark.spec(
    "rp-graphql-surface",
    "A GraphQL endpoint serves the schema's aggregates",
    "a page with filters",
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
        assert page.model_dump(exclude={"next_cursor"}) == expected.model_dump(), (
            "one page for both surfaces, and MCP's has no cursor"
        )
        assert (len(page.items), page.total) == (2, 3), "filtered, then limited"


async def made(scene: Scene, path: str, body: dict[str, Any]) -> str:
    """The IRI of an aggregate ada makes under ``path``."""
    answer = await scene.http.post(f"{scene.tenant}/{path}", json=body, headers=scene.headers(ADA))
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


async def book_page(scene: Scene, pairs: list[tuple[str, str]], page_of: Any = page_in) -> Page:
    """``page_of`` the books for ada, as a query surface calls it."""
    kit = scene.service.kit
    access = await kit.gate.tenant_access(
        ADAS_ASSISTANT, scene.tenant_iri.rsplit("/", 1)[-1], Action.READ
    )
    cls = kit.documents.aggregates["books"]
    return await page_of(kit, ADAS_ASSISTANT, access, cls, pairs)


async def test_page_in_refuses_the_caller_of_one_book() -> None:  # D-20
    async with mcp_scene() as scene:
        kit = scene.service.kit
        mia = VerifiedCaller(principal=principal_of("mia"), agent=None, global_roles=None)
        book = Grant(
            assignee=mia.principal, target=str(graph_iri(scene.book_iri)), action=Action.READ
        )
        access = CallerAccess(tenant=scene.tenant_iri, state=TenantState.ACTIVE, grants=[book])
        with pytest.raises(NotFound, match=f"nothing of {scene.tenant_iri} is visible"):
            await page_in(kit, mia, access, kit.documents.aggregates["books"], [])


async def rest_page(scene: Scene, pairs: list[tuple[str, str]]) -> dict[str, Any]:
    answer = await scene.http.get(f"{scene.tenant}/books", params=pairs, headers=scene.headers(ADA))
    assert answer.status_code == 200, answer.text
    return answer.json()


@PAGES
async def test_page_in_reads_the_membership_only_when_held_is_asked() -> None:  # D-5
    async with mcp_scene() as scene:
        inner = await made(scene, "books", {**DUNE_BODY, "label": "inner"})
        below = await made(scene, "shelves", body_of(nesting_shelf("below", [inner])))
        shelf = await made(scene, "shelves", body_of(nesting_shelf("above", [below])))
        pairs = [("held_by", shelf), ("deep", "true")]
        page = await book_page(scene, pairs, held_page_in)
        assert [item["label"] for item in page.items] == ["inner"], "the sub-shelf's book alone"
        assert page.model_dump(exclude_none=True) == await rest_page(scene, pairs), "REST's page"
        unread = await book_page(scene, pairs)
        assert unread.total == 2, "page_in does not read the filter, as MCP answers today"


@PAGES
async def test_page_in_takes_a_cursor_and_answers_the_next() -> None:  # D-5
    async with mcp_scene() as scene:
        for label in ("one", "two", "three", "four"):
            await made(scene, "books", {**DUNE_BODY, "label": label})
        first = await book_page(scene, [("limit", "2")])
        assert first.next_cursor is not None, "three books follow"
        pairs = [("limit", "2"), ("cursor", first.next_cursor)]
        second = await book_page(scene, pairs)
        assert second.model_dump(exclude_none=True) == await rest_page(scene, pairs), "REST's page"
        seen = [item["id"] for item in [*first.items, *second.items]]
        assert len(set(seen)) == 4, "the second page starts after the first"


@pytest.mark.spec("rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates")
async def test_read_many_in_renders_a_subclass_without_a_path_as_itself() -> None:  # INV-1
    async with mcp_scene() as scene:
        kit = scene.service.kit
        body = {"label": "Winter", "description": "Described.", "theme": "snow"}
        issue = await store(scene, "SpecialIssue", body)
        access = await kit.gate.check(ADAS_ASSISTANT, scene.tenant_iri, issue.iri, Action.READ)
        async with kit.checked_session(ADAS_ASSISTANT, access) as session:
            found = await read_many_in(kit, session, ADAS_ASSISTANT, access, [issue.iri])
        read = found[issue.iri]
        assert isinstance(read, AggregateRead), read
        assert read.class_name == "SpecialIssue", "the class it is stored as, not the one served"
        assert read.document == (await issue.read()).json(), "REST's document, theme included"
        assert read.document["theme"] == "snow"


async def test_read_in_renders_a_subclass_as_the_served_class() -> None:  # no MCP body changes
    async with mcp_scene() as scene:
        body = {"label": "Winter", "description": "Described.", "theme": "snow"}
        issue = await store(scene, "SpecialIssue", body)
        read = await read_as_ada(scene, issue.iri)
        assert read.class_name == "Magazine", "the served class, as MCP names it"
        assert read.document == (await issue.read()).json(), "the family's frame shows the theme"


@pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL writes aggregates as the HTTP API does",
    "a write is the HTTP API's write",
)
@pytest.mark.parametrize("handed", ["SpecialIssue", "Magazine"])  # as GraphQL and MCP hand it
async def test_read_of_names_the_class_it_is_handed(handed: str) -> None:  # D-7
    async with mcp_scene() as scene:
        kit = scene.service.kit
        body = {"label": "Winter", "description": "Described.", "theme": "snow"}
        issue = await store(scene, "SpecialIssue", body)
        access = await kit.gate.check(ADAS_ASSISTANT, scene.tenant_iri, issue.iri, Action.READ)
        async with kit.checked_session(ADAS_ASSISTANT, access) as session:
            stored = await session.get_graph(issue.iri)
        read = await read_of(kit, issue.iri, stored, kit.view.get_class(handed), [])
        served = (await issue.read()).json()
        assert read.document == served, "REST's document of the sub-class"
        assert read.version == stored[2], "the version of the graph rendered"
        assert read.class_name == handed, "the class the caller hands, not one derived here"


async def test_read_in_does_not_find_the_tenant_root() -> None:  # TC-2.2-3
    async with mcp_scene() as scene:
        with pytest.raises(NotFound, match="no served aggregate"):
            await read_as_ada(scene, scene.tenant_iri)
