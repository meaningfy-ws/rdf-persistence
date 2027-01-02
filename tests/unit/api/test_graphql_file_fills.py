"""The filled slots of a file class over GraphQL: no field of its update, kept by it (file-hooks D-9)."""

from pathlib import Path
from typing import Any

import pytest
from graphql import GraphQLInputObjectType
from rdflib import Graph

from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy, load_role_definitions
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from tests.feature.protected_slots_steps import SLOTS_POLICY
from tests.scene import Scene, grant_role
from tests.toy import ROLES
from tests.toy_service import ADA, ToyService
from tests.unit.api.file_scene import blobs, document, send
from tests.unit.api.graphql_files import FILES, SCAN_TAG, scans_with
from tests.unit.api.graphql_writes import library, post, rest, settings

LEFT_OUT = pytest.mark.spec("rp-graphql-surface", FILES, "a filled slot is not in the update")
UPDATE = (
    "mutation($id: ID!, $v: String!, $set: ScanPatch!) {"
    " updateScan(id: $id, version: $v, set: $set) { label description } }"
)
LOADS = "      rp_load_as_graph: true\n"


FILLED = "dune.pdf: %PDF-1.7 a scan"  # the name and the bytes ``send`` uploads


def named(name: str | None, media_type: str, content: bytes, graph: Graph | None) -> dict[str, Any]:
    """The description of a scan is its file's name and bytes; a scan has no graph and no validator."""
    return {"description": f"{name}: {content.decode()}"}


@pytest.fixture
def described(tmp_path: Path) -> dict[str, Any]:
    """The toy's arguments by which ``Scan`` names its description as filled."""
    schema = scans_with(tmp_path, SCAN_TAG, f"{SCAN_TAG}      rp_derived: description\n")
    return {"schema": schema, "file_fills": {"Scan": named}}


def unfilled(scene: Scene) -> dict[str, Any]:
    """The document of a scan without its filled slot."""
    doc = document(scene)
    del doc["description"]
    return doc


@LEFT_OUT
def test_the_update_of_a_file_class_has_no_field_for_a_filled_slot(
    described: dict[str, Any],
) -> None:
    patch = build_schema(ToyService(toolkit=settings(), **described).kit).get_type("ScanPatch")
    assert isinstance(patch, GraphQLInputObjectType)
    assert set(patch.fields) == {"label", "scan_of"}, "what a client writes"


@LEFT_OUT
async def test_an_update_keeps_the_filled_slot(described: dict[str, Any]) -> None:
    async with library(toy_args=described) as scene:
        created = await send(scene, doc=unfilled(scene))
        assert created.status_code == 201, created.text
        iri, version = created.json()["id"], created.headers["etag"].strip('"')
        answer = await post(scene, UPDATE, id=iri, v=version, set={"label": "Again"})
        expected = {"label": "Again", "description": FILLED}
        assert answer == {"data": {"updateScan": expected}}, "the new label, the stored description"
        read = (await rest(scene, "scans", iri)).json()
        assert {slot: read[slot] for slot in expected} == expected, "as REST reads it"


@pytest.mark.spec("rp-graphql-surface", FILES, "a file class with only filled slots")
def test_a_file_class_with_only_filled_slots_has_its_delete_and_no_update(tmp_path: Path) -> None:
    schema = scans_with(tmp_path, LOADS, f"{LOADS}      rp_derived: label description\n")
    toy = ToyService(schema=schema, file_fills={"CatalogueFile": named}, toolkit=settings())
    mutation = build_schema(toy.kit).mutation_type
    assert mutation is not None
    found = {field for field in mutation.fields if field.endswith("CatalogueFile")}
    assert found == {"deleteCatalogueFile"}


def describing_policy() -> AccessPolicy:
    """The toy's roles, with ``Scan.description`` for a cataloguer alone; a librarian may still modify a scan."""
    held = load_policy(SLOTS_POLICY)
    toy = load_role_definitions(ROLES)
    known = {role.role for role in toy}
    only = {"reader_roles": ["cataloguer"], "modifier_roles": ["cataloguer"]}
    rule = held.slots[0].model_copy(
        update={"class_name": "Scan", "slot_name": "description", **only}
    )
    roles = [*toy, *(role for role in held.roles if role.role not in known)]
    return AccessPolicy.from_document(held.model_copy(update={"roles": roles, "slots": [rule]}))


@pytest.mark.spec("rp-file-store", "A fill hook fills a file's slots from its bytes")
async def test_a_hook_writes_a_protected_slot_only_for_a_caller_who_may(
    described: dict[str, Any],
) -> None:
    """The hook answers as the caller: a slot rule refuses its value as it would the caller's own."""
    async with library(toy_args={**described, "rules": describing_policy()}) as scene:

        async def held() -> tuple[int, int]:
            listing = await scene.http.get(f"{scene.tenant}/scans", headers=scene.headers(ADA))
            return len(await blobs(scene)), listing.json()["total"]

        before = await held()
        refused = await send(scene, doc=unfilled(scene))
        assert refused.status_code == 403, refused.text
        assert await held() == before, "neither a blob nor an aggregate"

        await grant_role(scene, "mia", "cataloguer")
        created = await send(scene, who="mia", doc=unfilled(scene))
        assert created.status_code == 201, created.text
        assert created.json()["description"] == FILLED, "the hook's value, from the file's bytes"
