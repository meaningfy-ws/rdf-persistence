"""Steps of ``write_bodies.feature``: the contract of a write asks only what the client sends (rp-service-api).

The scenarios read the OpenAPI document of the toy service; the one that starts a service on a schema
whose books derive their label copies the toy library's schemas to ``tmp_path`` (as
``tests/unit/api/test_write_forms.py`` does). The generated forms are proven in
``tests/generator/feature/write_forms_generation.feature``.
"""

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, scenarios, then, when

from rdf_persistence.core.domain.media import JSON
from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A create or replace body asks only what the client sends",
    "a class without derived slots",
)
SPEC_SCENARIOS = {
    "A family's bodies are any of its write forms": pytest.mark.spec(
        "rp-service-api",
        "A create or replace body asks only what the client sends",
        "a family's bodies",
    ),
    "A derived label with nothing to derive it stops the start": pytest.mark.spec(
        "rp-service-api",
        "A create or replace body asks only what the client sends",
        "a derived slot with no transformer",
    ),
}

scenarios("write_bodies.feature")

COMPONENT = "#/components/schemas/"
TENANT = "/libraries/{t}"


@dataclass
class World:
    """What a scenario has seen so far."""

    document: dict[str, Any] = field(default_factory=dict)
    schema: Path | None = None
    refusal: str = ""


@pytest.fixture
def world() -> World:
    return World()


def schemas_of(world: World) -> dict[str, Any]:
    return world.document["components"]["schemas"]


def body_schema(world: World, path: str, method: str) -> dict:
    return world.document["paths"][path][method]["requestBody"]["content"][JSON]["schema"]


def answer_schema(world: World, path: str, method: str, status: str) -> dict:
    return world.document["paths"][path][method]["responses"][status]["content"][JSON]["schema"]


def ref(name: str) -> dict:
    return {"$ref": f"{COMPONENT}{name}"}


def any_of(*names: str) -> dict:
    return {"anyOf": [ref(name) for name in names]}


@when("a client reads the contract of the library service")
def _reads_contract(world: World) -> None:
    world.document = ToyService().app.openapi()


@then("the create and replace bodies of books are the book's write form")
def _book_bodies(world: World) -> None:
    for method, path in (("post", f"{TENANT}/books"), ("put", f"{TENANT}/books/{{aggregate_id}}")):
        assert body_schema(world, path, method) == ref("BookWrite"), f"the {method} body"


@then("the write form requires the label and not the identifier")
def _form_requires(world: World) -> None:
    assert schemas_of(world)["BookWrite"]["required"] == ["label"], "the label alone is required"


@then("a chapter in it is the chapter's write form, which does not require the identifier")
def _chapter_form(world: World) -> None:
    schemas = schemas_of(world)
    assert schemas["BookWrite"]["properties"]["chapters"]["items"] == ref("ChapterWrite"), (
        "a chapter is its write form"
    )
    assert "id" not in schemas["ChapterWrite"].get("required", []), "its identifier is not asked"


@then("a read of a book still answers a book with its identifier and label required")
def _read_answers_book(world: World) -> None:
    member = f"{TENANT}/books/{{aggregate_id}}"
    assert answer_schema(world, member, "get", "200") == ref("Book"), "a read answers the class"
    assert schemas_of(world)["Book"]["required"] == ["id", "label"], "both are required"


@then(
    "the create and replace bodies of magazines are any of the magazine's and the special issue's write forms"
)
def _magazine_bodies(world: World) -> None:
    for method, path in (
        ("post", f"{TENANT}/magazines"),
        ("put", f"{TENANT}/magazines/{{aggregate_id}}"),
    ):
        assert body_schema(world, path, method) == any_of("MagazineWrite", "SpecialIssueWrite"), (
            f"the {method} body is any of the write forms"
        )


@then("their answers are any of the magazine and the special issue")
def _magazine_answers(world: World) -> None:
    magazines, member = f"{TENANT}/magazines", f"{TENANT}/magazines/{{aggregate_id}}"
    for path, method, status in ((magazines, "post", "201"), (member, "put", "200")):
        assert answer_schema(world, path, method, status) == any_of("Magazine", "SpecialIssue"), (
            f"the {method} answer is any of the family"
        )


@given("a library schema whose books derive their label")
def _books_derive(world: World, tmp_path: Path) -> None:
    project = tmp_path / "library"  # a copy: the fixture is never edited
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = project / "books.yaml"
    text = books.read_text(encoding="utf-8")
    marker = "      rp_path: books\n"
    assert marker in text, "the copy names the books' path"
    books.write_text(
        text.replace(marker, marker + "      rp_derived: label\n", 1), encoding="utf-8"
    )
    world.schema = project / TOY_SCHEMA.name


@when("the service starts with no write transformer for books")
def _starts(world: World) -> None:
    assert world.schema is not None, "a schema copy is given"
    try:
        ToyService(schema=world.schema, write_transformers={})
    except ValueError as error:
        world.refusal = str(error)


@then("it refuses to start, naming Book and label")
def _refuses(world: World) -> None:
    assert "Book" in world.refusal, "the refusal names the class"
    assert "label" in world.refusal, "the refusal names the slot"
