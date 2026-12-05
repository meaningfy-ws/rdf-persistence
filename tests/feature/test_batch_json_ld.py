"""Steps of ``batch_json_ld.feature``: a batch takes JSON-LD changes as the single routes do (generic-write-contract PD-11, DEC-11).

One toy service on the fakes, one event loop for the whole scenario. Ada is the tenant's librarian. The books go
through one switchable rule (``tests/unit/api/write_transformer_scene.py``) that does nothing until a Given sets it.
"""

import asyncio
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib.compare import isomorphic

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
)
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, ToyService, assert_problem
from tests.unit.api.cascade_shelves import AUTHOR_BODY, SHELF_BODY, Shelves
from tests.unit.api.write_transformer_scene import SwitchableRule, label_from_author, shape_of

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A batch operation carries a JSON-LD body",
    "JSON-LD and JSON operations in one batch",
)
SPEC_SCENARIOS = {
    "A book replaced as JSON-LD in a batch keeps its chapter": pytest.mark.spec(
        "rp-service-api", "A batch operation carries a JSON-LD body", "a JSON-LD replace in a batch"
    ),
    "A change in an unknown format stops the batch": pytest.mark.spec(
        "rp-service-api", "A batch operation carries a JSON-LD body", "an unknown content type"
    ),
    "A JSON-LD book in a batch gets its derived name": pytest.mark.spec(
        "rp-service-api",
        "A consumer derives slots on the generic writes",
        "a JSON-LD batch operation of a transformed class",
    ),
    "A malformed JSON-LD change stops every change": pytest.mark.spec(
        "rp-service-api",
        "A batch operation carries a JSON-LD body",
        "a malformed JSON-LD operation refuses the batch",
    ),
}

scenarios("batch_json_ld.feature")

POST, PUT = WriteMethod.POST, WriteMethod.PUT
INDEX = "operation-index"


class World:
    """One service, its tenant with a shelf and a book, and the last answer."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.rule = SwitchableRule()
        self.service = ToyService(write_transformers={"Book": [self.rule]})
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.run(self.lifespan.__aenter__())
        self.shelves = Shelves(self.run(Scene.set_up(self.service, self.http)))
        self.scene = self.shelves.scene
        self.iris: dict[str, str] = {}  # the name of a shelf, a book or an author -> its IRI
        self.answer: httpx.Response
        self.results: list = []

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def get(self, iri: str, collection: str) -> httpx.Response:
        url = self.shelves.url(iri, collection)
        return self.run(self.http.get(url, headers=self.scene.headers("ada")))

    def ld(self, body: dict) -> dict:
        return {"@context": self.service.kit.documents.context, **body}

    def operation(self, method: WriteMethod, rp_path: str, body: dict, **kept: Any):
        return WriteOperation(method=method, rp_path=rp_path, body=body, **kept)

    def send(self, *operations: WriteOperation) -> None:
        batch = WriteBatch(operations=list(operations)).model_dump_json(exclude_none=True)
        self.answer = self.run(self.post(batch))
        if self.answer.status_code == 200:
            self.results = WriteBatchResult.model_validate(self.answer.json()).results

    def post(self, content: str):
        return self.http.post(
            f"{self.scene.tenant}/rp-transactions",
            content=content,
            headers=self.scene.headers("ada", **{"Content-Type": "application/json"}),
        )

    def authors(self) -> int:
        listing = self.run(
            self.http.get(f"{self.scene.tenant}/authors", headers=self.scene.headers("ada"))
        )
        return int(listing.json()["total"])

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def new_author(world: World) -> dict:
    return {"type": "Author", **AUTHOR_BODY}


# -- Given --


@given(
    parsers.parse(
        'Ada has a library with the empty shelf "{shelf}" and the book "{book}", which has a chapter'
    )
)
def _library(world: World, shelf: str, book: str) -> None:
    world.iris[book] = world.run(world.shelves.book())
    world.iris[shelf] = world.run(world.shelves.shelf())


@given("the service derives a book's label from its ISBN and its author's label")
def _derives(world: World) -> None:
    world.rule.rule = label_from_author


@given(parsers.parse('Ada has the author "{name}"'))
def _author(world: World, name: str) -> None:
    world.iris[name] = world.run(world.shelves.made("authors", {**AUTHOR_BODY, "label": name}))


# -- When --


@when(
    parsers.parse(
        'Ada sends together: a new author written as JSON-LD, then shelf "{shelf}" now holds "{book}" as JSON'
    )
)
def _author_and_shelf(world: World, shelf: str, book: str) -> None:
    iri = world.iris[shelf]
    version = world.run(world.shelves.version(iri))
    shelf_body = {**SHELF_BODY, "has_part": [world.iris[book]]}
    world.send(
        world.operation(POST, "authors", world.ld(new_author(world)), content_type=JSON_LD),
        world.operation(PUT, "shelves", shelf_body, id=iri.rsplit("/", 1)[1], if_match=version),
    )


@when(
    parsers.parse(
        'Ada sends together: the book "{book}" written as JSON-LD, naming its chapter, at its version'
    )
)
def _book_as_ld(world: World, book: str) -> None:
    iri = world.iris[book]
    held = world.get(iri, "books")
    part = held.json()["chapters"][0]["id"]
    body = world.ld(
        {
            **DUNE_BODY,
            "type": "Book",
            "id": iri,
            "chapters": [{"id": part, "type": "Chapter", "number": 1}],
        }
    )
    world.send(
        world.operation(
            PUT,
            "books",
            body,
            id=iri.rsplit("/", 1)[1],
            if_match=held.headers["etag"],
            content_type=JSON_LD,
        )
    )
    world.iris["part"] = part


@when(
    parsers.parse(
        'Ada sends together a new book written as JSON-LD, with ISBN "{isbn}" by "{author}" and no label'
    )
)
def _derived_book(world: World, isbn: str, author: str) -> None:
    body = {
        "type": "Book",
        "description": "A planet.",
        "isbn": isbn,
        "written_by": world.iris[author],
    }
    world.send(world.operation(POST, "books", world.ld(body), content_type=JSON_LD))


@when(
    "Ada sends together two new authors, the second written as JSON-LD with a context fetched from elsewhere"
)
def _remote_context(world: World) -> None:
    remote = {"@context": "https://elsewhere.example/context.jsonld", **new_author(world)}
    world.send(
        world.operation(POST, "authors", AUTHOR_BODY),
        world.operation(POST, "authors", remote, content_type=JSON_LD),
    )


@when("Ada sends together a new author whose format is Turtle")
def _turtle(world: World) -> None:
    operation = {"method": "POST", "rp_path": "authors", "body": AUTHOR_BODY}
    text = json.dumps({"operations": [{**operation, "content_type": "text/turtle"}]})
    world.answer = world.run(world.post(text))


# -- Then --


@then("both changes are stored")
def _both(world: World) -> None:
    assert world.answer.status_code == 200, world.answer.text
    assert len(world.results) == 2, "one result per change"
    assert world.get(world.iris["a"], "shelves").json()["has_part"] == [world.iris["Dune"]], (
        "the shelf holds the book"
    )


@then("the change is stored")
def _one(world: World) -> None:
    assert world.answer.status_code == 200, world.answer.text
    assert len(world.results) == 1, "one result"


@then(parsers.parse('the book "{book}" still holds that chapter'))
def _chapter(world: World, book: str) -> None:
    chapters = world.get(world.iris[book], "books").json()["chapters"]
    assert chapters[0]["id"] == world.iris["part"], "the chapter keeps its IRI"


@then("the author holds what the same author sent alone as JSON-LD would hold")
def _author_alone(world: World) -> None:
    alone = world.run(
        world.http.post(
            f"{world.scene.tenant}/authors",
            content=json.dumps(world.ld(new_author(world))),
            headers=world.scene.headers("ada", **{"Content-Type": JSON_LD}),
        )
    )
    assert alone.status_code == 201, alone.text
    batched, single = world.results[0].iri, alone.json()["id"]
    stored = world.run(world.shelves.stored(batched, single))
    assert isomorphic(shape_of(stored[batched], batched), shape_of(stored[single], single)), (
        "the author is stored as its own route stores the same JSON-LD"
    )


@then(parsers.parse('the book is stored with the label "{label}"'))
def _label(world: World, label: str) -> None:
    assert world.answer.status_code == 200, world.answer.text
    stored = world.get(world.results[0].iri, "books")
    assert stored.json()["label"] == label, "stored with the derived label"


@then(parsers.parse("the answer is an invalid body for change {index}"))
def _invalid_for(world: World, index: str) -> None:
    assert_problem(world.answer, 422, "invalid-body")
    assert world.answer.headers.get(INDEX) == index, f"the Operation-Index: {world.answer.headers}"


@then("the answer is an invalid body, for no change in particular")
def _invalid_for_none(world: World) -> None:
    assert_problem(world.answer, 422, "invalid-body")
    assert INDEX not in world.answer.headers, "no Operation-Index"


@then("no new author is stored")
def _no_author(world: World) -> None:
    assert world.authors() == 0, "no author was stored"
