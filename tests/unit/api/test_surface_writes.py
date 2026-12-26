"""The writes the query surfaces share: the expected class and the update (graphql-read-write D-7)."""

import contextlib
import json
from typing import Any

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.surface_writes import (
    delete_aggregate,
    move_aggregate,
    replace_aggregate,
    update_aggregate,
)
from rdf_persistence.core.domain.exceptions import BadQuery, Forbidden, NotFound
from rdf_persistence.core.domain.media import JSON
from tests.scene import Scene
from tests.toy_mcp import MCP_AGENT, MCP_SETTINGS, mcp_scene, mcp_session, tenant_of
from tests.toy_service import ADA, body_of, nesting_shelf, principal_of, store_scan
from tests.unit.api.subclass_issue import store

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "GraphQL writes aggregates as the HTTP API does"
)

CALLER = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)
MAGAZINE = {"label": "Winter", "description": "Described."}


async def version_now(scene: Scene, iri: str) -> str | None:
    """The stored version of ``iri``; None once it is gone."""
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        return next((head.head_version for head in await session.heads([iri])), None)


@pytest.mark.parametrize(
    ("call", "arguments"),
    [
        (delete_aggregate, ()),
        (move_aggregate, ("in_review",)),
        (replace_aggregate, ({"label": "Other", "description": "Changed."},)),
        (update_aggregate, ({"label": "Other"},)),
    ],
    ids=["delete", "move", "replace", "update"],
)
async def test_a_shelf_is_not_found_as_a_book_and_stays(
    call: Any, arguments: tuple[Any, ...]
) -> None:
    async with mcp_scene() as scene:
        kit = scene.service.kit
        made = await scene.http.post(
            f"{scene.tenant}/shelves",
            json=body_of(nesting_shelf("shelf", [scene.book_iri])),
            headers=scene.headers(ADA),
        )
        assert made.status_code == 201, made.text
        iri = made.json()["id"]
        version = await version_now(scene, iri)
        with pytest.raises(NotFound):
            await call(
                kit,
                CALLER,
                tenant_of(scene),
                iri,
                version,
                *arguments,
                expected=kit.view.get_class("Book"),
            )
        assert await version_now(scene, iri) == version, "nothing changed"


@pytest.mark.parametrize(
    ("stored", "expected", "taken"),
    [
        ("SpecialIssue", "Magazine", True),
        ("SpecialIssue", "SpecialIssue", True),
        ("Magazine", "SpecialIssue", False),
    ],
    ids=["a sub-class", "a class without a path", "the parent class"],
)
async def test_the_expected_class_judges_the_stored_class(
    stored: str, expected: str, taken: bool
) -> None:
    async with mcp_scene() as scene:
        kit = scene.service.kit
        issue = await store(scene, stored, MAGAZINE)
        with contextlib.suppress(NotFound):
            await delete_aggregate(
                kit,
                CALLER,
                tenant_of(scene),
                issue.iri,
                issue.version,
                expected=kit.view.get_class(expected),
            )
        gone = await version_now(scene, issue.iri) is None
        assert gone is taken, f"a stored {stored} as {expected}: deleted is {gone}"


async def test_an_update_is_refused_early_to_a_caller_who_may_not_modify() -> None:
    async with mcp_scene() as scene:
        kit = scene.service.kit
        rita = VerifiedCaller(principal=principal_of("rita"), agent=None, global_roles=None)
        version = str(await version_now(scene, scene.book_iri))
        with pytest.raises(Forbidden):  # before the class is judged: not the NotFound of a Shelf
            await update_aggregate(
                kit,
                rita,
                tenant_of(scene),
                scene.book_iri,
                version,
                {"label": "Other"},
                expected=kit.view.get_class("Shelf"),
            )
        assert await version_now(scene, scene.book_iri) == version, "nothing changed"


async def test_an_update_of_a_class_the_service_writes_is_refused() -> None:
    async with mcp_scene() as scene:
        kit = scene.service.kit
        scan = await store_scan(kit, scene.tenant_iri, principal_of(ADA))
        with pytest.raises(BadQuery, match="written by the service"):
            await update_aggregate(kit, CALLER, tenant_of(scene), scan.id, "x", {})


async def test_an_update_answers_the_written_document_with_its_new_version() -> None:
    async with mcp_scene() as scene:
        kit = scene.service.kit
        version = str(await version_now(scene, scene.book_iri))
        written = await update_aggregate(
            kit, CALLER, tenant_of(scene), scene.book_iri, version, {"label": "Dune Messiah"}
        )
        stored, graph, new_version = written.stored
        document = json.loads(await kit.documents.render(stored, graph, written.cls, JSON))
        assert document["label"] == "Dune Messiah", "the written document"
        assert new_version != version, "a new version"
        assert new_version == await version_now(scene, scene.book_iri), "the stored one"


async def test_the_update_call_adds_no_mcp_tool() -> None:
    settings = MCP_SETTINGS.model_copy(update={"allow_writes": True, "allow_deletes": True})
    async with mcp_scene({MCP_AGENT: [Action.READ]}, settings=settings) as scene:
        service = scene.service
        async with mcp_session(service, service.mcp_bearer(ADA)) as session:
            listed = {tool.name for tool in (await session.list_tools()).tools}
        assert not {name for name in listed if "update" in name}, "no update tool, every switch on"
