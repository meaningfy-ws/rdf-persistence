"""Attacks on write transformers and batch JSON-LD bodies (generic-write-contract stage 2: RISK-1, RISK-9, DEC-6 to DEC-8, DEC-11)."""

import json
import uuid
from typing import Any

import httpx
import pytest
from pydantic import TypeAdapter

from rdf_persistence import InvalidBody
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    WriteBatch,
    WriteOperation,
)
from rdf_persistence.core.domain.exceptions import Conflict, NotFound, StoreUnavailable
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from tests.scene import PROBLEMS, Scene, ban_reading, problem_of
from tests.unit.api.write_transformer_scene import (
    ISBN,
    NO_LABEL,
    SwitchableRule,
    label_from_author,
    scene_keyed,
    scene_with,
)

pytestmark = pytest.mark.spec("rp-service-api", "A consumer derives slots on the generic writes")

INDEX = "operation-index"
POST, PUT = WriteMethod.POST, WriteMethod.PUT


def book_of(author: str, **fields: Any) -> dict:
    return {**NO_LABEL, "isbn": ISBN, "written_by": author, **fields}


async def create(scene: Scene, body: dict) -> httpx.Response:
    return await scene.http.post(f"{scene.tenant}/books", json=body, headers=scene.headers("ada"))


async def count(scene: Scene, path: str = "books") -> int:
    page = await scene.http.get(f"{scene.tenant}/{path}", headers=scene.headers("ada"))
    return int(page.json()["total"])


def ld(scene: Scene, type_: str, **fields: Any) -> dict:
    return {"@context": scene.service.kit.documents.context, "type": type_, **fields}


def ld_headers(scene: Scene, **more: str) -> dict[str, str]:
    return scene.headers("ada", **{"Content-Type": JSON_LD, **more})


def titled(old: Any, body: dict, principal: Any, reader: Any) -> dict:
    return {"label": f"M:{body['description']}"}


def if_written_by(rule: Any) -> Any:
    """``rule`` for a book naming an author only (the scene's own book names none)."""

    def guarded(old: Any, body: dict, principal: Any, reader: Any) -> Any:
        return rule(old, body) if body.get("written_by") else None

    return guarded


# -- a subclass under a parent key (RISK-9, DEC-7) --


async def test_a_json_ld_replace_of_a_subclass_runs_the_rule_of_its_parent_key() -> None:
    """Probe of RISK-9: a JSON-LD create and replace of a Magazine under the key LendingItem."""
    seen = SwitchableRule(titled)
    async with scene_keyed({"LendingItem": [seen]}) as (scene, _):
        made = await scene.http.post(
            f"{scene.tenant}/magazines",
            content=json.dumps(ld(scene, "Magazine", description="d1")),
            headers=ld_headers(scene),
        )
        assert made.status_code == 201, made.text
        assert made.json()["label"] == "M:d1", "derived on the create"

        replaced = await scene.http.put(
            made.headers["location"],
            content=json.dumps(ld(scene, "Magazine", id=made.json()["id"], description="d2")),
            headers=ld_headers(scene, **{"If-Match": made.headers["etag"]}),
        )

        assert replaced.status_code == 200, replaced.text
        assert replaced.json()["label"] == "M:d2", "derived on the replace"
        old = seen.calls[-1][0]
        assert (type(old).__name__, old.label) == ("Magazine", "M:d1"), "old is the stored Magazine"


@pytest.mark.spec(
    "rp-service-api",
    "A read body goes back unchanged",
    "a type of another class",
    confidence="medium",
    part=True,
)
@pytest.mark.parametrize("media", ["json", "json-ld"])
async def test_a_replace_naming_an_unrelated_class_is_refused_before_any_rule(media: str) -> None:
    """Probe of the matrix row "a body's type names an unrelated class" under a parent key."""
    seen = SwitchableRule(titled)
    async with scene_keyed({"LendingItem": [seen]}) as (scene, _):
        made = await scene.http.post(
            f"{scene.tenant}/magazines",
            json={"description": "d1"},
            headers=scene.headers("ada"),
        )
        assert made.status_code == 201, made.text
        seen.calls.clear()
        other = {"type": "Pamphlet", "description": "d2"}
        wire = (
            {
                "json": dict(json=other),
                "json-ld": dict(content=json.dumps(ld(scene, "Pamphlet", description="d2"))),
            }
        )[media]
        headers = (
            scene.headers("ada", **{"If-Match": made.headers["etag"]})
            if media == "json"
            else ld_headers(scene, **{"If-Match": made.headers["etag"]})
        )

        replaced = await scene.http.put(made.headers["location"], headers=headers, **wire)

        assert replaced.status_code == 422, replaced.text
        assert seen.calls == [], "no rule judged a body of another class"


# -- the results a rule may give (DEC-5, DEC-8) --


def returning(value: Any) -> Any:
    return if_written_by(lambda old, body: value)


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a transformer sets a slot the class does not have",
    confidence="medium",
    part=True,
)
@pytest.mark.parametrize(
    "value",
    [{"id": "x"}, "label"],
    ids=["names-id", "a-string"],
)
async def test_a_result_that_is_no_mapping_or_names_id_or_type_is_a_500_writing_nothing(
    value: Any,
) -> None:
    """Probe of the matrix rows "result neither None nor a mapping" and "a key id or type"."""
    async with scene_with([returning(value)]) as (scene, author):
        before = await count(scene)

        response = await create(scene, book_of(author, label="mine"))

        assert response.status_code == 500, response.text
        assert problem_of(response).type == f"{PROBLEMS}internal-error", response.text
        assert await count(scene) == before, "nothing written"


async def test_a_derived_value_of_the_wrong_type_is_a_422_writing_nothing() -> None:
    """Probe of the matrix row "a derived value the shapes refuse"."""
    async with scene_with([returning({"published": "not a date"})]) as (scene, author):
        before = await count(scene)

        response = await create(scene, book_of(author, label="mine"))

        assert response.status_code == 422, response.text
        assert await count(scene) == before, "nothing written"


async def test_a_rule_may_derive_a_part_list_but_not_name_a_part_of_a_new_book() -> None:
    """Probe of DEC-5: a derived part list is minted on a create; a part it names is refused."""
    parts = [{"type": "Chapter", "number": 3}]
    async with scene_with([returning({"chapters": parts})]) as (scene, author):
        made = await create(scene, book_of(author, label="mine"))
        assert made.status_code == 201, made.text
        assert [c["number"] for c in made.json()["chapters"]] == [3], "the derived chapters"

    named = [{"id": "https://example.org/ns/library/part/1", "type": "Chapter", "number": 3}]
    async with scene_with([returning({"chapters": named})]) as (scene, author):
        refused = await create(scene, book_of(author, label="mine", isbn="0441013599"))
        assert (refused.status_code, problem_of(refused).type) == (
            422,
            f"{PROBLEMS}invalid-body",
        ), refused.text


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (Conflict("raced"), 409),
        (StoreUnavailable("down"), 503),
        (NotFound("gone"), 500),
    ],
    ids=["conflict", "store-unavailable", "not-found-is-a-bug"],
)
async def test_the_errors_a_rule_may_raise_pass_and_others_are_a_bug(
    error: Exception, status: int
) -> None:
    """Probe of DEC-8: only the listed errors pass; a NotFound of a rule is a bug in it."""

    def raising(old: Any, body: dict) -> None:
        raise error

    async with scene_with([if_written_by(raising)]) as (scene, author):
        before = await count(scene)

        response = await create(scene, book_of(author))

        assert response.status_code == status, response.text
        assert await count(scene) == before, "nothing written"


async def test_a_pydantic_validation_error_of_a_rule_is_a_422() -> None:
    """Probe of the matrix row "Transformer raises InvalidBody / ValidationError"."""

    def raising(old: Any, body: dict) -> None:
        TypeAdapter(int).validate_python("x")

    async with scene_with([if_written_by(raising)]) as (scene, author):
        response = await create(scene, book_of(author))

        assert response.status_code == 422, response.text


# -- a rule mutates what it was given (PD-7: copies) --


async def test_a_rule_that_mutates_its_arguments_changes_neither_the_body_nor_the_next_rule() -> (
    None
):
    """Probe of PD-7: each rule gets copies of ``old`` and of the body."""

    def mutating(old: Any, body: dict) -> None:
        body["label"] = "HACK"
        body["chapters"] = []
        if old is not None:
            old.label = "HACK"

    next_rule = SwitchableRule()
    async with scene_with([if_written_by(mutating), next_rule]) as (scene, author):
        chapters = [{"type": "Chapter", "number": 1}]
        made = await create(scene, book_of(author, label="mine", chapters=chapters))
        assert made.status_code == 201, made.text
        assert made.json()["label"] == "mine", "the mutation did not reach the body"
        assert len(made.json()["chapters"]) == 1, "nor did it empty the parts"

        replaced = await scene.http.put(
            made.headers["location"],
            json=book_of(author, label="again"),
            headers=scene.headers("ada", **{"If-Match": made.headers["etag"]}),
        )

        assert replaced.status_code == 200, replaced.text
        old, body = next_rule.calls[-1]
        assert (old.label, body["label"]) == ("mine", "again"), "the next rule saw both untouched"


# -- JSON-LD bodies (RISK-9, DEC-7) --


async def test_a_json_ld_body_with_a_remote_context_calls_no_rule() -> None:
    """Probe of the matrix row "JSON-LD body the parse refuses"."""
    seen = SwitchableRule()
    async with scene_with([seen]) as (scene, author):
        sent = {
            **ld(scene, "Book", written_by=author, isbn=ISBN, description="d"),
            "@context": "https://remote.example/context.jsonld",
        }

        response = await scene.http.post(
            f"{scene.tenant}/books", content=json.dumps(sent), headers=ld_headers(scene)
        )

        assert response.status_code == 422, response.text
        assert seen.calls == [], "refused before any rule"


@pytest.mark.spec("rp-service-api", "A language tag is never dropped", confidence="medium")
async def test_a_language_tag_on_a_plain_slot_is_never_a_500() -> None:
    """Probe of the matrix row "a language tag on a slot that is no language string"."""
    async with scene_with([label_from_author]) as (scene, author):
        tagged = {"@value": "A planet.", "@language": "en"}
        body = ld(scene, "Book", written_by=author, isbn=ISBN, description=tagged)

        response = await scene.http.post(
            f"{scene.tenant}/books", content=json.dumps(body), headers=ld_headers(scene)
        )

        assert response.status_code in (201, 422), response.text


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD replace keeps its named parts",
    confidence="medium",
    part=True,
)
async def test_a_json_ld_replace_keeps_a_part_named_by_a_prefix() -> None:
    """Probe of RISK-9: the part id arrives compacted under a prefix."""
    async with scene_with([label_from_author]) as (scene, author):
        made = await create(scene, book_of(author, chapters=[{"type": "Chapter", "number": 1}]))
        part = made.json()["chapters"][0]["id"]
        cut = max(part.rfind("#"), part.rfind("/")) + 1
        context = scene.service.kit.documents.context
        extended, chapter = [context, {"pp": part[:cut]}], {"id": "pp:" + part[cut:]}
        body = {**ld(scene, "Book", id=made.json()["id"], written_by=author, isbn=ISBN)}
        body.update(
            {
                "@context": extended,
                "description": "d",
                "chapters": [{**chapter, "type": "Chapter", "number": 1}],
            }
        )

        response = await scene.http.put(
            made.headers["location"],
            content=json.dumps(body),
            headers=ld_headers(scene, **{"If-Match": made.headers["etag"]}),
        )

        assert response.status_code == 200, response.text
        assert response.json()["chapters"][0]["id"] == part, "the chapter keeps its IRI"


# -- the batch (DEC-6, DEC-11, PD-13) --


def batch_of(*operations: WriteOperation) -> str:
    return WriteBatch(operations=list(operations)).model_dump_json(exclude_none=True)


async def send(scene: Scene, *operations: WriteOperation) -> httpx.Response:
    return await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        content=batch_of(*operations),
        headers=scene.headers("ada", **{"Content-Type": "application/json"}),
    )


def book_op(isbn: str, **more: Any) -> WriteOperation:
    return WriteOperation(method=POST, rp_path="books", body={**NO_LABEL, "isbn": isbn, **more})


@pytest.mark.parametrize(
    ("position", "error", "status"),
    [
        (0, InvalidBody("bad"), 422),
        (2, InvalidBody("bad"), 422),
        (0, RuntimeError("bug"), 500),
        (2, RuntimeError("bug"), 500),
    ],
    ids=["invalid-first", "invalid-third", "bug-first", "bug-third"],
)
async def test_a_refusal_of_a_rule_in_a_batch_names_its_operation(
    position: int, error: Exception, status: int
) -> None:
    """Probe of the matrix row "a batch operation of a transformed class": the index is that of the refused one.

    The ``bug-*`` cases: found a 500 of a rule's bug in a batch carries no ``Operation-Index``
    (``server_error`` in ``problems.py`` does not call ``marked``).
    """

    def rule(old: Any, body: dict, principal: Any, reader: Any) -> dict:
        if body.get("isbn") == "bad":
            raise error
        return {"label": "L"}

    async with scene_with([rule]) as (scene, _):
        before = await count(scene)
        isbns = ["ok1", "ok2", "ok3"]
        isbns[position] = "bad"

        response = await send(scene, *(book_op(i) for i in isbns))

        assert response.status_code == status, response.text
        assert response.headers.get(INDEX) == str(position), f"the headers: {response.headers}"
        assert await count(scene) == before, "nothing written"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "an author the writer may not read",
    part=True,
)
async def test_a_writer_who_may_not_read_the_author_derives_nothing_in_a_batch_either() -> None:
    """Probe of RISK-1: the batch's reader hides what the writer may not read."""
    async with scene_with([label_from_author]) as (scene, author):
        await ban_reading(scene, author)
        before = await count(scene)

        response = await send(scene, book_op(ISBN, written_by=author))

        assert response.status_code == 422, response.text
        assert response.headers.get(INDEX) == "0", f"the headers: {response.headers}"
        assert await count(scene) == before, "nothing written"


@pytest.mark.spec(
    "rp-service-api", "A consumer rule reads an aggregate its root references", confidence="medium"
)
async def test_a_rule_does_not_see_an_aggregate_created_earlier_in_its_batch() -> None:
    """Probe of DEC-6: the reader is a snapshot of what is stored; the batch's own creates are not."""
    queue: list[str] = []
    read: list[object] = []

    async def noting(old: Any, body: dict, principal: Any, reader: Any) -> dict | None:
        if body.get("written_by"):
            read.append(await reader.aggregate(body["written_by"]))
        return await label_from_author(old, body, principal, reader)

    def source(_spec: object) -> str:
        return queue.pop(0) if queue else str(uuid.uuid4())

    async with scene_with([noting], id_source=source) as (scene, _):
        drawn = str(uuid.uuid4())
        queue.append(drawn)
        future = str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "author", "authors"))
        queue.extend([drawn, str(uuid.uuid4())])
        writer = WriteOperation(
            method=POST, rp_path="authors", body={"label": "New", "description": "An author."}
        )

        response = await send(scene, writer, book_op(ISBN, written_by=future))

        assert read == [None], f"the rule saw {read}"
        assert (response.status_code, response.headers.get(INDEX)) == (422, "1"), response.text
        assert await count(scene, "authors") == 1, "only the scene's author: nothing was written"


async def test_a_json_ld_batch_replace_of_a_subclass_runs_the_rule_of_its_parent_key() -> None:
    """Probe of DEC-11 with a parent key: a batch PUT of a Magazine as JSON-LD."""
    async with scene_keyed({"LendingItem": [SwitchableRule(titled)]}) as (scene, _):
        made = await scene.http.post(
            f"{scene.tenant}/magazines", json={"description": "d1"}, headers=scene.headers("ada")
        )
        assert made.status_code == 201, made.text
        iri = made.json()["id"]
        replace = WriteOperation(
            method=PUT,
            rp_path="magazines",
            id=iri.rsplit("/", 1)[1],
            if_match=made.headers["etag"],
            body=ld(scene, "Magazine", id=iri, description="d2"),
            content_type=JSON_LD,
        )

        response = await send(scene, replace)

        assert response.status_code == 200, response.text
        got = await scene.http.get(made.headers["location"], headers=scene.headers("ada"))
        assert got.json()["label"] == "M:d2", "derived on the batch replace"
