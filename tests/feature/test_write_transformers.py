"""Steps of ``write_transformers.feature``: the service derives a field the client does not send (generic-write-contract PD-7, DEC-5 to DEC-8).

One toy service on the fakes, one event loop for the whole scenario. Its books go through one switchable rule
(``tests/unit/api/write_transformer_scene.py``) that a Given sets; it records what it was called with.
"""

import asyncio
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet, InvalidBody
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
)
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from tests.events_follow import reshape_grants
from tests.scene import Scene
from tests.toy import graph_of
from tests.toy_service import ToyService, assert_problem, principal_of
from tests.unit.api.write_transformer_scene import (
    NO_LABEL,
    SwitchableRule,
    label_from_author,
    without_minted,
)

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD body is derived as its JSON",
)
SPEC_SCENARIOS = {
    "A book replaced as JSON-LD keeps its chapter": pytest.mark.spec(
        "rp-service-api",
        "A consumer derives slots on the generic writes",
        "a JSON-LD replace keeps its named parts",
    ),
    "A changed author renames the book": pytest.mark.spec(
        "rp-service-api",
        "A consumer derives slots on the generic writes",
        "a replace gets the stored aggregate",
    ),
    "A JSON-LD body describing something else besides the book is refused": pytest.mark.spec(
        "rp-service-api",
        "A consumer derives slots on the generic writes",
        "a JSON-LD body the parse refuses",
    ),
    "A new book gets its derived name": pytest.mark.spec(
        "rp-service-api",
        "A consumer derives slots on the generic writes",
        "a required slot the client does not send",
        part=True,
    ),
    "An author the writer may not read names nothing": pytest.mark.spec(
        "rp-service-api",
        "A consumer derives slots on the generic writes",
        "an author the writer may not read",
    ),
    "The rule refuses a book": pytest.mark.spec(
        "rp-service-api", "A consumer derives slots on the generic writes", "a transformer refuses"
    ),
    "Two books added together are each named": pytest.mark.spec(
        "rp-service-api", "A consumer derives slots on the generic writes", "in a batch"
    ),
}

scenarios("write_transformers.feature")

CHAPTER = {"type": "Chapter", "number": 1}


class World:
    """One service whose books go through ``rule``, its tenant, the authors and the book the scenario made."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.rule = SwitchableRule()
        self.service = ToyService(write_transformers={"Book": [self.rule]})
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.run(self.lifespan.__aenter__())
        self.scene = self.run(Scene.set_up(self.service, self.http))
        self.authors: dict[str, str] = {}  # the name of an author -> its IRI
        self.book: httpx.Response | None = None  # the book as Ada made it
        self.answer: httpx.Response
        self.iris: list[str] = []  # the books the last request wrote

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def send(self, request) -> httpx.Response:
        """Run ``request`` as the one under test: the rule's record starts afresh."""
        self.rule.calls.clear()
        self.answer = self.run(request)
        return self.answer

    def headers(self, who: str = "ada", **extra: str) -> dict[str, str]:
        return self.scene.headers(who.lower(), **extra)

    def post(self, body: dict, who: str = "ada", content_type: str | None = None):
        extra = {"Content-Type": content_type} if content_type else {}
        return self.http.post(
            f"{self.scene.tenant}/books",
            content=json.dumps(body),
            headers=self.headers(who, **{"Content-Type": "application/json", **extra}),
        )

    def book_body(self, isbn: str, author: str | None, label: str | None = None) -> dict:
        body = {**NO_LABEL, "isbn": isbn}
        if author:
            body["written_by"] = self.authors[author]
        return {**body, "label": label} if label else body

    def ld(self, body: dict) -> dict:
        context = self.service.kit.documents.context
        return {"@context": context, "type": "Book", "description": "A planet.", **body}

    def listing(self) -> list[str]:
        page = self.run(self.http.get(f"{self.scene.tenant}/books", headers=self.headers()))
        return [item["id"] for item in page.json()["items"]]

    def read(self, iri: str) -> dict:
        url = f"{self.scene.tenant}/books/{iri.rsplit('/', 1)[1]}"
        return self.run(self.http.get(url, headers=self.headers())).json()

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def made_author(world: World, name: str) -> None:
    response = world.run(
        world.http.post(
            f"{world.scene.tenant}/authors",
            json={"label": name, "description": "An author."},
            headers=world.headers(),
        )
    )
    assert response.status_code == 201, response.text
    world.authors[name] = response.json()["id"]


def made_book(world: World, isbn: str, author: str, **fields: Any) -> None:
    world.book = world.run(world.post({**world.book_body(isbn, author), **fields}))
    assert world.book.status_code == 201, world.book.text


def written(world: World, response: httpx.Response) -> None:
    world.iris = [response.json()["id"]] if response.status_code in (200, 201) else []


def label_of(text: str) -> str | None:
    return text.split('"')[1] if '"' in text else None


# -- Given --


@given("the service derives a book's label from its ISBN and its author's label")
def _derives(world: World) -> None:
    world.rule.rule = label_from_author


@given(parsers.parse('Ada has a library with the author "{name}"'))
@given(parsers.parse('Ada has the author "{name}"'))
def _author(world: World, name: str) -> None:
    made_author(world, name)


@given(parsers.parse('the book with ISBN "{isbn}" by "{author}"'))
def _book(world: World, isbn: str, author: str) -> None:
    made_book(world, isbn, author)


@given(parsers.parse('the book with ISBN "{isbn}" by "{author}", with one chapter'))
def _book_with_chapter(world: World, isbn: str, author: str) -> None:
    made_book(world, isbn, author, chapters=[CHAPTER])


@given(parsers.parse('Bob may add books but may not read the author "{name}"'))
def _bob(world: World, name: str) -> None:
    def edit(held: GrantSet) -> GrantSet:
        bob = principal_of("bob")
        grant = Grant(assignee=bob, target=world.scene.tenant_iri, role="librarian")
        ban = Prohibition(assignee=bob, target=graph_of(world.authors[name]), action=Action.READ)
        return GrantSet(grants=[*held.grants, grant], prohibitions=[ban])

    world.run(reshape_grants(world.scene, edit))


@given(parsers.parse('the service refuses a book without an author, saying "{reason}"'))
def _refuses(world: World, reason: str) -> None:
    def rule(old: Any, body: dict, principal: Any, reader: Any) -> None:
        if not body.get("written_by"):
            raise InvalidBody(reason)

    world.rule.rule = rule


# -- When --


@when(parsers.parse('{who} adds a book with ISBN "{isbn}" by "{author}" {label}'))
def _adds(world: World, who: str, isbn: str, author: str, label: str) -> None:
    written(
        world, world.send(world.post(world.book_body(isbn, author, label_of(label)), who.lower()))
    )


@when(parsers.parse('Ada adds a book with ISBN "{isbn}" and no author'))
def _adds_no_author(world: World, isbn: str) -> None:
    written(world, world.send(world.post(world.book_body(isbn, None))))


@when(parsers.parse('Ada replaces the book with "{author}" as its author'))
def _replaces(world: World, author: str) -> None:
    assert world.book is not None
    body = world.book_body("0441013597", author)
    put = world.http.put(
        world.book.headers["location"],
        json=body,
        headers=world.headers(**{"If-Match": world.book.headers["etag"]}),
    )
    written(world, world.send(put))


@when(
    parsers.parse(
        'Ada adds together two books by "{author}", with ISBNs "{first}" and "{second}" and no labels'
    )
)
def _adds_together(world: World, author: str, first: str, second: str) -> None:
    operations = [
        WriteOperation(method=WriteMethod.POST, rp_path="books", body=world.book_body(i, author))
        for i in (first, second)
    ]
    batch = WriteBatch(operations=operations).model_dump_json(exclude_none=True)
    request = world.http.post(
        f"{world.scene.tenant}/rp-transactions",
        content=batch,
        headers=world.headers(**{"Content-Type": "application/json"}),
    )
    results = WriteBatchResult.model_validate(world.send(request).json()).results
    world.iris = [r.iri for r in results]


@when(
    parsers.parse(
        'Ada adds, written as JSON-LD, a book with ISBN "{isbn}" by "{author}", with one chapter and no label'
    )
)
def _adds_ld(world: World, isbn: str, author: str) -> None:
    body = world.ld({"isbn": isbn, "written_by": world.authors[author], "chapters": [CHAPTER]})
    written(world, world.send(world.post(body, content_type=JSON_LD)))


@when("Ada replaces the book, written as JSON-LD, naming its chapter")
def _replaces_ld(world: World) -> None:
    assert world.book is not None
    held = world.book.json()
    body = world.ld(
        {
            "id": held["id"],
            "isbn": held["isbn"],
            "written_by": held["written_by"],
            "chapters": [{"id": held["chapters"][0]["id"], **CHAPTER}],
        }
    )
    put = world.http.put(
        world.book.headers["location"],
        content=json.dumps(body),
        headers=world.headers(**{"If-Match": world.book.headers["etag"], "Content-Type": JSON_LD}),
    )
    written(world, world.send(put))


@when(
    parsers.parse(
        'Ada adds, written as JSON-LD, a book by "{author}" together with a node that is not part of it'
    )
)
def _adds_ld_with_stray(world: World, author: str) -> None:
    iri = world.scene.tenant_iri
    stray = {
        "id": f"{iri}/books/6f1c0c1e-0000-4000-8000-000000000001",
        "type": "Book",
        "label": "x",
    }
    book = world.ld({"isbn": "0441013597", "written_by": world.authors[author]})
    body = {"@context": book.pop("@context"), "@graph": [book, stray]}
    written(world, world.send(world.post(body, content_type=JSON_LD)))


# -- Then --


@then(parsers.parse('the book is stored with the label "{label}"'))
def _stored_label(world: World, label: str) -> None:
    assert world.answer.status_code in (200, 201), world.answer.text
    assert [world.read(i)["label"] for i in world.iris] == [label], "the derived label"


@then(parsers.parse('the books are stored with the labels "{first}" and "{second}"'))
def _stored_labels(world: World, first: str, second: str) -> None:
    assert world.answer.status_code == 200, world.answer.text
    assert [world.read(i)["label"] for i in world.iris] == [first, second], "each derived label"


@then("the answer is an invalid body")
def _invalid(world: World) -> None:
    assert_problem(world.answer, 422, "invalid-body")


@then(parsers.parse('the answer is an invalid body saying "{reason}"'))
def _invalid_saying(world: World, reason: str) -> None:
    assert_problem(world.answer, 422, "invalid-body")
    assert reason in world.answer.text, "the rule's reason is the answer's"


@then("no book is stored")
def _no_book(world: World) -> None:
    assert len(world.listing()) == 1, "nothing was written beside the scene's own book"


@then("the rule was given the book as plain JSON")
def _plain_json(world: World) -> None:
    (_, body) = world.rule.calls[-1]
    expected = {
        "type": "Book",
        "description": "A planet.",
        "isbn": "0441013597",
        "written_by": world.authors["Frank Herbert"],
        "chapters": [CHAPTER],
    }
    assert body == expected, "the plain JSON body, without the IRIs the read minted"


@then("the book holds what the same book sent as JSON would hold")
def _same_as_json(world: World) -> None:
    again = {
        "description": "A planet.",
        "isbn": "0441013598",
        "written_by": world.authors["Frank Herbert"],
        "chapters": [CHAPTER],
    }
    sent = world.run(world.post(again))
    assert sent.status_code == 201, sent.text
    held = world.read(world.iris[0])
    assert without_minted(held) == without_minted(sent.json()) | {
        "isbn": "0441013597",
        "label": "0441013597 by Frank Herbert",
    }, "the same book as the JSON one, its isbn aside (the key is unique), part IRIs aside"


@then("the rule was given the chapter with its address")
def _chapter_address(world: World) -> None:
    assert world.book is not None
    part = world.book.json()["chapters"][0]["id"]
    assert world.answer.status_code == 200, world.answer.text
    assert world.rule.calls[-1][1]["chapters"][0]["id"] == part, "the part's IRI"


@then("the book still holds that chapter")
def _keeps_chapter(world: World) -> None:
    assert world.book is not None
    part = world.book.json()["chapters"][0]["id"]
    assert world.read(world.iris[0])["chapters"][0]["id"] == part, "the chapter keeps its IRI"


@then("the rule was not called")
def _not_called(world: World) -> None:
    assert world.rule.calls == [], "refused before any rule"
