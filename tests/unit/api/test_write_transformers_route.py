"""Write transformers through the service wiring and the generic routes (generic-write-contract PD-6, PD-7, DEC-5 to DEC-8)."""

import json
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
    FIXED_HOLDER,
    HELD,
    ToyService,
    principal_of,
)
from tests.unit.api.subclass_issue import store, stored_graph_reads
from tests.unit.api.write_transformer_scene import (
    ISBN,
    NO_LABEL,
    label_from_author,
    scene_keyed,
    scene_with,
)

pytestmark = pytest.mark.spec("rp-service-api", "A consumer derives slots on the generic writes")

NOT_A_SLOT = "nope"
DERIVED = "derived label"


def derive(old: Any, new: Any, who: Any, reader: Any) -> None:
    return None


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a class no generic route writes",
)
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


class Recorded:
    """A transformer that keeps what it was called with, then does what ``rule`` does."""

    def __init__(self, rule: WriteTransformer = label_from_author) -> None:
        self.rule = rule
        self.calls: list[tuple[BaseModel | None, dict]] = []

    async def __call__(self, old: Any, body: dict, principal: Any, reader: Any) -> Any:
        self.calls.append((old, body))
        result = self.rule(old, body, principal, reader)
        return await result if hasattr(result, "__await__") else result


def book_of(author: str, **fields: Any) -> dict:
    return {**NO_LABEL, "isbn": ISBN, "written_by": author, **fields}


async def create(scene: Scene, body: dict) -> httpx.Response:
    return await scene.http.post(f"{scene.tenant}/books", json=body, headers=scene.headers("ada"))


async def listed(scene: Scene) -> list[str]:
    page = await scene.http.get(f"{scene.tenant}/books", headers=scene.headers("ada"))
    return [item["id"] for item in page.json()["items"]]


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a required slot the client does not send",
)
async def test_a_required_slot_the_client_does_not_send_is_derived() -> None:
    async with scene_with([label_from_author]) as (scene, author):
        response = await create(scene, book_of(author))
        assert response.status_code == 201, response.text
        assert response.json()["label"] == f"{ISBN} by Frank Herbert", (
            "stored with the derived label"
        )


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "the transformer overwrites the client's value",
)
async def test_the_transformer_overwrites_the_label_the_client_sent() -> None:
    async with scene_with([label_from_author]) as (scene, author):
        response = await create(scene, book_of(author, label="mine"))
        assert response.status_code == 201, response.text
        assert response.json()["label"] == f"{ISBN} by Frank Herbert", "the derived label wins"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a replace gets the stored aggregate",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "an author the writer may not read",
)
async def test_an_author_the_writer_may_not_read_derives_nothing() -> None:
    async with scene_with([label_from_author]) as (scene, author):
        await ban_reading(scene, author)
        response = await create(scene, book_of(author))
        assert (response.status_code, problem_of(response).type) == (
            422,
            f"{PROBLEMS}invalid-body",
        ), response.text
        assert len(await listed(scene)) == 1, "nothing was written beside the scene's own book"


def derives_a_fixed_label(old: Any, body: dict, principal: Any, reader: Any) -> dict:
    return {"label": DERIVED}


def accepts_only_the_derived_label(old: Any, new: Any, who: Any, reader: Any) -> None:
    if new.written_by and new.label != DERIVED:  # the scene's own book names no author
        raise InvalidBody("the label is not the derived one")


@pytest.mark.parametrize(
    ("rule", "status"),
    [(derives_a_fixed_label, 201), (derive, 422)],  # derive: derives nothing
    ids=["derived-label-judged", "client-label-judged"],
)
async def test_an_aggregate_validator_judges_the_derived_body(
    rule: WriteTransformer, status: int
) -> None:
    async with scene_with(
        [rule], aggregate_validators={"Book": [accepts_only_the_derived_label]}
    ) as (scene, author):
        response = await create(scene, book_of(author, label="mine"))
        assert response.status_code == status, response.text
        assert len(await listed(scene)) == (2 if status == 201 else 1), "written only if accepted"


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


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a transformer refuses",
    part=True,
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


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD body is derived as its JSON",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD replace keeps its named parts",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD body the parse refuses",
)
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


# -- a subclass created through its parent's route (replace-keeps-its-class T9) --


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a subclass created through its parent's path",
)
@pytest.mark.parametrize("media_type", ["json", "json-ld"])
async def test_a_transformer_on_the_parent_sees_the_subclass_slots_of_a_create(
    media_type: str,
) -> None:
    seen = Recorded(derive)
    async with scene_keyed({"Magazine": [seen]}) as (scene, _):
        body = {"type": "SpecialIssue", "label": "Spring", "description": "D.", "theme": "rain"}
        if media_type == "json-ld":
            sent = {
                "content": json.dumps({"@context": scene.service.kit.documents.context, **body}),
                "headers": scene.headers("ada", **{"Content-Type": JSON_LD}),
            }
        else:
            sent = {"json": body, "headers": scene.headers("ada")}
        response = await scene.http.post(f"{scene.tenant}/magazines", **sent)
        assert response.status_code == 201, response.text
        assert seen.calls[-1][1].get("theme") == "rain", "the transformer sees the subclass's slot"
        assert response.json()["type"] == "SpecialIssue", "stored and answered as the subclass"


@pytest.mark.spec("rp-service-api", "A replace keeps the class of the aggregate it replaces")
async def test_a_transformer_on_the_parent_sees_the_stored_subclass_of_a_replace() -> None:
    seen = Recorded(derive)
    async with scene_keyed({"Magazine": [seen]}) as (scene, _):
        stored = await store(scene, "SpecialIssue", {"label": "Winter", "theme": "snow"})
        response = await stored.put({"label": "Spring"})  # no type: the stored class (T7 r1)
        assert response.status_code == 200, response.text
        assert len(seen.calls) == 1, "the transformer of the parent ran once"
        old, body = seen.calls[0]
        assert getattr(old, "theme", None) == "snow", "it sees the stored subclass's slot"
        assert body.get("label") == "Spring", "and the body sent"
        assert response.json()["type"] == "SpecialIssue", "the aggregate stays the subclass"


@pytest.mark.spec("rp-service-api", "A replace keeps the class of the aggregate it replaces")
@pytest.mark.parametrize("keyed", [False, True], ids=["no-transformer", "a-transformer"])
async def test_a_family_replace_with_a_transformer_reads_the_stored_graph_as_without_one(
    keyed: bool,
) -> None:
    """The transformer's ``old`` is the graph the replace already read (F-S21), not a read of its own."""
    seen = Recorded(derive)
    async with scene_keyed({"Magazine": [seen]} if keyed else {}) as (scene, _):
        stored = await store(scene, "SpecialIssue", {"label": "Winter", "theme": "snow"})
        before = stored_graph_reads(scene, stored.iri)
        response = await stored.put({"label": "Spring"})
        assert response.status_code == 200, response.text
        assert len(seen.calls) == int(keyed), "the transformer ran once, or not at all"
        # one before the update, one to answer (robustness-at-run-time TC-2.1a)
        assert stored_graph_reads(scene, stored.iri) - before == 2, "reads of the stored graph"
