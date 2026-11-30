"""Write transformers through the service wiring and the generic routes (generic-write-contract PD-6, PD-7, DEC-5 to DEC-8)."""

import json
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from pydantic import BaseModel
from rdflib import RDF, URIRef

from rdf_persistence import InvalidBody, RuleRefusal
from rdf_persistence.api.entrypoints.negotiation import etag_of
from rdf_persistence.collaboration.services.aggregate_validators import WriteTransformer
from rdf_persistence.core.domain.media import JSON_LD
from tests.fixtures.library.services.generated.library_problems import HeldKeyProblem
from tests.scene import PROBLEMS, Scene, ban_reading, problem_of
from tests.toy_service import (
    A_UUID,
    DUNE_BODY,
    FIXED_HOLDER,
    HELD,
    ToyService,
    principal_of,
)

ISBN = "0441013597"
NO_LABEL = {k: v for k, v in DUNE_BODY.items() if k != "label"}
NOT_A_SLOT = "nope"


def derive(old: Any, new: Any, who: Any, reader: Any) -> None:
    return None


@pytest.mark.parametrize(
    ("key", "refused"),
    [
        ("Library", True),  # the tenant root: no generic route writes it
        ("Scan", True),  # a class the consumer writes through a session
        ("Book", False),  # a class a generic route writes
    ],
)
def test_a_key_no_generic_route_writes_stops_the_start_up_naming_it(
    key: str, refused: bool
) -> None:
    if refused:
        with pytest.raises(ValueError, match=key):
            ToyService(write_transformers={key: [derive]})
    else:
        ToyService(write_transformers={key: [derive]})


# -- the derivation on the generic create and replace (PD-7) --


async def label_from_author(old: Any, body: dict, principal: Any, reader: Any) -> dict | None:
    """The transformer of design.md's worked example: the label of a book from the author it names."""
    author = await reader.aggregate(body["written_by"]) if body.get("written_by") else None
    return {"label": f"{body['isbn']} by {author.label}"} if author else None


class Recorded:
    """A transformer that keeps what it was called with, then does what ``rule`` does."""

    def __init__(self, rule: WriteTransformer = label_from_author) -> None:
        self.rule = rule
        self.calls: list[tuple[BaseModel | None, dict]] = []

    async def __call__(self, old: Any, body: dict, principal: Any, reader: Any) -> Any:
        self.calls.append((old, body))
        result = self.rule(old, body, principal, reader)
        return await result if hasattr(result, "__await__") else result


@asynccontextmanager
async def scene_with(
    rules: Sequence[WriteTransformer], **service: Any
) -> AsyncIterator[tuple[Scene, str]]:
    """A scene whose books are transformed by ``rules``; answers it and the IRI of an author, Frank Herbert."""
    toy = ToyService(write_transformers={"Book": rules}, **service)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        author = await http.post(
            f"{scene.tenant}/authors",
            json={"label": "Frank Herbert", "description": "An author."},
            headers=scene.headers("ada"),
        )
        for rule in rules:  # the scene's own book went through the rules: they start afresh
            if isinstance(rule, Recorded):
                rule.calls.clear()
        yield scene, author.json()["id"]


def book_of(author: str, **fields: Any) -> dict:
    return {**NO_LABEL, "isbn": ISBN, "written_by": author, **fields}


async def create(scene: Scene, body: dict) -> httpx.Response:
    return await scene.http.post(f"{scene.tenant}/books", json=body, headers=scene.headers("ada"))


async def listed(scene: Scene) -> list[str]:
    page = await scene.http.get(f"{scene.tenant}/books", headers=scene.headers("ada"))
    return [item["id"] for item in page.json()["items"]]


async def test_a_required_slot_the_client_does_not_send_is_derived() -> None:
    async with scene_with([label_from_author]) as (scene, author):
        response = await create(scene, book_of(author))
        assert response.status_code == 201, response.text
        assert response.json()["label"] == f"{ISBN} by Frank Herbert", (
            "stored with the derived label"
        )


async def test_the_transformer_overwrites_the_label_the_client_sent() -> None:
    async with scene_with([label_from_author]) as (scene, author):
        response = await create(scene, book_of(author, label="mine"))
        assert response.status_code == 201, response.text
        assert response.json()["label"] == f"{ISBN} by Frank Herbert", "the derived label wins"


async def test_a_replace_gets_the_stored_book_and_derives_from_the_new_author() -> None:
    seen = Recorded()
    async with scene_with([seen]) as (scene, author):
        made = await create(scene, book_of(author))
        other = await scene.http.post(
            f"{scene.tenant}/authors",
            json={"label": "Brian Herbert", "description": "An author."},
            headers=scene.headers("ada"),
        )
        response = await scene.http.put(
            made.headers["location"],
            json=book_of(other.json()["id"]),
            headers=scene.headers("ada", **{"If-Match": made.headers["etag"]}),
        )
        assert response.status_code == 200, response.text
        old, _ = seen.calls[-1]
        assert old is not None, "it got the stored book"
        assert old.label == f"{ISBN} by Frank Herbert", "the stored book as stored"
        assert response.json()["label"] == f"{ISBN} by Brian Herbert", "derived from the new author"


async def test_an_author_the_writer_may_not_read_derives_nothing() -> None:
    async with scene_with([label_from_author]) as (scene, author):
        await ban_reading(scene, author)
        response = await create(scene, book_of(author))
        assert (response.status_code, problem_of(response).type) == (
            422,
            f"{PROBLEMS}invalid-body",
        ), response.text
        assert len(await listed(scene)) == 1, "nothing was written beside the scene's own book"


def refusing(error: Exception) -> WriteTransformer:
    """A rule that refuses a book naming an author (the scene's own book names none)."""

    def rule(old: Any, body: Any, principal: Any, reader: Any) -> None:
        if body.get("written_by"):
            raise error

    return rule


def setting_a_foreign_slot(old: Any, body: Any, principal: Any, reader: Any) -> dict | None:
    return {NOT_A_SLOT: 1} if body.get("written_by") else None


def refused_as_held() -> RuleRefusal:
    return RuleRefusal(
        HeldKeyProblem(type=HELD, title="Key held", status=409, detail="held", holder=FIXED_HOLDER)
    )


@pytest.mark.parametrize(
    ("rule", "status", "text", "service"),
    [
        (refusing(InvalidBody("no author")), 422, "no author", {}),
        (refusing(refused_as_held()), 409, HELD, {"refusal_problems": (HeldKeyProblem,)}),
        (setting_a_foreign_slot, 500, "internal-error", {}),
    ],
    ids=["invalid-body", "rule-refusal", "a-slot-the-class-does-not-have"],
)
async def test_a_transformer_that_refuses_or_fails_writes_nothing(
    rule: WriteTransformer, status: int, text: str, service: dict
) -> None:
    async with scene_with([rule], **service) as (scene, author):
        response = await create(scene, book_of(author))
        assert response.status_code == status, response.text
        assert text in response.text, "the refusal is the answer's"
        assert len(await listed(scene)) == 1, "nothing was written beside the scene's own book"


async def test_a_replace_of_a_missing_book_is_not_found_and_calls_no_transformer() -> None:
    seen = Recorded()
    async with scene_with([seen]) as (scene, author):
        response = await scene.http.put(
            f"{scene.tenant}/books/{A_UUID}",
            json=book_of(author),
            headers=scene.headers("ada", **{"If-Match": etag_of("v1")}),
        )
        assert response.status_code == 404, response.text
        assert seen.calls == [], "no stored book to hand it"


async def test_a_stored_root_that_does_not_decode_is_a_500_and_writes_nothing() -> None:
    seen = Recorded()
    async with scene_with([seen]) as (scene, author):
        kit = scene.service.kit
        iri = kit.aggregates.iri_of(scene.tenant_iri, "books", A_UUID)
        (book,) = kit.documents.family(kit.documents.aggregates["books"])
        async with kit.session(scene.tenant_iri, principal_of("ada")) as session:
            await session.add_graph(iri, [(URIRef(iri), RDF.type, book)])  # no label: no Book
            version = (await session.get_graph(iri))[2]
        response = await scene.http.put(
            f"{scene.tenant}/books/{A_UUID}",
            json=book_of(author),
            headers=scene.headers("ada", **{"If-Match": etag_of(version)}),
        )
        assert problem_of(response).type == f"{PROBLEMS}internal-error", response.text
        assert seen.calls == [], "the transformer was not called"


# -- JSON-LD bodies (DEC-7) --


def ld_book(scene: Scene, author: str, **fields: Any) -> dict:
    return {
        "@context": scene.service.kit.documents.context,
        "type": "Book",
        "description": "A planet.",
        "isbn": ISBN,
        "written_by": author,
        **fields,
    }


async def create_ld(scene: Scene, body: dict) -> httpx.Response:
    return await scene.http.post(
        f"{scene.tenant}/books",
        content=json.dumps(body),
        headers=scene.headers("ada", **{"Content-Type": JSON_LD}),
    )


def without_minted(value: Any) -> Any:
    """A read of a book without what differs between two writes of it: ids and times."""
    if isinstance(value, dict):
        skipped = {"id", "created", "modified", "contributor"}
        return {k: without_minted(v) for k, v in value.items() if k not in skipped}
    if isinstance(value, list):
        return [without_minted(v) for v in value]
    return value


async def test_a_json_ld_body_is_derived_as_its_json_and_stored_as_the_json_is() -> None:
    seen = Recorded()
    async with scene_with([seen]) as (scene, author):
        chapter = {"type": "Chapter", "number": 1}
        response = await create_ld(scene, ld_book(scene, author, chapters=[chapter]))
        assert response.status_code == 201, response.text
        assert seen.calls[-1][1] == {
            "type": "Book",
            "description": "A planet.",
            "isbn": ISBN,
            "written_by": author,
            "chapters": [chapter],
        }, "the plain JSON body, without the IRIs the read minted"
        as_json = await create(
            scene,
            {
                "description": "A planet.",
                "written_by": author,
                "chapters": [chapter],
                "isbn": "0441013598",
            },
        )
        assert as_json.status_code == 201, as_json.text
        assert without_minted(response.json()) == without_minted(as_json.json()) | {
            "isbn": ISBN,
            "label": f"{ISBN} by Frank Herbert",
        }, "the same book as the JSON one (its isbn aside, the key is unique), part IRIs aside"


async def test_a_json_ld_replace_keeps_the_part_it_names() -> None:
    seen = Recorded()
    async with scene_with([seen]) as (scene, author):
        made = await create(scene, book_of(author, chapters=[{"type": "Chapter", "number": 1}]))
        part = made.json()["chapters"][0]["id"]
        response = await scene.http.put(
            made.headers["location"],
            content=json.dumps(
                ld_book(
                    scene,
                    author,
                    id=made.json()["id"],
                    chapters=[{"id": part, "type": "Chapter", "number": 1}],
                )
            ),
            headers=scene.headers(
                "ada", **{"If-Match": made.headers["etag"], "Content-Type": JSON_LD}
            ),
        )
        assert response.status_code == 200, response.text
        assert seen.calls[-1][1]["chapters"][0]["id"] == part, "the transformer gets the part's IRI"
        assert response.json()["chapters"][0]["id"] == part, "the chapter keeps its IRI"


async def test_a_json_ld_body_the_parse_refuses_calls_no_transformer() -> None:
    seen = Recorded()
    async with scene_with([seen]) as (scene, author):
        other = {"id": f"{scene.tenant_iri}/books/{A_UUID}", "type": "Book", "label": "Other"}
        body = {
            "@context": scene.service.kit.documents.context,
            "@graph": [ld_book(scene, author), other],
        }
        response = await create_ld(scene, body)
        assert (response.status_code, problem_of(response).type) == (
            422,
            f"{PROBLEMS}invalid-body",
        ), response.text
        assert seen.calls == [], "refused before any rule"
        assert len(await listed(scene)) == 1, "nothing was written beside the scene's own book"


async def test_a_json_ld_body_to_a_class_without_a_transformer_is_stored_as_before() -> None:
    seen = Recorded()
    async with scene_with([seen]) as (scene, author):
        shelf = {
            "@context": scene.service.kit.documents.context,
            "type": "Shelf",
            "label": "Shelf",
            "description": "A shelf.",
            "member_class": "Book",
        }
        response = await scene.http.post(
            f"{scene.tenant}/shelves",
            content=json.dumps(shelf),
            headers=scene.headers("ada", **{"Content-Type": JSON_LD}),
        )
        assert response.status_code == 201, response.text
        assert seen.calls == [], "no transformer applies to a shelf"
