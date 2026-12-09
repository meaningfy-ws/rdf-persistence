"""The router serves a file's content: upload, read, replace and delete of a scan (split-the-api-kit D-7, D-9)."""

import hashlib
import json
import logging
import random
import shutil
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import InUseProblem
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from tests.fixtures.library.services.generated.library_problems import HeldKeyProblem
from tests.logs import records_of
from tests.scene import Scene
from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService, always_held, assert_problem, principal_of

pytestmark = pytest.mark.spec("rp-service-api", "The router serves a file's content")

PDF = "application/pdf"
FLAT = IriPolicy(aggregate_template="{tenant}/{id}")  # a book and a scan of one id share an IRI
LIMIT = 1000


def pdf_bytes(size: int = 122_880) -> bytes:
    """Random bytes with a lone CR and a lone LF inside and a CRLF at the end."""
    data = bytearray(random.Random(7).randbytes(size))
    data[1000:1002], data[2000:2002] = b"\r\x41", b"\n\x41"
    data[-2:] = b"\r\n"
    return bytes(data)


@asynccontextmanager
async def served(**service: object) -> AsyncIterator[Scene]:
    """A tenant with a book, over the toy served under a flat IRI policy."""
    toy = ToyService(iri_policy=FLAT, **service)  # type: ignore[arg-type]
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    async with served() as made:
        yield made


async def blobs(scene: Scene) -> list[str]:
    """The keys of every blob the toy's file store holds."""
    files = scene.service.files
    return [
        b.file_key for name in await files.list_buckets("") for b in await files.list_blobs(name)
    ]


def document(scene: Scene, **more: object) -> dict:
    return {
        "label": "Dune, scanned",
        "description": "A scanned copy.",
        "scan_of": scene.book_iri,
        **more,
    }


async def send(
    scene: Scene,
    method: str = "POST",
    url: str | None = None,
    *,
    who: str = "ada",
    data: bytes = b"%PDF-1.7 a scan",
    name: str = "dune.pdf",
    doc: dict | None = None,
    **headers: str,
) -> httpx.Response:
    """The multipart body of one scan, sent as ``who``; ``headers`` are added (``If-Match``)."""
    return await scene.http.request(
        method,
        url or f"{scene.tenant}/scans",
        files={"file": (name, data, PDF)},
        data={"document": json.dumps(document(scene) if doc is None else doc)},
        headers=scene.headers(who, **headers),
    )


async def uploaded(scene: Scene, **more: object) -> httpx.Response:
    response = await send(scene, **more)  # type: ignore[arg-type]
    assert response.status_code == 201, response.text
    return response


def scan_id(scene: Scene) -> str:
    return scene.book.rsplit("/", 1)[1]


@pytest.mark.spec(
    "rp-service-api", "The router serves a file's content", "a scan is uploaded and read back"
)
async def test_tc_5_2a_a_scan_is_uploaded_and_read_back(scene: Scene) -> None:
    data = pdf_bytes()
    created = await uploaded(scene, data=data)
    body = created.json()
    assert body["byte_size"] == 122_880, "the size is the bytes sent"
    assert body["sha256"] == hashlib.sha256(data).hexdigest(), "the digest is the bytes' digest"
    assert body["uploaded_by"] == principal_of("ada"), "the uploader is the caller"
    assert created.headers["etag"], "the answer carries the version"
    read = await scene.http.get(
        f"{created.headers['location']}/content", headers=scene.headers("ada")
    )
    assert read.content == data, "the same bytes come back, lone CR and LF kept"
    assert read.headers["x-content-type-options"] == "nosniff", "the browser is told not to sniff"
    assert read.headers["content-type"] == PDF, "the stored media type is served"


async def test_tc_5_2m_a_file_name_is_served_as_rfc_6266_gives_it(scene: Scene) -> None:
    created = await uploaded(scene, name="rapport été.pdf")
    read = await scene.http.get(
        f"{created.headers['location']}/content", headers=scene.headers("ada")
    )
    disposition = read.headers["content-disposition"]
    assert "filename*=UTF-8''rapport%20%C3%A9t%C3%A9.pdf" in disposition, "the UTF-8 name"
    assert 'attachment; filename="rapport _t_.pdf"' in disposition, "an ASCII fallback"


async def test_tc_5_2b_a_slot_the_service_sets_is_refused_by_name(scene: Scene) -> None:
    response = await send(scene, doc=document(scene, sha256="0" * 64))
    assert_problem(response, 422, "invalid-body")
    assert "sha256" in response.json()["detail"], "the slot is named"
    assert await blobs(scene) == [], "nothing was stored"


async def test_tc_5_2c_a_file_one_byte_over_the_limit_is_refused() -> None:
    async with served(max_file_bytes=LIMIT) as scene:
        assert_problem(await send(scene, data=b"x" * (LIMIT + 1)), 413, "payload-too-large")
        assert await blobs(scene) == [], "no blob is stored"
        assert (await send(scene, data=b"x" * LIMIT)).status_code == 201, "the limit itself fits"


SMALL_BODY = 1000  # `max_body_bytes` for the catalogue tests: the route's bound is 65536 + 1000
CATALOGUE_TYPE = "multipart/form-data; boundary=b"
FILE_STORE = "A file class sets its own byte limit"


async def post_catalogue(
    scene: Scene, body: AsyncIterator[bytes], **headers: str
) -> httpx.Response:
    """A ``POST`` to ``catalogue-files`` whose body is the stream ``body``; ``headers`` are added."""
    return await scene.http.post(
        f"{scene.tenant}/catalogue-files",
        content=body,
        headers=scene.headers("ada", **{"Content-Type": CATALOGUE_TYPE}, **headers),
    )


@pytest.mark.spec("rp-file-store", FILE_STORE, "a per-class limit")
async def test_tc_1_3e_a_declared_length_over_the_class_limit_is_refused_unread() -> None:
    pulled: list[int] = []

    async def body() -> AsyncIterator[bytes]:
        pulled.append(1)
        yield b"x" * 70_000

    async with served(max_body_bytes=SMALL_BODY) as scene:
        refused = await post_catalogue(scene, body(), **{"Content-Length": "70000"})
        assert_problem(refused, 413, "payload-too-large")
        assert pulled == [], "the body stream was never read"
        assert await blobs(scene) == [], "nothing is stored"


@pytest.mark.spec("rp-file-store", FILE_STORE, "a per-class limit")
async def test_tc_1_3f_a_chunked_body_is_refused_once_it_passes_the_class_limit_and_the_body_bound() -> (
    None
):
    async def body() -> AsyncIterator[bytes]:
        for _ in range(100):
            yield b"x" * SMALL_BODY

    async with served(max_body_bytes=SMALL_BODY) as scene:
        refused = await post_catalogue(scene, body())
        assert "content-length" not in refused.request.headers, "the body went chunked"
        assert_problem(refused, 413, "payload-too-large")
        assert await blobs(scene) == [], "nothing is stored"
        listing = await scene.http.get(
            f"{scene.tenant}/catalogue-files", headers=scene.headers("ada")
        )
        assert listing.json()["total"] == 0, "no aggregate is stored"


async def post_catalogue_file(scene: Scene, size: int) -> httpx.Response:
    """A ``POST`` to ``catalogue-files`` of a ``file`` part of ``size`` bytes and a small document."""
    return await send(
        scene,
        url=f"{scene.tenant}/catalogue-files",
        data=b"x" * size,
        doc={"label": "Catalogue", "description": "A catalogue file."},
    )


@pytest.mark.spec("rp-file-store", FILE_STORE, "a per-class limit")
async def test_tc_1_3h_a_file_part_over_the_class_limit_is_refused_with_the_body_inside_its_bound() -> (
    None
):
    async with served(
        max_body_bytes=100_000
    ) as scene:  # the body bound is 165536: only the part check refuses
        refused = await post_catalogue_file(scene, 65_537)
        assert_problem(refused, 413, "payload-too-large")
        assert await blobs(scene) == [], "nothing is stored"


@pytest.mark.spec("rp-file-store", FILE_STORE, "a class limit above the setting")
async def test_tc_1_3i_a_file_part_over_the_setting_is_refused_though_the_class_limit_is_higher() -> (
    None
):
    async with served(
        max_file_bytes=LIMIT, max_body_bytes=100_000
    ) as scene:  # the class tag is 65536
        refused = await post_catalogue_file(scene, LIMIT + 1)
        assert_problem(refused, 413, "payload-too-large")
        assert await blobs(scene) == [], "nothing is stored"


@pytest.mark.spec("rp-file-store", FILE_STORE, "no annotation keeps today's limit")
async def test_tc_1_3g_a_class_without_a_tag_takes_a_one_mib_file(scene: Scene) -> None:
    assert (await send(scene, data=b"x" * 1024 * 1024)).status_code == 201, "stored as before"


async def test_tc_5_2d_a_refused_write_deletes_the_blob() -> None:
    async with served(
        aggregate_validators={"Scan": [always_held]}, refusal_problems=(HeldKeyProblem,)
    ) as scene:
        assert_problem(await send(scene), 409, "key-held", HeldKeyProblem)
        assert scene.service.files.sent("put"), "the bytes were put first"
        assert await blobs(scene) == [], "and deleted when the write was refused"


async def test_tc_5_2e_a_failing_file_store_creates_no_aggregate(scene: Scene) -> None:
    scene.service.files.on("put", StoreUnavailable("down"))
    assert_problem(await send(scene), 503, "unavailable")
    listing = await scene.http.get(f"{scene.tenant}/scans", headers=scene.headers("ada"))
    assert listing.json()["total"] == 0, "no aggregate was created"


async def test_tc_5_2f_a_put_replaces_the_bytes_and_deletes_the_old_blob(scene: Scene) -> None:
    created = await uploaded(scene)
    [old] = await blobs(scene)
    url = f"{created.headers['location']}/content"
    replaced = await send(
        scene, "PUT", url, data=b"second", **{"If-Match": created.headers["etag"]}
    )
    assert replaced.status_code == 200, replaced.text
    assert replaced.headers["etag"] != created.headers["etag"], "the version moved"
    read = await scene.http.get(url, headers=scene.headers("ada"))
    assert read.content == b"second", "the new bytes are served"
    assert old not in await blobs(scene), "the old blob is deleted"


async def test_tc_5_2g_a_delete_removes_the_aggregate_and_its_blob(scene: Scene) -> None:
    created = await uploaded(scene)
    gone = await scene.http.delete(
        created.headers["location"],
        headers=scene.headers("ada", **{"If-Match": created.headers["etag"]}),
    )
    assert gone.status_code == 204, gone.text
    assert await blobs(scene) == [], "the blob goes with the aggregate"


async def test_tc_5_2h_a_reader_reads_the_content_but_may_not_post(scene: Scene) -> None:
    created = await uploaded(scene)
    assert_problem(await send(scene, who="rita"), 403, "forbidden")
    read = await scene.http.get(
        f"{created.headers['location']}/content", headers=scene.headers("rita")
    )
    assert read.status_code == 200, "a reader reads the content"


async def test_tc_5_2i_a_json_body_is_refused(scene: Scene) -> None:
    response = await scene.http.post(
        f"{scene.tenant}/scans", json=document(scene), headers=scene.headers("ada")
    )
    assert_problem(response, 415, "unsupported-media-type")


async def test_tc_5_2j_content_whose_blob_is_gone_is_not_found_and_logged(
    scene: Scene, caplog: pytest.LogCaptureFixture
) -> None:
    created = await uploaded(scene)
    files = scene.service.files
    [bucket] = await files.list_buckets("")
    await files.delete(bucket, (await blobs(scene))[0])
    with caplog.at_level(logging.WARNING):
        read = await scene.http.get(
            f"{created.headers['location']}/content", headers=scene.headers("ada")
        )
    assert_problem(read, 404, "not-found")  # a 404 shows no detail: it is the log that says why
    assert len(records_of(caplog, "content-missing")) == 1, "the missing content is logged"


async def test_tc_5_2l_the_file_routes_refuse_an_aggregate_of_another_class(scene: Scene) -> None:
    await uploaded(scene)
    before, keys = (
        await scene.http.get(scene.book, headers=scene.headers("ada")),
        await blobs(scene),
    )
    url = f"{scene.tenant}/scans/{scan_id(scene)}"
    held = {"If-Match": scene.book_etag}
    answers = [
        await scene.http.get(f"{url}/content", headers=scene.headers("ada")),
        await send(scene, "PUT", f"{url}/content", **held),
        await scene.http.delete(url, headers=scene.headers("ada", **held)),
    ]
    assert [a.status_code for a in answers] == [404, 404, 404], "each is a missing scan"
    after = await scene.http.get(scene.book, headers=scene.headers("ada"))
    assert after.headers["etag"] == before.headers["etag"], "the book is unchanged"
    assert await blobs(scene) == keys, "no blob was removed"
    assert scene.service.files.sent("get") == [], "no blob was read"


async def test_a_kit_replacement_without_its_version_is_refused_before_anything_is_stored(
    scene: Scene,
) -> None:
    created = await uploaded(scene)
    kit, [before] = scene.service.kit, await blobs(scene)
    with pytest.raises(ValueError, match="together"):
        await kit.upload(
            scene.tenant_iri,
            principal_of("ada"),
            kit.documents.aggregates["scans"],
            "scans",
            "multipart/form-data; boundary=b",
            b"",
            replacing=created.json()["id"],
            guard=None,
        )
    assert await blobs(scene) == [before], "nothing was stored"


@pytest.fixture
def refusing_schema(tmp_path: Path) -> Path:
    """The toy library whose scans refuse deletion while another aggregate refers to them."""
    project = tmp_path / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    scans = project / "scans.yaml"
    text = scans.read_text()
    marker = "      rp_path: scans\n      database: tenant\n"
    assert marker in text, "the fixture still has the scan annotations"
    scans.write_text(text.replace(marker, marker + "      rp_on_referenced_delete: refuse\n"))
    return project / "library.yaml"


async def test_tc_5_2o_a_delete_of_a_referred_scan_names_the_readable_referrers(
    refusing_schema: Path,
) -> None:
    async with served(schema=refusing_schema) as scene:
        created = await uploaded(scene)
        scan_iri = created.json()["id"]
        book = (await scene.http.get(scene.book, headers=scene.headers("ada"))).json()
        refer = await scene.http.put(
            scene.book,
            json={**book, "sequel_of": scan_iri},
            headers=scene.headers("ada", **{"If-Match": scene.book_etag}),
        )
        assert refer.status_code == 200, refer.text
        refused = await scene.http.delete(
            created.headers["location"],
            headers=scene.headers("ada", **{"If-Match": created.headers["etag"]}),
        )
        problem = assert_problem(refused, 409, "in-use", InUseProblem)
        assert [r.referrer for r in problem.referrers] == [scene.book_iri], (
            "the referrer the caller may read is named"
        )
        assert len(await blobs(scene)) == 1, "the blob stays with the aggregate"


BOUNDARY = "xBOUNDARYx"


def multipart_part(name: str, content: bytes, disposition: str = "") -> bytes:
    head = f'Content-Disposition: form-data; name="{name}"{disposition}\r\n\r\n'
    return f"--{BOUNDARY}\r\n{head}".encode() + content + b"\r\n"


def raw_body(
    scene: Scene, *, file_part: str = "file", disposition: str = "", extra: bool = False
) -> bytes:
    """A well-formed upload body, with the named variations; ``extra`` adds a third part."""
    parts = [
        multipart_part("document", json.dumps(document(scene)).encode()),
        multipart_part(file_part, b"x", disposition or '; filename="a.pdf"'),
    ]
    if extra:
        parts.append(multipart_part("file", b"y", '; filename="b.pdf"'))
    return b"".join(parts) + f"--{BOUNDARY}--\r\n".encode()


MALFORMED_BODIES = [
    pytest.param(lambda s: b"just some text", id="not-multipart"),
    pytest.param(lambda s: raw_body(s)[: -len(f"--{BOUNDARY}--\r\n")], id="no-closing-boundary"),
    pytest.param(lambda s: raw_body(s, extra=True), id="a-third-part"),
    pytest.param(lambda s: raw_body(s, file_part="other"), id="a-part-named-other"),
    pytest.param(
        lambda s: raw_body(s, disposition="; filename*=UTF-8''a%0D%0Ab.pdf"), id="name-with-crlf"
    ),
    pytest.param(
        lambda s: raw_body(s, disposition="; filename*=UTF-8''a%00b.pdf"), id="name-with-nul"
    ),
    pytest.param(
        lambda s: raw_body(s, disposition=f"; filename*=UTF-8''{'a' * 256}"), id="name-of-256-bytes"
    ),
]


@pytest.mark.parametrize("make_body", MALFORMED_BODIES)
async def test_tc_5_2k_and_5_2n_a_refused_body_stores_nothing(
    scene: Scene, make_body: Callable[[Scene], bytes]
) -> None:
    sent = await scene.http.post(
        f"{scene.tenant}/scans",
        content=make_body(scene),
        headers=scene.headers(
            "ada", **{"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"}
        ),
    )
    assert_problem(sent, 422, "invalid-body")
    assert await blobs(scene) == [], "no blob is stored"
    listing = await scene.http.get(f"{scene.tenant}/scans", headers=scene.headers("ada"))
    assert listing.json()["total"] == 0, "no aggregate is listed"


async def test_a_replace_or_delete_needs_the_current_version_and_changes_nothing_otherwise(
    scene: Scene,
) -> None:
    created = await uploaded(scene)
    url, current = created.headers["location"], created.headers["etag"]
    replaced = await send(scene, "PUT", f"{url}/content", data=b"second", **{"If-Match": current})
    assert replaced.status_code == 200, replaced.text
    keys, stale = await blobs(scene), current  # `current` is stale after the replacement
    bytes_before = (await scene.http.get(f"{url}/content", headers=scene.headers("ada"))).content
    answers = {
        ("PUT", "none"): await send(scene, "PUT", f"{url}/content", data=b"third"),
        ("PUT", "stale"): await send(
            scene, "PUT", f"{url}/content", data=b"third", **{"If-Match": stale}
        ),
        ("DELETE", "none"): await scene.http.delete(url, headers=scene.headers("ada")),
        ("DELETE", "stale"): await scene.http.delete(
            url, headers=scene.headers("ada", **{"If-Match": stale})
        ),
    }
    statuses = {key: answer.status_code for key, answer in answers.items()}
    assert statuses == {
        ("PUT", "none"): 428,
        ("PUT", "stale"): 409,
        ("DELETE", "none"): 428,
        ("DELETE", "stale"): 409,
    }, "no version is 428, a stale one 409"
    after = await scene.http.get(f"{url}/content", headers=scene.headers("ada"))
    assert after.content == bytes_before == b"second", "the stored bytes are unchanged"
    assert after.headers["etag"] == replaced.headers["etag"], "the aggregate is unchanged"
    assert await blobs(scene) == keys, "the blob is unchanged"
