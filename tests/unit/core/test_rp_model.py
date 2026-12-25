"""RpModel is the strict base of every metamodel class and of every consumer's generated class."""

import json
import warnings
from importlib import import_module
from pathlib import Path
from typing import ClassVar

import pytest
from pydantic import ConfigDict, ValidationError

from rdf_persistence import IdKind, IdSpec, Principal, RpModel, TenantAccess
from rdf_persistence.api import Problem
from tests.fixtures.library.domain.generated.books import Book, Chapter, MarginNote, Note
from tests.unit.builders import ALICE, tenant_access

pytestmark = pytest.mark.spec("rp-generation", confidence="medium")

# The generated domain modules of the five domain packages, one per theme (domain-model-per-theme DEC-1).
DOMAIN_MODULES = (
    "rdf_persistence.core.domain.generated.rp_core",
    "rdf_persistence.core.domain.generated.rp_annotations",
    "rdf_persistence.access.domain.generated.rp_access",
    "rdf_persistence.access.domain.generated.rp_tenancy",
    "rdf_persistence.provenance.domain.generated.rp_provenance",
    "rdf_persistence.files.domain.generated.rp_files",
    "rdf_persistence.reference_collections.domain.generated.rp_collections",
    "rdf_persistence.discussion.domain.generated.rp_discussion",
    "rdf_persistence.workflow.domain.generated.rp_workflow",
)


def _defined_in(module: str) -> list[type]:
    """The classes the module defines itself, not the ones it imports from a module below."""
    return [
        value
        for value in vars(import_module(module)).values()
        if isinstance(value, type) and issubclass(value, RpModel) and value.__module__ == module
    ]


METAMODEL_CLASSES = sorted(
    (cls for module in DOMAIN_MODULES for cls in _defined_in(module) if cls is not RpModel),
    key=lambda cls: cls.__name__,
)


class Plain(RpModel):
    """A consumer-style model: it declares one field and nothing else."""

    name: str


def test_every_generated_class_inherits_rp_model() -> None:
    assert METAMODEL_CLASSES, "no metamodel class was generated"
    for cls in METAMODEL_CLASSES:
        assert issubclass(cls, RpModel), f"{cls.__name__} does not inherit RpModel"


@pytest.mark.parametrize("cls", METAMODEL_CLASSES, ids=lambda cls: cls.__name__)
def test_metamodel_class_refuses_extra_fields_by_config(cls: type[RpModel]) -> None:
    assert cls.model_config.get("extra") == "forbid", f"{cls.__name__} allows extra fields"
    assert cls.model_config.get("validate_assignment") is True, (
        f"{cls.__name__} skips validation on assignment"
    )


def test_unknown_field_is_refused() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Plain(name="x", surprise=1)  # type: ignore[call-arg]


def test_invalid_assignment_is_refused() -> None:
    model = Plain(name="x")
    with pytest.raises(ValidationError):
        model.name = 3  # type: ignore[assignment]


def test_refused_assignment_leaves_the_value_unchanged() -> None:
    model = Plain(name="x")
    with pytest.raises(ValidationError):
        model.name = 3  # type: ignore[assignment]
    assert model.name == "x", "a refused assignment must not change the model"


@pytest.mark.spec("rp-metamodel", confidence="medium")
def test_metamodel_class_refuses_an_unknown_field() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Principal(id=ALICE, nickname="al")  # type: ignore[call-arg]


@pytest.mark.spec("rp-metamodel", confidence="medium")
def test_metamodel_class_refuses_an_invalid_assignment() -> None:
    access = tenant_access()
    with pytest.raises(ValidationError):
        access.state = "archived"  # type: ignore[assignment]


@pytest.mark.spec("rp-metamodel", confidence="medium")
def test_missing_required_field_is_refused() -> None:
    with pytest.raises(ValidationError, match="database_name"):
        TenantAccess(id=ALICE, label="Acme", state="active")  # type: ignore[call-arg]


def test_replaced_returns_a_new_model_and_leaves_the_old_one_alone() -> None:  # TC-27
    old = Principal(id=ALICE)
    new = old.replaced(id="https://example.org/people/carol")
    assert isinstance(new, Principal), "the same class"
    assert new.id == "https://example.org/people/carol", "the new value"
    assert old.id == ALICE, "the old model is unchanged"


def test_replaced_keeps_the_fields_that_were_set_and_not_those_that_were_not() -> None:
    plain = Plain(name="x")
    assert plain.replaced().model_fields_set == plain.model_fields_set, "nothing added"


def test_replaced_refuses_a_misspelt_field() -> None:  # TC-28
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Principal(id=ALICE).replaced(idd="https://example.org/people/carol")


def test_replaced_validates_its_values() -> None:  # TC-29
    spec = IdSpec(kind=IdKind.UUID4)
    with pytest.raises(ValidationError):
        spec.replaced(length="x")


class Sub(Plain):
    """A subclass of ``Plain``: its name is not ``Plain``'s."""


READ_BODY = json.loads((Path(__file__).parent / "read_body_book.json").read_text())


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged")
@pytest.mark.parametrize(
    ("cls", "type_name", "refused"),
    [
        pytest.param(Plain, "Plain", False, id="its-own-name"),
        pytest.param(Plain, "Other", True, id="another-class"),
        pytest.param(Plain, "Sub", True, id="a-subclass"),
        pytest.param(Sub, "Plain", True, id="a-parent-class"),
    ],
)
def test_a_class_takes_a_type_equal_to_its_own_name_only(
    cls: type[Plain], type_name: str, refused: bool
) -> None:  # PD-2
    body = {"name": "x", "type": type_name}
    if refused:
        with pytest.raises(
            ValidationError, match=f"a {cls.__name__} cannot be typed '{type_name}'"
        ):
            cls.model_validate(body)
    else:
        model = cls.model_validate(body)
        assert "type" not in model.model_dump(), "the model keeps no type"
        assert model.name == "x", "the other fields are read"


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged")
def test_a_class_with_a_type_field_keeps_it() -> None:
    problem = Problem.model_validate({"type": "https://example.org/p", "title": "t", "status": 400})
    assert problem.type == "https://example.org/p", "the field holds the value, whatever it is"


class _OutsideAnswer(RpModel):
    model_config = ConfigDict(extra="allow")

    key: str


@pytest.mark.spec(
    "rp-service-api", "A read body goes back unchanged", confidence="medium", part=True
)
def test_a_class_that_allows_extra_fields_keeps_a_foreign_type() -> None:
    answer = _OutsideAnswer.model_validate({"type": "serviceaccount", "key": "pem"})
    assert answer.model_extra == {"type": "serviceaccount"}, "an outside answer's type is its own"


class _Marked(RpModel):
    __rp_member__: ClassVar[bool] = True

    name: str | None = None


class _MarkedWithType(_Marked):
    type: str = "own"


class _MarkedAllowingExtra(_Marked):
    model_config = ConfigDict(extra="allow")


class _MarkedHolder(RpModel):
    part: _Marked | None = None
    parts: list[_Marked] = []


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a dump validates back as the same member",
)
@pytest.mark.parametrize(
    ("model", "dumped"),
    [
        pytest.param(_Marked(name="x"), {"name": "x", "type": "_Marked"}, id="a-marked-class"),
        pytest.param(_Marked(), {"name": None, "type": "_Marked"}, id="a-marked-class-unset"),
        pytest.param(Plain(name="x"), {"name": "x"}, id="an-unmarked-class"),
        pytest.param(_MarkedWithType(), {"name": None, "type": "own"}, id="a-type-field-kept"),
        pytest.param(
            _MarkedAllowingExtra(type="foreign"),
            {"name": None, "type": "foreign"},
            id="extra-fields-allowed-kept",
        ),
    ],
)
def test_only_a_marked_class_dumps_its_type(model: RpModel, dumped: dict) -> None:  # D-13
    assert model.model_dump() == dumped, "the dump"
    assert json.loads(model.model_dump_json()) == dumped, "the JSON dump is the same"


@pytest.mark.spec("rp-generation", "A slot over a class family is typed as its concrete classes")
def test_an_unmarked_class_keeps_its_serialization_schema() -> None:  # DD-7
    schema = Plain.model_json_schema(mode="serialization")
    assert schema["type"] == "object", "the object schema, not the empty one"
    assert set(schema["properties"]) == {"name"}, "its fields, and no type"


@pytest.mark.spec("rp-generation", "A slot over a class family is typed as its concrete classes")
def test_a_marked_class_serialization_schema_lists_its_fields_and_its_type() -> None:  # DD-7
    schema = _Marked.model_json_schema(mode="serialization")
    assert schema["type"] == "object", "the object schema, not the empty one"
    assert set(schema["properties"]) == {"name", "type"}, "its fields and the type it dumps"
    assert schema["properties"]["type"]["type"] == "string", "the type is a string"
    assert "type" not in schema.get("required", []), "the type is optional"
    assert "type" not in _Marked.model_json_schema(mode="validation")["properties"], (
        "the input schema is unchanged"
    )


@pytest.mark.spec("rp-generation", "A slot over a class family is typed as its concrete classes")
def test_a_class_with_a_type_field_keeps_its_own_type_in_the_schema() -> None:  # DD-7
    schema = _MarkedWithType.model_json_schema(mode="serialization")
    assert schema["properties"]["type"]["default"] == "own", "the field's own type is untouched"


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a dump validates back as the same member",
)
def test_a_marked_part_dumps_its_type_inside_its_holder_and_under_exclude_none() -> None:  # D-13
    holder = _MarkedHolder(part=_Marked(), parts=[_Marked(name="y")])
    assert holder.model_dump(exclude_none=True) == {
        "part": {"type": "_Marked"},
        "parts": [{"name": "y", "type": "_Marked"}],
    }, "a nested part is typed, the unset slot dropped"
    assert _MarkedHolder.model_validate(holder.model_dump(exclude_none=True)) == holder, (
        "and validates back"
    )


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a dump validates back as the same member",
)
def test_a_part_union_holding_a_base_and_its_subclass_dumps_without_a_warning() -> None:  # #786
    chapter = Chapter(
        id="https://example.org/c1",
        notes=[
            Note(id="https://example.org/n1", label="a"),
            MarginNote(id="https://example.org/n2", label="b"),
        ],
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        dumped = chapter.model_dump(mode="json", exclude_unset=True)
    assert [note["type"] for note in dumped["notes"]] == ["Note", "MarginNote"], (
        "each member keeps its class"
    )


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged", confidence="medium")
def test_a_part_type_is_checked_by_the_part_class() -> None:
    chapter = {"id": "https://example.org/c1", "type": "Book"}
    with pytest.raises(ValidationError, match="a Chapter cannot be typed 'Book'"):
        Book.model_validate({**READ_BODY, "chapters": [chapter]})


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged", confidence="medium")
def test_the_input_dict_still_holds_its_type() -> None:
    body = dict(READ_BODY)
    Book.model_validate(body)
    assert body["type"] == "Book", "the caller's dict is not changed"
    assert body["chapters"][0]["type"] == "Chapter", "nor are its parts"


@pytest.mark.spec(
    "rp-service-api",
    "A read body goes back unchanged",
    "the generated class takes a read body",
    part=True,
)
def test_a_read_body_validates_as_its_class() -> None:
    book = Book.model_validate(READ_BODY)
    assert isinstance(book, Book), "a Book"
    assert book.chapters is not None
    assert book.chapters[0].number == 1, "with its part"
    assert "type" not in book.model_dump(), "and no type"
