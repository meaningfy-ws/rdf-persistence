"""The class a part in a write body is (class-hierarchy-parts D-5): three checks, in order, before any IRI is minted."""

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import BOOK, GENERATED, TENANT, TOY_SCHEMA, encoded

pytestmark = pytest.mark.spec("rp-service-api", "A plain JSON part is typed by the class it names")

VIEW = load_schema(TOY_SCHEMA)
ABSTRACT = "a Format is abstract: name one of DigitalFormat, PrintFormat"
OUTSIDE = "a Format cannot be typed"


def _iri(name: str) -> str:
    return str(VIEW.get_uri(name, expand=True))


@pytest.fixture(scope="module")
def documents() -> Documents:
    return Documents(VIEW, GENERATED)


async def _parse(documents: Documents, part: dict, media_type: str):
    body = {"label": "Dune", "description": "A planet.", "formats": [part]}
    if media_type == JSON_LD:  # a JSON-LD body types every node itself
        body = {"@context": documents.context, "type": "Book", **body}
    return await documents.parse(
        encoded(body),
        media_type,
        documents.aggregates["books"],
        BOOK,
        creating=True,
        tenant=TENANT,
    )


# Each rule has its refusals and its acceptance in one table: plain JSON and JSON-LD alike (D-5).
@pytest.mark.spec(
    "rp-service-api",
    "A plain JSON part is typed by the class it names",
    "a part without a type over an abstract range",
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD])
@pytest.mark.parametrize(
    ("part", "message"),
    [
        pytest.param({"pages": 300}, ABSTRACT, id="3-no-type-over-an-abstract-range"),
        pytest.param({}, ABSTRACT, id="3-an-empty-part"),
        pytest.param({"type": "Format"}, ABSTRACT, id="3-the-abstract-range-named"),
        pytest.param({"type": ["Format"]}, ABSTRACT, id="3-a-list-naming-only-the-range"),
        pytest.param({"type": "Note"}, OUTSIDE, id="1-outside-the-family"),
        pytest.param({"type": ["Format", "Note"]}, OUTSIDE, id="1-before-the-abstract-check"),
        pytest.param({"type": ["PrintFormat", "Note"]}, OUTSIDE, id="1-before-the-most-specific"),
    ],
)
async def test_a_part_is_refused_by_the_first_check_it_fails(
    documents: Documents, media_type: str, part: dict, message: str
) -> None:
    with pytest.raises(InvalidBody, match=message):
        await _parse(documents, part, media_type)


@pytest.mark.spec(
    "rp-service-api", "A plain JSON part is typed by the class it names", "a typed part"
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD])
@pytest.mark.parametrize(
    ("part", "expected"),
    [
        pytest.param({"type": "PrintFormat"}, "PrintFormat", id="a-name"),
        pytest.param({"type": ["Format", "PrintFormat"]}, "PrintFormat", id="2-the-most-specific"),
        pytest.param({"type": ["DigitalFormat", "Format"]}, "DigitalFormat", id="2-in-any-order"),
    ],
)
async def test_a_part_is_the_most_specific_class_it_names(
    documents: Documents, media_type: str, part: dict, expected: str
) -> None:
    graph, _ = await _parse(documents, part, media_type)
    kinds = set(graph.objects(None, RDF.type)) & {
        URIRef(_iri(n)) for n in ("Format", "PrintFormat", "DigitalFormat")
    }
    assert kinds == {URIRef(_iri(expected))}, "the part is stored as that class alone (DD-8)"


async def test_a_part_keys_are_checked_on_the_class_it_names(documents: Documents) -> None:
    with pytest.raises(InvalidBody, match="a DigitalFormat has no field 'pages'"):
        await _parse(documents, {"type": "DigitalFormat", "pages": 3}, JSON)
