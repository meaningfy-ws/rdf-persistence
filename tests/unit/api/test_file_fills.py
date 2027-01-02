"""``file_fills``: a consumer's hook that fills the slots a file class names in ``rp_derived`` from the bytes (file-hooks D-6 to D-8)."""

from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from rdflib import Graph

from rdf_persistence import InvalidBody, RuleRefusal
from rdf_persistence.api.services.file_hooks import FileHooks
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.services.generated.library_problems import HeldKeyProblem
from tests.scene import Scene
from tests.toy_service import FIXED_HOLDER, HELD, ToyService
from tests.unit.api.file_scene import blobs, send, served
from tests.unit.api.graphql_files import SCAN_TAG, scans_with

FILLS = "A fill hook fills a file's slots from its bytes"
FAILS = "A fill hook that fails stores nothing"
UNSET = "A document does not set a filled slot"
START_UP = "Filled slots and fill hooks are checked at start-up"
NO_HOOK = pytest.mark.spec("rp-file-store", START_UP, "filled slots with no hook")
WRONG_KEY = pytest.mark.spec(
    "rp-file-store", START_UP, "a hook for a class that names no filled slot"
)
SERVICE_SLOT = pytest.mark.spec("rp-file-store", START_UP, "a filled slot the service sets")
CRASHES = pytest.mark.spec("rp-file-store", FAILS, "a hook that crashes or answers another slot")
REFUSES = pytest.mark.spec("rp-file-store", FAILS, "a hook that refuses")
NAMED = pytest.mark.spec("rp-file-store", UNSET, "a document that names a filled slot")

LOADS = "      rp_load_as_graph: true\n"
SCAN_OWN = "    slots: [scan_of]\n    annotations:\n"


def filling(tmp_path: Path, slots: str) -> Path:
    """A copy of the toy whose ``CatalogueFile``, which loads a graph, names ``slots`` as filled."""
    return scans_with(tmp_path, LOADS, f"{LOADS}      rp_derived: {slots}\n")


@pytest.fixture
def filled_schema(tmp_path: Path) -> Path:
    return filling(tmp_path, "label description")


def counts(
    name: str | None, media_type: str, content: bytes, graph: Graph | None
) -> dict[str, Any]:
    assert graph is not None, "the class loads its bytes as a graph"
    return {"label": f"{len(graph)} statements", "description": name}


GOOD = {"CatalogueFile": counts}


def nested(schema: Path, *, scan_fills: str = "") -> Path:
    """``schema`` with ``Scan`` derived from ``CatalogueFile``, naming the slot ``scan_fills`` as filled itself."""
    scans = schema.parent / "scans.yaml"
    own = f"{SCAN_OWN}      rp_derived: {scan_fills}\n" if scan_fills else SCAN_OWN
    text = scans.read_text()
    assert SCAN_OWN in text, "the fixture still has the scan's own lines"
    scans.write_text(text.replace(SCAN_OWN, f"    is_a: CatalogueFile\n{own}"))
    return schema


# what the start-up checks


@NO_HOOK
@WRONG_KEY
@pytest.mark.parametrize(
    ("fills", "error", "message"),
    [
        ({}, ValueError, "CatalogueFile: no fill hook fills"),
        (
            {**GOOD, "Scan": counts},
            ValueError,
            "names Scan, which is no served file class that names filled slots",
        ),
        (
            {**GOOD, "Book": counts},
            ValueError,
            "names Book, which is no served file class that names filled slots",
        ),
        ({"CatalogueFile": None}, TypeError, "file_fills of CatalogueFile is not callable"),
    ],
    ids=["no hook", "a class that fills none", "no file class", "not callable"],
)
def test_a_missing_or_a_wrong_hook_stops_the_start_up(
    filled_schema: Path, fills: dict[str, Any], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        ToyService(schema=filled_schema, file_fills=fills)


@SERVICE_SLOT
def test_a_filled_slot_the_service_sets_stops_the_start_up(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="CatalogueFile: sha256 is set by the service"):
        ToyService(schema=filling(tmp_path, "label sha256"), file_fills=GOOD)


@SERVICE_SLOT
def test_a_filled_slot_that_holds_its_values_stops_the_start_up(
    filled_schema: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = "rdf_persistence.api.services.file_hooks.is_held"
    monkeypatch.setattr(held, lambda _, slot: slot.name == "label")  # X3: the toy has no such slot
    with pytest.raises(ValueError, match="CatalogueFile: the filled slot label holds its values"):
        ToyService(schema=filled_schema, file_fills=GOOD)


@NO_HOOK
def test_a_derived_class_with_other_filled_slots_stops_the_start_up(filled_schema: Path) -> None:
    schema = nested(filled_schema, scan_fills="scan_of")
    with pytest.raises(ValueError, match="Scan: its filled slots differ from those of Catalogue"):
        ToyService(schema=schema, file_fills={**GOOD, "Scan": counts})


@NO_HOOK
def test_a_derived_served_class_needs_a_hook_under_its_own_key(filled_schema: Path) -> None:
    schema = nested(filled_schema)
    with pytest.raises(ValueError, match="Scan: no fill hook fills"):
        ToyService(schema=schema, file_fills=GOOD)
    ToyService(schema=schema, file_fills={**GOOD, "Scan": counts})  # starts


# the hook's answer


@pytest.mark.spec("rp-file-store", FILLS)
def test_the_filled_slots_are_the_json_names_of_a_file_class_alone(tmp_path: Path) -> None:
    schema = scans_with(tmp_path, SCAN_TAG, f"{SCAN_TAG}      rp_derived: scan_of\n")
    scans = schema.parent / "scans.yaml"
    text = scans.read_text()
    assert "  scan_of:\n" in text, "the fixture still defines the slot"
    scans.write_text(text.replace("  scan_of:\n", "  scan_of:\n    alias: of_book\n"))
    hooks = FileHooks(load_schema(schema))
    assert hooks.filled("Scan") == ("of_book",), "the alias, as a document names the slot"
    assert hooks.filled("Book") == (), "no file class"


def fill_of(schema: Path, answer: object) -> Any:
    """The fill of one file by a hook that answers ``answer``, or raises it."""

    def hook(name: str | None, media_type: str, content: bytes, graph: Graph | None) -> Any:
        if isinstance(answer, Exception):
            raise answer
        return answer

    hooks = ToyService(schema=schema, file_fills={"CatalogueFile": hook}).kit.file_hooks
    return hooks.fill("CatalogueFile", "a.ttl", "text/turtle", b"", Graph())


@CRASHES
@pytest.mark.parametrize(
    ("answer", "error", "message", "unquoted"),
    [
        ({"label": "x", "title": "secret"}, TypeError, "names another slot", "secret"),
        (["secret"], TypeError, "is no mapping", "secret"),
        ({"label": date(2026, 1, 1)}, TypeError, "holds a value JSON cannot hold", "2026"),
        (ValueError("secret"), RuntimeError, "raised ValueError", "secret"),
    ],
    ids=["another slot", "a list", "no JSON value", "a crash"],
)
async def test_a_wrong_answer_or_a_crash_names_the_hook_and_quotes_nothing(
    filled_schema: Path, answer: object, error: type[Exception], message: str, unquoted: str
) -> None:
    with pytest.raises(error, match=message) as raised:
        await fill_of(filled_schema, answer)
    assert "fill_of.<locals>.hook" in str(raised.value), "the hook is named"
    assert unquoted not in str(raised.value), "what comes from the file is not quoted"


@pytest.mark.spec("rp-file-store", FILLS)
async def test_a_none_in_the_answer_leaves_its_slot_out(filled_schema: Path) -> None:
    filled: Mapping[str, Any] = await fill_of(filled_schema, {"label": None, "description": "d"})
    assert filled == {"description": "d"}


# the upload and the replacement

TWO = b"<urn:x:a> <urn:x:b> <urn:x:c> , <urn:x:d> ."
THREE = b"<urn:x:a> <urn:x:b> <urn:x:c> , <urn:x:d> , <urn:x:e> ."
HELD_KEY = HeldKeyProblem(
    type=HELD, title="Key held", status=409, detail="the title is held", holder=FIXED_HOLDER
)


class Hook:
    """``counts``, recording what it is called with; it refuses once ``refuses`` is set."""

    def __init__(self) -> None:
        self.calls: list[tuple[str | None, str, bytes, int]] = []
        self.refuses = False

    def __call__(
        self, name: str | None, media_type: str, content: bytes, graph: Graph | None
    ) -> dict[str, Any]:
        self.calls.append((name, media_type, content, len(graph or ())))
        if self.refuses:
            raise InvalidBody("no")
        return counts(name, media_type, content, graph)


def filled_by(schema: Path, hook: Any) -> Any:
    fills = {"CatalogueFile": hook}
    return served(schema=schema, file_fills=fills, refusal_problems=(HeldKeyProblem,))


async def catalogue(
    scene: Scene, data: bytes = TWO, doc: Any = None, over: httpx.Response | None = None
) -> httpx.Response:
    """The upload of the catalogue ``data``, or its replacement of the bytes of the file ``over`` answered; no ``doc``: an empty one."""
    doc = {} if doc is None else doc
    if over is None:
        url = f"{scene.tenant}/catalogue-files"
        return await send(scene, url=url, name="cat.ttl", data=data, doc=doc)
    url, held = f"{over.headers['location']}/content", {"If-Match": over.headers["etag"]}
    return await send(scene, "PUT", url, name="cat.ttl", data=data, doc=doc, **held)


async def shown(scene: Scene, created: httpx.Response) -> httpx.Response:
    return await scene.http.get(created.headers["location"], headers=scene.headers("ada"))


async def stored_count(scene: Scene) -> tuple[int, int]:
    """How many blobs and how many catalogues the tenant holds."""
    url = f"{scene.tenant}/catalogue-files"
    listing = await scene.http.get(url, headers=scene.headers("ada"))
    return len(await blobs(scene)), listing.json()["total"]


@pytest.mark.spec("rp-file-store", FILLS, "an upload fills the slots in its one commit")
async def test_an_upload_stores_the_hook_s_answer_in_its_one_commit(filled_schema: Path) -> None:
    hook = Hook()
    async with filled_by(filled_schema, hook) as scene:
        created = await catalogue(scene)
        assert created.status_code == 201, created.text
        answered = created.json()
        assert (answered["label"], answered["description"]) == ("2 statements", "cat.ttl")
        read = await shown(scene, created)
        assert read.json() == answered, "a read answers the same document"
        assert read.headers["etag"] == created.headers["etag"], "at the same version"
        assert hook.calls == [("cat.ttl", "text/turtle", TWO, 2)], (
            "called once, with the stored media type, the bytes and the parsed graph"
        )


@pytest.mark.spec("rp-file-store", FILLS, "an upload fills the slots in its one commit")
async def test_an_async_hook_is_awaited(filled_schema: Path) -> None:
    async def hook(*given: Any) -> dict[str, Any]:
        return counts(*given)

    async with filled_by(filled_schema, hook) as scene:
        created = await catalogue(scene)
        assert created.status_code == 201, created.text
        assert created.json()["label"] == "2 statements"


@pytest.mark.spec("rp-file-store", FILLS, "a replacement fills the slots again")
async def test_a_replacement_of_the_bytes_fills_the_slots_again(filled_schema: Path) -> None:
    hook = Hook()
    async with filled_by(filled_schema, hook) as scene:
        created = await catalogue(scene)
        replaced = await catalogue(scene, THREE, over=created)
        assert replaced.status_code == 200, replaced.text
        read = await shown(scene, created)
        assert read.json()["label"] == "3 statements", "the answer for the new bytes"
        assert read.headers["etag"] == replaced.headers["etag"], "in the replacement's own commit"
        assert len(hook.calls) == 2, "once for the upload, once for the replacement"


@NAMED
@pytest.mark.parametrize("replaces", [False, True], ids=["an upload", "a replacement"])
async def test_a_document_that_names_a_filled_slot_is_refused(
    filled_schema: Path, replaces: bool
) -> None:
    async with filled_by(filled_schema, counts) as scene:
        created = await catalogue(scene)
        before, held = await shown(scene, created), await stored_count(scene)
        over = created if replaces else None
        refused = await catalogue(scene, THREE, {"label": "Mine"}, over)
        assert refused.status_code == 422, refused.text
        assert "label is filled from the file's bytes" in refused.json()["detail"]
        assert await stored_count(scene) == held, "nothing more is stored"
        read = await shown(scene, created)
        assert read.headers["etag"] == before.headers["etag"], "nothing changed"


@REFUSES
@CRASHES
@pytest.mark.spec("rp-file-store", FAILS, "a required filled slot left out")
@pytest.mark.parametrize(
    ("answer", "status", "detail"),
    [
        (InvalidBody("no"), 422, "no"),
        (RuleRefusal(HELD_KEY), 409, "the title is held"),
        (KeyError("boom"), 500, ""),
        ({"title": "x"}, 500, ""),
        ({"description": "d"}, 422, "prefLabel"),  # the slot, by its property's name
    ],
    ids=["refuses", "its own problem", "crashes", "another slot", "a required slot left out"],
)
async def test_a_hook_that_fails_stores_nothing(
    filled_schema: Path, answer: object, status: int, detail: str
) -> None:
    def hook(*given: Any) -> Any:
        if isinstance(answer, Exception):
            raise answer
        return answer

    async with filled_by(filled_schema, hook) as scene:
        failed = await catalogue(scene)
        assert failed.status_code == status, failed.text
        assert detail in failed.json().get("detail", ""), "a refusal tells its reason"
        assert await stored_count(scene) == (0, 0), "neither a blob nor an aggregate"


@pytest.mark.spec("rp-file-store", FAILS, "a failed fill on a replacement")
async def test_a_hook_that_fails_on_a_replacement_keeps_the_earlier_file(
    filled_schema: Path,
) -> None:
    hook = Hook()
    async with filled_by(filled_schema, hook) as scene:
        created = await catalogue(scene)
        held, hook.refuses = await stored_count(scene), True
        refused = await catalogue(scene, THREE, over=created)
        assert refused.status_code == 422, refused.text
        assert refused.json()["detail"] == "no", "the hook's own refusal"
        read = await shown(scene, created)
        assert read.json() == created.json(), "the earlier values and digest"
        assert read.headers["etag"] == created.headers["etag"], "at the earlier version"
        assert await stored_count(scene) == held, "no blob more"


@REFUSES
@pytest.mark.parametrize(
    ("data", "doc"), [(b"no turtle", {}), (TWO, [])], ids=["no Turtle", "no JSON object"]
)
async def test_a_file_or_a_document_that_does_not_parse_never_reaches_the_hook(
    filled_schema: Path, data: bytes, doc: Any
) -> None:
    hook = Hook()
    async with filled_by(filled_schema, hook) as scene:
        refused = await catalogue(scene, data, doc)
        assert refused.status_code == 422, refused.text
        assert hook.calls == [], "the hook was not called"


@pytest.mark.spec("rp-file-store", FILLS, "a class with no filled slot behaves as before")
async def test_a_class_with_no_filled_slot_stores_the_document_s_own_label() -> None:
    async with served() as scene:
        created = await catalogue(scene, doc={"label": "Mine"})
        assert created.status_code == 201, created.text
        assert (await shown(scene, created)).json()["label"] == "Mine"


# the document-only change


async def changed(scene: Scene, created: httpx.Response, doc: dict[str, Any]) -> httpx.Response:
    headers = scene.headers("ada", **{"If-Match": created.headers["etag"]})
    return await scene.http.put(created.headers["location"], json=doc, headers=headers)


@pytest.mark.spec("rp-file-store", UNSET, "a document-only change keeps the filled slots")
async def test_a_document_change_keeps_the_filled_slots(filled_schema: Path) -> None:
    hook = Hook()
    async with filled_by(filled_schema, hook) as scene:
        created = await catalogue(scene)
        answer = await changed(scene, created, {})
        assert answer.status_code == 200, answer.text
        read = (await shown(scene, created)).json()
        assert (read["label"], read["description"]) == ("2 statements", "cat.ttl"), "both are kept"
        assert len(hook.calls) == 1, "the hook ran for the upload alone"


@NAMED
async def test_a_document_change_that_names_a_filled_slot_is_refused(filled_schema: Path) -> None:
    hook = Hook()
    async with filled_by(filled_schema, hook) as scene:
        created = await catalogue(scene)
        refused = await changed(scene, created, {"description": "Mine"})
        assert refused.status_code == 422, refused.text
        assert "description is filled from the file's bytes" in refused.json()["detail"]
        read = await shown(scene, created)
        assert read.json() == created.json(), "the stored document"
        assert read.headers["etag"] == created.headers["etag"], "at the earlier version"
        assert len(hook.calls) == 1, "the hook did not run"
