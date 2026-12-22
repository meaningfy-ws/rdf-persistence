"""``ServiceKit.write_all``: the in-process write of several aggregates in one transaction (split-the-api-kit DD-23, #759)."""

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest

from rdf_persistence import Forbidden, InvalidBody, NotFound
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api import Authorised
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from tests.fixtures.library.domain.generated.books import Book, Shelf
from tests.fixtures.library.domain.generated.scans import Scan
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, RITA, ToyService
from tests.unit.api.write_transformer_scene import ISBN, NO_LABEL, label_from_author

pytestmark = pytest.mark.spec("rp-package-boundaries", "Consumers use the public API only")

REFUSED = "a shelf holds one book at most"
SHELF_BODY = {"label": "Shelf", "description": "A shelf.", "member_class": "Book"}


def at_most_one_member(old: Any, new: Any, who: Any, reader: Any) -> None:
    if len(new.has_part or []) > 1:
        raise InvalidBody(REFUSED)


@asynccontextmanager
async def scene_with(**service: Any) -> AsyncIterator[Scene]:
    toy = ToyService(**service)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def checked_for(scene: Scene, who: str = "ada") -> Authorised:
    tenant_id = scene.tenant_iri.rsplit("/", 1)[-1]
    return await scene.service.kit.require(
        scene.headers(who)["Authorization"], tenant_id, Action.READ
    )


def post(rp_path: str, body: dict) -> PlannedWrite:
    return PlannedWrite(
        planned_method=WriteMethod.POST, planned_rp_path=rp_path, planned_body=json.dumps(body)
    )


async def stored(scene: Scene, cls: type) -> list[Any]:
    return [x async for x in scene.service.kit.aggregates_with(await checked_for(scene), cls)]


async def an_author(scene: Scene) -> str:
    made = await scene.http.post(
        f"{scene.tenant}/authors",
        json={"label": "Frank Herbert", "description": "An author."},
        headers=scene.headers("ada"),
    )
    return str(made.json()["id"])


async def test_a_write_transformer_runs_on_a_write_all_as_on_a_post() -> None:  # TC-5.8a
    async with scene_with(write_transformers={"Book": [label_from_author]}) as scene:
        author = await an_author(scene)
        body = {**NO_LABEL, "isbn": ISBN, "written_by": author}
        done = await scene.service.kit.write_all(await checked_for(scene), [post("books", body)])
        assert [w.planned_iri is not None for w in done] == [True], "the write answers its IRI"
        labels = {book.label for book in await stored(scene, Book)}
        assert f"{ISBN} by Frank Herbert" in labels, "the stored book carries the derived label"


async def test_an_aggregate_validator_refusing_one_write_stores_none() -> None:  # TC-5.8b
    async with scene_with(aggregate_validators={"Shelf": [at_most_one_member]}) as scene:
        made = [
            await scene.http.post(
                f"{scene.tenant}/books", json=dict(DUNE_BODY), headers=scene.headers("ada")
            )
            for _ in range(2)
        ]
        books = [m.json()["id"] for m in made]
        writes = [
            post("shelves", {**SHELF_BODY, "has_part": books[:1]}),
            post("shelves", {**SHELF_BODY, "has_part": books}),
        ]
        with pytest.raises(InvalidBody, match=REFUSED):
            await scene.service.kit.write_all(await checked_for(scene), writes)
        assert await stored(scene, Shelf) == [], "the first shelf is not stored either"


async def test_a_caller_whose_rights_do_not_cover_the_write_is_refused_and_nothing_is_stored() -> (
    None
):  # TC-5.8c
    async with scene_with() as scene:
        with pytest.raises(Forbidden):  # the 403 a reader's POST gets on the route
            await scene.service.kit.write_all(
                await checked_for(scene, RITA), [post("books", dict(DUNE_BODY))]
            )
        books = [b.label for b in await stored(scene, Book)]
        assert books == [DUNE_BODY["label"]], "only the scene's own book is stored"


@pytest.mark.spec(
    "rp-service-api",
    "The kit's in-process write is the transaction route's write",
    "a replace of an aggregate the caller cannot see",
)
async def test_tc_3_6a_a_replace_of_an_aggregate_with_no_graph_is_not_found_and_nothing_changes() -> (
    None
):
    async with scene_with() as scene:
        absent = scene.book_iri.rsplit("/", 1)[0] + f"/{uuid.uuid4()}"
        put = PlannedWrite(
            planned_method=WriteMethod.PUT,
            planned_rp_path="books",
            planned_iri=absent,
            planned_version="*",
            planned_body=json.dumps(DUNE_BODY),
        )
        with pytest.raises(NotFound):  # the 404 the transaction route answers
            await scene.service.kit.write_all(await checked_for(scene), [put])
        books = [b.label for b in await stored(scene, Book)]
        assert books == [DUNE_BODY["label"]], "the scene's own book alone is stored"


def scan_document(scene: Scene) -> dict:
    return {"label": "Dune, scanned", "description": "A scan.", "scan_of": scene.book_iri}


async def upload_scan(scene: Scene) -> str:
    made = await scene.http.post(
        f"{scene.tenant}/scans",
        files={"file": ("dune.pdf", b"%PDF-1.7 a scan", "application/pdf")},
        data={"document": json.dumps(scan_document(scene))},
        headers=scene.headers("ada"),
    )
    assert made.status_code == 201, made.text
    return str(made.json()["id"])


async def test_a_write_all_on_a_service_written_class_is_refused_and_nothing_changes() -> None:
    async with scene_with() as scene:
        scan_id = await upload_scan(scene)
        before = [(s.sha256, s.byte_size) for s in await stored(scene, Scan)]
        service_slots = {"sha256": "0" * 64, "byte_size": 1, "uploaded_by": "someone"}
        delete = PlannedWrite(
            planned_method=WriteMethod.DELETE,
            planned_rp_path="scans",
            planned_iri=scan_id,
            planned_version="x",
        )
        for write in (post("scans", {**scan_document(scene), **service_slots}), delete):
            with pytest.raises(InvalidBody, match="scans is not written through the generic"):
                await scene.service.kit.write_all(
                    await checked_for(scene), [post("books", dict(DUNE_BODY)), write]
                )
        after = [(s.sha256, s.byte_size) for s in await stored(scene, Scan)]
        assert after == before, "the stored scan is unchanged and none is added"
        books = [b.label for b in await stored(scene, Book)]
        assert books == [DUNE_BODY["label"]], "the first operation of the batch was not written"
