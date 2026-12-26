"""The expected class of the writes the query surfaces share (graphql-read-write D-7)."""

import contextlib
from typing import Any

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.surface_writes import (
    delete_aggregate,
    move_aggregate,
    replace_aggregate,
)
from rdf_persistence.core.domain.exceptions import NotFound
from tests.scene import Scene
from tests.toy_mcp import mcp_scene, tenant_of
from tests.toy_service import ADA, body_of, nesting_shelf, principal_of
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
    ],
    ids=["delete", "move", "replace"],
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
