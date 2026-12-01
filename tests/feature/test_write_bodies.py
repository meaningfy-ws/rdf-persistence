"""Steps of ``write_bodies.feature``: the contract of a write asks only what the client sends (rp-service-api, rp-generation).

The served scenarios read the OpenAPI document of the toy service. The generation scenarios plant
``rp_derived`` in a copy of the toy library under ``tmp_path`` and generate it: the components with a
``Run`` (as the generator's own tests do), the failures with the command line, which prints the problems.
"""

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.core.domain.media import JSON
from rdf_persistence.core.services.artifacts import COMPONENTS_FILE
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.cli import main
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.pipeline import Run
from rdf_persistence_generation.steps import COMPONENTS_STEP
from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService

scenarios("write_bodies.feature")

COMPONENT = "#/components/schemas/"
TENANT = "/libraries/{t}"
MODULE_OF = {"Book": ("books.yaml", "books"), "Scan": ("scans.yaml", "scans")}


@dataclass
class World:
    """What a scenario has seen so far."""

    document: dict[str, Any] = field(default_factory=dict)
    folder: Path | None = None
    components: dict[str, Any] = field(default_factory=dict)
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


# --- the served contract -----------------------------------------------------------------------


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


# --- the generated forms -----------------------------------------------------------------------


def plant(folder: Path, cls: str, value: str) -> None:
    """Put ``rp_derived: value`` after the path annotation of ``cls`` in its module of the copy."""
    module, path = MODULE_OF[cls]
    marker = f"      rp_path: {path}\n"
    file = folder / module
    text = file.read_text(encoding="utf-8")
    assert marker in text, (
        f"{module} names the path of {cls}: the planted annotation plants nothing"
    )
    file.write_text(
        text.replace(marker, f"{marker}      rp_derived: {value}\n", 1), encoding="utf-8"
    )


def library_copy(tmp_path: Path) -> Path:
    folder = tmp_path / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__")
    shutil.copytree(TOY_SCHEMA.parent, folder, ignore=ignored)
    return folder


@given("a library schema whose books derive their label")
def _books_derive(world: World, tmp_path: Path) -> None:
    world.folder = library_copy(tmp_path)
    plant(world.folder, "Book", "label")


@given(
    parsers.re(r'a library schema whose (?P<cls>\w+) carries rp_derived "(?P<value>[^"]*)"$'),
)
def _class_carries(world: World, tmp_path: Path, cls: str, value: str) -> None:
    world.folder = library_copy(tmp_path)
    plant(world.folder, cls, value)


@when("the schema is generated")
def _generated(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    assert world.folder is not None, "a schema copy is given"
    pyproject = world.folder / "pyproject.toml"
    capsys.readouterr()
    code = main(["--project", str(pyproject)])  # the whole generation: the hard check comes first
    world.refusal = capsys.readouterr().err if code else ""
    if code:
        return
    targets = tuple(read_targets(pyproject))
    staging = world.folder / "staging"
    root = world.folder / TOY_SCHEMA.name
    COMPONENTS_STEP.run(Run(targets[0], world.folder, staging, load_schema(root), targets=targets))
    text = (staging / str(targets[0].python) / COMPONENTS_FILE).read_text(encoding="utf-8")
    world.components = json.loads(text)["schemas"]


def validates(world: World, body: dict, name: str) -> bool:
    document = {"components": {"schemas": world.components}, "$ref": f"{COMPONENT}{name}"}
    try:
        jsonschema.validate(body, document)
    except jsonschema.ValidationError:
        return False
    return True


@then("the book's write form requires neither the identifier nor the label")
def _form_requires_nothing(world: World) -> None:
    assert world.components, f"the generation succeeded: {world.refusal}"
    assert "required" not in world.components["BookWrite"], "no required slot is left"


@then("a book body with neither is valid against the book's write form")
def _body_is_valid(world: World) -> None:
    assert validates(world, {"isbn": "978-0-306-40615-7"}, "BookWrite"), "the body is accepted"


@then("the book itself still requires both")
def _book_requires_both(world: World) -> None:
    assert world.components["Book"]["required"] == ["id", "label"], "a read carries both"
    assert not validates(world, {"isbn": "978-0-306-40615-7"}, "Book"), "the class refuses the body"


@when("the service starts with no write transformer for books")
def _starts(world: World) -> None:
    assert world.folder is not None, "a schema copy is given"
    try:
        ToyService(schema=world.folder / TOY_SCHEMA.name, write_transformers={})
    except ValueError as error:
        world.refusal = str(error)


@then("it refuses to start, naming Book and label")
def _refuses(world: World) -> None:
    assert "Book" in world.refusal, "the refusal names the class"
    assert "label" in world.refusal, "the refusal names the slot"


@then(parsers.re(r"generation fails with a problem naming (?P<cls>\w+)$"))
def _fails(world: World, cls: str) -> None:
    named = [line for line in world.refusal.splitlines() if f"{cls}: " in line]
    assert named, f"generation fails with a problem naming {cls}: {world.refusal!r}"
