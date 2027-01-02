"""Steps of ``write_forms_generation.feature``: the generated write forms of a copy of the toy library (rp-generation).

Each scenario plants ``rp_derived`` in a copy of the toy library under ``tmp_path`` and generates it:
the components with a ``Run`` (as the generator's own tests do), the failures with the command line,
which prints the problems.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SH, SKOS

from rdf_persistence.core.services.artifacts import COMPONENTS_FILE, SHAPES_FILE
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.pipeline import Run
from rdf_persistence_generation.steps.order import COMPONENTS_STEP

from .toy_run import copy_toy, edit, generate

pytestmark = pytest.mark.spec(
    "rp-generation", "A class names the slots its writes derive", "a derived label"
)
SPEC_SCENARIOS = {
    "A derived-slot annotation that cannot hold fails generation": pytest.mark.spec(
        "rp-generation",
        "A class names the slots its writes derive",
        "a derived slot that is no slot of the class",
    ),
    "A derived slot on a service-written root that is no file class fails generation": (
        pytest.mark.spec(
            "rp-generation",
            "A class names the slots its writes derive",
            "on a service-written root",
        )
    ),
}

scenarios("write_forms_generation.feature")

BIBO = Namespace("http://purl.org/ontology/bibo/")
COMPONENT = "#/components/schemas/"
MODULE_OF = {"Book": ("books.yaml", "books"), "Scan": ("scans.yaml", "scans")}


@dataclass
class World:
    """What a scenario has seen so far."""

    folder: Path
    components: dict[str, Any] = field(default_factory=dict)
    refusal: str = ""


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path / "library")


def plant(world: World, cls: str, value: str) -> None:
    """Copy the toy library and put ``rp_derived: value`` after the path annotation of ``cls``."""
    copy_toy(world.folder)
    module, path = MODULE_OF[cls]
    marker = f"      rp_path: {path}\n"
    edit(world.folder / module, marker, f"{marker}      rp_derived: {value}\n")


@given("a library schema whose books derive their label")
def _books_derive(world: World) -> None:
    plant(world, "Book", "label")


@given(parsers.re(r'a library schema whose (?P<cls>\w+) carries rp_derived "(?P<value>[^"]*)"$'))
def _class_carries(world: World, cls: str, value: str) -> None:
    plant(world, cls, value)


@given('a library schema whose service-written Book carries rp_derived "label"')
def _service_written_book(world: World) -> None:
    plant(world, "Book", "label\n      rp_writes: service")


@when("the schema is generated")
def _generated(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    pyproject = world.folder / "pyproject.toml"
    code, error = generate(pyproject, capsys)  # the whole generation: the hard check comes first
    world.refusal = error if code else ""
    if code:
        return
    targets = tuple(read_targets(pyproject))
    staging = world.folder / "staging"
    root = world.folder / "library.yaml"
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
    shapes = Graph().parse(world.folder / "domain" / "generated" / SHAPES_FILE)
    (book_shape,) = shapes.subjects(SH.targetClass, BIBO.Book)
    label_shapes = [
        prop
        for prop in shapes.objects(book_shape, SH.property)
        if (prop, SH.path, SKOS.prefLabel) in shapes
    ]
    assert [shapes.value(prop, SH.minCount) for prop in label_shapes] == [Literal(1)], (
        "the SHACL shape of Book still requires its label"
    )


@then(parsers.re(r"generation fails with a problem naming (?P<cls>\w+)$"))
def _fails(world: World, cls: str) -> None:
    named = [line for line in world.refusal.splitlines() if f"{cls}: rp_derived" in line]
    assert named, f"generation fails with a problem naming {cls}: {world.refusal!r}"
