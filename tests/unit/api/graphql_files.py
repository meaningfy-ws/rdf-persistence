"""What the tests of a file's document over GraphQL share: the mutations of a scan, and REST's act beside each."""

from pathlib import Path
from typing import Any

import httpx
import pytest

from tests.scene import Scene
from tests.toy_service import ADA
from tests.unit.api.file_scene import uploaded
from tests.unit.api.transition_scene import library_with

FILES = "GraphQL serves a file's document"
REFUSALS = "A refused mutation carries the HTTP API's problem"
REFUSED = "a refusal is the HTTP API's refusal"

UPDATE = (
    "mutation($id: ID!, $v: String!, $set: ScanPatch!) {"
    " updateScan(id: $id, version: $v, set: $set) { id version label scan_of { id } sha256 } }"
)
DELETE = "mutation($id: ID!, $v: String!) { deleteScan(id: $id, version: $v) { id } }"
RESCANNED = {"label": "Dune, rescanned"}
BOTH = pytest.mark.parametrize(
    ("query", "given"), [(UPDATE, {"set": RESCANNED}), (DELETE, {})], ids=["update", "delete"]
)
SCAN_TAG = "      rp_path: scans\n"


async def scan(scene: Scene) -> tuple[str, str]:
    """A stored scan of the scene's book: its IRI and its version."""
    created = await uploaded(scene)
    return created.json()["id"], created.headers["etag"].strip('"')


def url_of(scene: Scene, iri: str) -> str:
    return f"{scene.tenant}/scans/{iri.rsplit('/', 1)[1]}"


async def over_rest(
    scene: Scene, iri: str, version: str, doc: dict[str, Any] | None, who: str = ADA
) -> httpx.Response:
    """REST's change of the document of the scan ``iri`` to ``doc``; none: its delete."""
    headers = scene.headers(who, **{"If-Match": f'"{version}"'})
    method = "DELETE" if doc is None else "PUT"
    return await scene.http.request(method, url_of(scene, iri), json=doc, headers=headers)


async def content(scene: Scene, iri: str) -> httpx.Response:
    return await scene.http.get(f"{url_of(scene, iri)}/content", headers=scene.headers(ADA))


def scans_with(tmp_path: Path, old: str, new: str) -> Path:
    """A copy of the toy library whose ``scans.yaml`` has the edit made."""
    schema = library_with(tmp_path)
    scans = schema.parent / "scans.yaml"
    text = scans.read_text()
    assert old in text, f"the fixture still has {old!r}"
    scans.write_text(text.replace(old, new))
    return schema
