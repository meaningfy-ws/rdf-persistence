"""``PUT {member}`` on a stored-file class changes a file's document without its bytes (file-routes-per-class D-4)."""

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from rdf_persistence import InvalidBody
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from tests.scene import Scene
from tests.tenancy_world import TURTLE
from tests.toy_service import ToyService, assert_problem, principal_of
from tests.unit.api.file_scene import blobs, document, served, uploaded

REQUIREMENT = "A file's document is changed without its bytes"
SERVICE_SET = (
    "sha256",
    "byte_size",
    "file_name",
    "media_type",
    "uploaded",
    "uploaded_by",
)
REFUSED_TITLE = "Refused title"


def refuse_a_title(old: Any, new: Any, principal: Any, reader: Any) -> None:
    """An aggregate validator that refuses the title ``REFUSED_TITLE``."""
    if new.label == REFUSED_TITLE:
        raise InvalidBody("that title is refused")


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    async with served(aggregate_validators={"Scan": [refuse_a_title]}) as made:
        yield made


async def change(
    scene: Scene,
    url: str,
    doc: dict | None = None,
    *,
    who: str = "ada",
    content_type: str = "application/json",
    **headers: str,
) -> httpx.Response:
    """``PUT`` the document ``doc`` (the scan's document by default) at ``url``; ``headers`` are added."""
    return await scene.http.put(
        url,
        content=json.dumps(document(scene) if doc is None else doc).encode(),
        headers=scene.headers(who, **{"Content-Type": content_type}, **headers),
    )


async def stored(scene: Scene) -> tuple[httpx.Response, str]:
    """A stored scan, and its URL."""
    created = await uploaded(scene)
    return created, created.headers["location"]


@pytest.mark.spec("rp-service-api", REQUIREMENT, "the title of a scan is changed")
async def test_tc_1_5a_the_title_changes_and_the_bytes_and_service_values_stay(
    scene: Scene,
) -> None:
    created, url = await stored(scene)
    keys = await blobs(scene)
    changed = await change(
        scene,
        url,
        document(scene, label="Dune, rescanned"),
        **{"If-Match": created.headers["etag"]},
    )
    assert changed.status_code == 200, changed.text
    assert changed.headers["etag"] != created.headers["etag"], "the version moved"
    body = changed.json()
    assert body["label"] == "Dune, rescanned", "the title is the new one"
    before = created.json()
    assert {k: body[k] for k in SERVICE_SET} == {k: before[k] for k in SERVICE_SET}, (
        "what the service set is unchanged"
    )
    read = await scene.http.get(f"{url}/content", headers=scene.headers("ada"))
    assert read.content == b"%PDF-1.7 a scan", "the content is the same bytes"
    assert await blobs(scene) == keys, "no blob was put or deleted"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a stale document change")
async def test_tc_1_5b_a_stale_version_is_409_and_none_is_428(scene: Scene) -> None:
    created, url = await stored(scene)
    first = await change(
        scene, url, document(scene, label="One"), **{"If-Match": created.headers["etag"]}
    )
    assert first.status_code == 200, first.text
    stale = await change(
        scene, url, document(scene, label="Two"), **{"If-Match": created.headers["etag"]}
    )
    assert stale.status_code == 409, "the first version is stale"
    assert (await change(scene, url, document(scene, label="Two"))).status_code == 428, "no version"
    after = await scene.http.get(url, headers=scene.headers("ada"))
    assert after.headers["etag"] == first.headers["etag"], "nothing changed"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "the digest may not be replaced")
async def test_tc_1_5c_a_document_naming_the_digest_is_refused_by_name(scene: Scene) -> None:
    created, url = await stored(scene)
    refused = await change(
        scene, url, document(scene, sha256="0" * 64), **{"If-Match": created.headers["etag"]}
    )
    assert_problem(refused, 422, "invalid-body")
    assert "sha256" in refused.json()["detail"], "the slot is named"
    after = await scene.http.get(url, headers=scene.headers("ada"))
    assert after.headers["etag"] == created.headers["etag"], "nothing changed"


@pytest.mark.spec("rp-service-api", REQUIREMENT)
async def test_tc_1_5d_a_body_that_is_not_json_is_415(scene: Scene) -> None:
    created, url = await stored(scene)
    refused = await change(
        scene,
        url,
        document(scene),
        content_type="text/plain",
        **{"If-Match": created.headers["etag"]},
    )
    assert_problem(refused, 415, "unsupported-media-type")


@pytest.mark.spec("rp-service-api", REQUIREMENT)
async def test_a_document_nested_past_the_parser_is_422_and_changes_nothing(
    scene: Scene,
) -> None:  # 1280
    created, url = await stored(scene)
    keys = await blobs(scene)
    refused = await scene.http.put(
        url,
        content=b"[" * 200_000 + b"]" * 200_000,
        headers=scene.headers(
            "ada", **{"Content-Type": "application/json", "If-Match": created.headers["etag"]}
        ),
    )
    assert_problem(refused, 422, "invalid-body")
    after = await scene.http.get(url, headers=scene.headers("ada"))
    assert after.headers["etag"] == created.headers["etag"], "nothing changed"
    assert await blobs(scene) == keys, "no blob was put or deleted"


@pytest.mark.spec("rp-service-api", REQUIREMENT)
async def test_tc_1_5e_an_aggregate_of_another_class_is_404_and_unchanged(scene: Scene) -> None:
    await uploaded(scene)
    before = await scene.http.get(scene.book, headers=scene.headers("ada"))
    url = f"{scene.tenant}/scans/{scene.book.rsplit('/', 1)[1]}"
    refused = await change(
        scene, url, document(scene, label="Hijacked"), **{"If-Match": scene.book_etag}
    )
    assert refused.status_code == 404, refused.text
    after = await scene.http.get(scene.book, headers=scene.headers("ada"))
    assert after.json() == before.json(), "the book is unchanged"
    assert after.headers["etag"] == before.headers["etag"], "and at its version"


@pytest.mark.spec("rp-service-api", REQUIREMENT)
async def test_tc_1_5f_an_aggregate_validator_refusal_is_422_and_changes_nothing(
    scene: Scene,
) -> None:
    created, url = await stored(scene)
    refused = await change(
        scene, url, document(scene, label=REFUSED_TITLE), **{"If-Match": created.headers["etag"]}
    )
    assert_problem(refused, 422, "invalid-body")
    after = await scene.http.get(url, headers=scene.headers("ada"))
    assert after.headers["etag"] == created.headers["etag"], "nothing changed"
    assert after.json()["label"] == created.json()["label"], "the title is the old one"


@pytest.mark.spec("rp-service-api", REQUIREMENT)
async def test_tc_1_5h_the_loaded_graph_of_the_aggregate_stays_registered(scene: Scene) -> None:
    created, url = await stored(scene)
    iri, kit = created.json()["id"], scene.service.kit
    async with kit.session(scene.tenant_iri, principal_of("ada")) as session:
        loaded = await session.load_graph(iri, TURTLE, rdf_format=RdfFormat.TURTLE)
        graph, _, version = await session.get_graph(iri)
        await session.replace_graph(iri, list(graph), version, loaded_graphs=[loaded])
    current = (await scene.http.get(url, headers=scene.headers("ada"))).headers["etag"]
    changed = await change(scene, url, document(scene, label="Again"), **{"If-Match": current})
    assert changed.status_code == 200, changed.text
    async with kit.session(scene.tenant_iri, principal_of("ada")) as session:
        assert await session.loaded_graphs(iri) == [loaded], "the loaded graph is still registered"


@pytest.mark.spec("rp-service-api", REQUIREMENT)
def test_tc_1_5k_scans_have_a_document_change_and_a_content_replace_and_books_the_generic_replace() -> (
    None
):
    paths = ToyService().app.openapi()["paths"]
    scans, books = "/libraries/{t}/scans/{aggregate_id}", "/libraries/{t}/books/{aggregate_id}"
    assert paths[scans]["put"]["summary"] == "Change the document of a Scan", "the change"
    assert paths[f"{scans}/content"]["put"]["summary"] == "Replace the content of a Scan"
    assert paths[books]["put"]["summary"] == "Replace a Book", "books keep the generic replace"
    assert "multipart/form-data" not in paths[scans]["put"]["requestBody"]["content"], "JSON only"


@pytest.mark.spec("rp-service-api", REQUIREMENT)
async def test_a_reader_may_not_change_a_document(scene: Scene) -> None:
    created, url = await stored(scene)
    refused = await change(
        scene, url, document(scene), who="rita", **{"If-Match": created.headers["etag"]}
    )
    assert_problem(refused, 403, "forbidden")


@pytest.mark.spec(
    "rp-service-api",
    "A reference in a write body names a stored aggregate of its class",
    "the check on every write route",
)
async def test_a_document_naming_no_stored_book_is_refused_and_changes_nothing(
    scene: Scene,
) -> None:
    created, url = await stored(scene)
    no_book = str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "Book", "books"))
    refused = await change(
        scene, url, document(scene, scan_of=no_book), **{"If-Match": created.headers["etag"]}
    )
    assert_problem(refused, 422, "invalid-body")
    assert "scan_of" in refused.json()["detail"], "the detail names the slot"
    after = await scene.http.get(url, headers=scene.headers("ada"))
    assert after.headers["etag"] == created.headers["etag"], "nothing changed"
