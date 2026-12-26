"""The merge of a partial plain body into the JSON-LD a caller sees (graphql-read-write D-8)."""

import json
from pathlib import Path
from typing import Any

import pytest
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import XSD, Graph, Literal, URIRef

from rdf_persistence.api.services.body_merge import merged
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import assert_isomorphic
from tests.measures import MEASURE, generate_measures
from tests.toy import BOOK, GENERATED, TENANT, TITLE, TOY_SCHEMA, book_json, encoded

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "An update changes only what it names", "only the title changes"
)


@pytest.fixture(scope="module")
def documents() -> Documents:
    return Documents(load_schema(TOY_SCHEMA), GENERATED)


@pytest.fixture(scope="module")
def book(documents: Documents) -> ClassDefinition:
    return documents.aggregates["books"]


async def _stored(documents: Documents, cls: ClassDefinition, iri: str, body: Any) -> Graph:
    graph, _ = await documents.parse(encoded(body), JSON, cls, iri, creating=True, tenant=TENANT)
    return graph


async def _visible(
    documents: Documents, cls: ClassDefinition, iri: str, stored: Graph
) -> dict[str, Any]:
    return json.loads(await documents.render(stored, graph_iri(iri), cls, JSON_LD))


@pytest.fixture
async def stored(documents: Documents, book: ClassDefinition) -> Graph:
    body = {**book_json(), "titles": [{"@value": "Dune", "@language": "en"}]}
    return await _stored(documents, book, BOOK, body)


@pytest.fixture
async def visible(documents: Documents, book: ClassDefinition, stored: Graph) -> dict[str, Any]:
    return await _visible(documents, book, BOOK, stored)


@pytest.mark.parametrize(
    ("patch", "key", "expected"),
    [
        pytest.param({"label": "Messiah"}, "label", "Messiah", id="a named key is set"),
        pytest.param({"description": None}, "description", None, id="a null key is dropped"),
        pytest.param({"authors": ["Frank"]}, "authors", ["Frank"], id="a list is replaced whole"),
        pytest.param({"chapters": []}, "chapters", [], id="a list of parts is emptied"),
    ],
)
async def test_a_named_key_is_merged(
    documents: Documents,
    book: ClassDefinition,
    visible: dict[str, Any],
    patch: dict[str, Any],
    key: str,
    expected: Any,
) -> None:
    result = merged(documents, visible, patch, book)

    assert result.get(key) == expected, "the named key holds what the patch says"


async def test_the_keys_not_named_stay_byte_for_byte(
    documents: Documents, book: ClassDefinition, visible: dict[str, Any]
) -> None:
    result = merged(documents, visible, {"label": "Messiah"}, book)

    assert json.dumps({**result, "label": visible["label"]}) == json.dumps(visible), (
        "only the named key differs"
    )


@pytest.mark.parametrize(
    "with_id", [pytest.param(True, id="with id"), pytest.param(False, id="without id")]
)
async def test_a_part_is_taken_as_named(
    documents: Documents, book: ClassDefinition, visible: dict[str, Any], with_id: bool
) -> None:
    part = {"number": 2}
    if with_id:
        part["id"] = visible["chapters"][0]["id"]

    result = merged(documents, visible, {"chapters": [part]}, book)

    assert [p.get("id") for p in result["chapters"]] == [part.get("id")], (
        "a part keeps the id it was given, or has none"
    )


async def test_the_merged_document_parses_to_the_edited_aggregate(
    documents: Documents, book: ClassDefinition, stored: Graph, visible: dict[str, Any]
) -> None:
    result = merged(documents, visible, {"label": "Messiah", "type": "Book"}, book)

    graph, _ = await documents.parse(
        encoded(result), JSON_LD, book, BOOK, creating=False, tenant=TENANT
    )

    [label] = stored.predicates(URIRef(BOOK), Literal("Dune"))
    expected = Graph() + stored
    expected.set((URIRef(BOOK), label, Literal("Messiah")))
    assert_isomorphic(graph, expected)  # the language tag of an unnamed title included
    assert (URIRef(BOOK), TITLE, Literal("Dune", lang="en")) in graph, "the tag is kept"


async def test_a_decimal_not_named_keeps_its_datatype(tmp_path: Path) -> None:
    schema, generated = generate_measures(tmp_path)
    documents = Documents(load_schema(schema), generated)
    cls = documents.aggregates["measures"]
    body = {"label": "m", "dec": "1.50", "flt": 1.5}
    stored = await _stored(documents, cls, MEASURE, body)
    result = merged(documents, await _visible(documents, cls, MEASURE, stored), {"flt": 2.5}, cls)

    graph, _ = await documents.parse(
        encoded(result), JSON_LD, cls, MEASURE, creating=False, tenant=TENANT
    )

    dec = URIRef("https://example.org/ns/measures#dec")
    assert graph.value(URIRef(MEASURE), dec) == Literal("1.50", datatype=XSD.decimal), (
        "the decimal keeps its datatype and digits"
    )


@pytest.mark.parametrize(
    ("patch", "accepted"),
    [
        pytest.param({"@id": BOOK}, True, id="the stored identifier"),
        pytest.param({"id": f"{BOOK}0"}, False, id="another one"),
        pytest.param({"id": None}, False, id="none"),
    ],
)
async def test_the_identifier_is_judged_by_the_parse(
    documents: Documents,
    book: ClassDefinition,
    visible: dict[str, Any],
    patch: dict[str, Any],
    accepted: bool,
) -> None:
    data = encoded(merged(documents, visible, patch, book))

    try:
        await documents.parse(data, JSON_LD, book, BOOK, creating=False, tenant=TENANT)
        parsed = True
    except InvalidBody:
        parsed = False

    assert parsed is accepted, "an identifier is no slot to edit or clear"


@pytest.mark.parametrize(
    ("class_path", "patch"),
    [
        pytest.param("books", {"nope": "x"}, id="an unknown key"),
        pytest.param("books", {"nope": None}, id="an unknown null key"),
        pytest.param(None, {"database_name": "x"}, id="an internal slot"),
        pytest.param(None, {"database_name": None}, id="a null internal slot"),
        pytest.param("books", {"type": "Shelf"}, id="a type outside the class"),
        pytest.param("books", {"type": None}, id="a null type"),
    ],
)
def test_a_patch_is_refused_as_rest_refuses_it(
    documents: Documents, class_path: str | None, patch: dict[str, Any]
) -> None:
    cls = documents.aggregates[class_path] if class_path else documents.tenant_root
    with pytest.raises(InvalidBody) as rest:
        documents.expand(patch, cls)

    with pytest.raises(InvalidBody) as ours:
        merged(documents, {}, patch, cls)

    assert str(ours.value) == str(rest.value), "the message is the one REST gives"
