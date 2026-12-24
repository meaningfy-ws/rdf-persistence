"""Hostile ``fields`` of a comment, at the library: ``Collaboration.comment`` over the toy's ``ReviewComment`` (model-extension D-9).

Every row is an attack on the one untrusted input the extension adds; each is refused with
``InvalidBody`` and stores nothing, or is stored as a literal that reads back.
"""

import pytest
from rdflib import RDF, Namespace, URIRef

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.exceptions import InvalidBody
from tests.toy import ROLES, graph_of
from tests.unit.activity_helpers import stored_graph
from tests.unit.collaboration.collaboration_data import B1

pytestmark = pytest.mark.spec(
    "rp-discussion",
    "A declared extension of the comment adds the consumer's slots",
    "a toolkit field sent as an extension value",
)


SEVERITY = Namespace("https://example.org/ns/library#").severity


@pytest.fixture(scope="module")
def rules() -> AccessRules:
    return AccessRules(load_role_definitions(ROLES))


TOOLKIT_AND_ODD_KEYS = [
    "body_value",
    "id",
    "type",
    "has_target",
    "created",
    "creator",
    "motivated_by",
    "comment_audience",
    "comment_references",
    "replies_to",
    "anchor",
    "bodyValue",
    "@type",
    "@id",
    "oa:bodyValue",
    "http://www.w3.org/ns/oa#bodyValue",
    "model_config",
    "model_fields",
    "model_dump",
    "__class__",
    "__dict__",
    "__init__",
    "_private",
    "Severity",
    " severity",
    "severity ",
    "severity\n",
    "sev\u0435rity",  # a Cyrillic e
    "",
    "severity.x",
    "*",
]


@pytest.mark.parametrize("key", TOOLKIT_AND_ODD_KEYS)
async def test_a_key_the_extension_does_not_add_is_refused_naming_it(ada, books, key: str) -> None:
    with pytest.raises(InvalidBody, match="not a slot"):
        await ada.comment(B1, "x", fields={key: "major"})
    assert await ada.thread(B1) == [], "nothing is stored"


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("catastrophic", id="outside-the-enum"),
        pytest.param("MAJOR", id="case-variant"),
        pytest.param(" major", id="padded"),
        pytest.param("lib:major", id="curie"),
        pytest.param("https://example.org/ns/library#major", id="the-meaning-iri"),
        pytest.param("", id="empty"),
        pytest.param(1, id="number"),
        pytest.param(True, id="bool"),
        pytest.param(1.5, id="float"),
        pytest.param(["major"], id="list-for-scalar"),
        pytest.param(["major", "minor"], id="two-for-scalar"),
        pytest.param({"a": 1}, id="object"),
        pytest.param("major> . <urn:x> <urn:y> <urn:z", id="turtle-injection"),
        pytest.param('major" . ?s ?p ?o } DROP ALL #', id="sparql-injection"),
        pytest.param("major\n", id="newline"),
        pytest.param("x" * 100_000, id="huge"),
        pytest.param([[["major"]]], id="nested"),
    ],
)
async def test_a_value_outside_the_enum_is_refused_naming_the_place(
    ada, books, value: object
) -> None:
    with pytest.raises(InvalidBody, match=r"fields\.severity"):
        await ada.comment(B1, "x", fields={"severity": value})
    assert await ada.thread(B1) == [], "nothing is stored"


@pytest.mark.parametrize(
    "fields",
    [
        pytest.param([], id="empty-list"),
        pytest.param("", id="empty-string"),
        pytest.param(0, id="zero"),
        pytest.param(False, id="false"),
        pytest.param(["severity"], id="list-naming-a-slot"),
        pytest.param([["severity", "major"]], id="list-of-pairs"),
        pytest.param("severity", id="string"),
        pytest.param(5, id="number"),
        pytest.param(True, id="true"),
        pytest.param(3.5, id="float"),
    ],
)
async def test_fields_that_are_no_object_are_refused_as_a_bad_body(
    ada, books, fields: object
) -> None:
    """``fields`` is an object or nothing: anything else is ``InvalidBody``, never a crash or a silent pass."""
    with pytest.raises(InvalidBody):
        await ada.comment(B1, "x", fields=fields)  # type: ignore[arg-type]
    assert await ada.thread(B1) == [], "nothing is stored"


async def test_null_for_the_one_slot_is_stored_as_no_value(ada, store, books) -> None:
    iri = await ada.comment(B1, "x", fields={"severity": None})
    [read] = await ada.thread(B1)
    assert read.severity is None, "null is an empty slot"
    graph = await stored_graph(store, URIRef(graph_of(iri)))
    assert (URIRef(iri), SEVERITY, None) not in graph, "no triple for it"


@pytest.mark.parametrize(
    "text",
    [
        pytest.param('"""\n> . <urn:evil> <urn:p> <urn:o> .\n', id="turtle-long-quote"),
        pytest.param('x" . <urn:evil> <urn:p> "o', id="turtle-quote"),
        pytest.param("x\\", id="trailing-backslash"),
        pytest.param('x" } } ; INSERT DATA { <urn:evil> <urn:p> "o" } #', id="sparql-update"),
        pytest.param("line1\r\nline2\x00\x1b[31m\u2028", id="control-characters"),
        pytest.param("\U0001f600 \u0301", id="astral-and-combining"),
    ],
)
async def test_hostile_text_is_stored_as_one_literal_and_adds_no_triple(
    ada, store, books, text: str
) -> None:
    plain = await ada.comment(B1, "plain", fields={"severity": "major"})
    iri = await ada.comment(B1, text, fields={"severity": "minor"})
    graph = await stored_graph(store, URIRef(graph_of(iri)))
    baseline = await stored_graph(store, URIRef(graph_of(plain)))
    assert not any(
        isinstance(term, URIRef) and "evil" in term for triple in graph for term in triple
    ), "nothing injected"
    assert len(set(graph.subjects())) == len(set(baseline.subjects())), "no other subject"
    assert len(graph) == len(baseline), "as many triples as a plain comment has"
    assert (URIRef(iri), RDF.type, None) in graph
    posted = {c.id: c for c in await ada.thread(B1)}[iri]
    assert posted.body_value == text, "it reads back as sent"
