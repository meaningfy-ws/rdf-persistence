"""``LangString``: an rdflib ``Literal`` with a well-formed language tag (langstring-support PD-10)."""

from typing import Any

import pytest
from pydantic import BaseModel, ValidationError
from rdflib import XSD, Literal

from rdf_persistence.core.domain.lang_string import LangString

pytestmark = pytest.mark.spec(
    "rp-generation", "A slot can hold language-tagged strings", confidence="medium"
)


class Book(BaseModel):
    title: LangString | None = None
    titles: list[LangString] = []


def _value_object(value: Any, language: Any) -> dict[str, Any]:
    return {"@value": value, "@language": language}


ACCEPTED = [
    pytest.param(Literal("Dune", lang="en"), Literal("Dune", lang="en"), id="tagged literal"),
    pytest.param(_value_object("Dune", "en"), Literal("Dune", lang="en"), id="value object"),
    pytest.param(
        _value_object("Dune", "pt-BR"), Literal("Dune", lang="pt-BR"), id="value object, region"
    ),
    pytest.param(Literal("Dune", lang="x"), Literal("Dune", lang="x"), id="one letter tag"),
]

REFUSED = [
    pytest.param("Dune", id="bare string"),
    pytest.param(Literal("Dune"), id="untagged literal"),
    pytest.param(Literal("1", datatype=XSD.integer), id="typed literal"),
    pytest.param(_value_object("Dune", "not a tag!"), id="tag with a space and a bang"),
    pytest.param(_value_object("Dune", "en\n"), id="tag with a trailing newline"),
    pytest.param(Literal("Dune", lang="en\n"), id="literal tagged with a trailing newline"),
    pytest.param(_value_object("Dune", ""), id="empty tag"),
    pytest.param({**_value_object("Dune", "en"), "@type": "x"}, id="extra key"),
    pytest.param({"@value": "Dune"}, id="value object without a tag"),
    pytest.param(_value_object(3, "en"), id="value that is no string"),
    pytest.param(_value_object("Dune", 3), id="tag that is no string"),
    pytest.param(3, id="integer"),
]


@pytest.mark.spec(
    "rp-generation",
    "A slot can hold language-tagged strings",
    "a value object becomes a tagged literal",
    confidence="medium",
    part=True,
)
@pytest.mark.parametrize(("given", "expected"), ACCEPTED)
@pytest.mark.parametrize("shape", ["single", "list"])
def test_a_tagged_value_is_accepted_as_a_literal(given: Any, expected: Literal, shape: str) -> None:
    book = Book(title=given) if shape == "single" else Book(titles=[given])
    got = book.title if shape == "single" else book.titles[0]
    assert isinstance(got, Literal), "the field holds an rdflib Literal"
    assert got == expected, "value and tag are kept"
    assert got.language == expected.language, "the tag is kept as given"


@pytest.mark.spec(
    "rp-generation",
    "A slot can hold language-tagged strings",
    "an untagged value in a language-string field",
)
@pytest.mark.parametrize("given", REFUSED)
@pytest.mark.parametrize("shape", ["single", "list"])
def test_anything_else_is_refused_naming_the_field(given: Any, shape: str) -> None:
    field = "title" if shape == "single" else "titles"
    with pytest.raises(ValidationError) as caught:
        Book(**{field: given if shape == "single" else [given]})
    errors = caught.value.errors()
    assert errors[0]["loc"][0] == field, "the error names the field"
    assert "a language string needs a well-formed language tag" in str(caught.value), (
        "the message says what a language string needs"
    )


@pytest.mark.spec(
    "rp-generation",
    "A slot can hold language-tagged strings",
    "a value object becomes a tagged literal",
    confidence="medium",
    part=True,
)
def test_a_tag_is_kept_as_given() -> None:
    book = Book(titles=[_value_object("Dune", "FR")])
    assert book.titles[0].language == "FR", "no case change"


def test_the_python_dump_is_the_literal() -> None:
    literal = Literal("Dune", lang="en")
    dumped = Book(titles=[literal]).model_dump()["titles"][0]
    assert isinstance(dumped, Literal), "python mode gives the Literal"
    assert dumped == literal, "the same literal"


@pytest.mark.spec(
    "rp-generation",
    "A slot can hold language-tagged strings",
    "a value object becomes a tagged literal",
    part=True,
)
def test_the_json_dump_is_the_value_object() -> None:
    book = Book(title=Literal("Dune", lang="en"), titles=[Literal("Dune", lang="FR")])
    assert book.model_dump(mode="json") == {
        "title": {"@value": "Dune", "@language": "en"},
        "titles": [{"@value": "Dune", "@language": "FR"}],
    }, "JSON mode gives value objects, tags as given"
    assert Book.model_validate_json(book.model_dump_json()) == book, "the JSON text reads back"


@pytest.mark.parametrize("mode", ["validation", "serialization"])
def test_the_json_schema_is_the_value_object(mode: str) -> None:
    schema = Book.model_json_schema(mode=mode)  # type: ignore[arg-type]
    value_object = {
        "type": "object",
        "required": ["@value", "@language"],
        "additionalProperties": False,
        "properties": {"@value": {"type": "string"}, "@language": {"type": "string"}},
    }
    items = schema["properties"]["titles"]["items"]
    assert items == value_object, "a list item is the value object"
    single = schema["properties"]["title"]["anyOf"][0]
    assert single == value_object, "a single field is the value object"
