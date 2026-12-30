"""Bodies and representations of an aggregate (PD-14, PD-12): JSON and JSON-LD in, shapes, JSON, JSON-LD and Turtle out."""

import json
import re
import shutil
import threading
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path

import pytest
from pyld import jsonld
from rdflib import RDF, SKOS, XSD, BNode, Dataset, Graph, Literal, URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import (
    InvalidBody,
    NotAcceptable,
    NotFound,
    PayloadTooLarge,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.media import (
    DATASET_REPRESENTATIONS,
    JSON,
    JSON_LD,
    N_TRIPLES,
    RDF_XML,
    REPRESENTATIONS,
    TURTLE,
)
from rdf_persistence.core.services.artifacts import CONTEXT_FILE, CONTEXT_KEY
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.jsonld import dataset_of
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import iri_types
from rdf_persistence.testkit import assert_isomorphic
from tests.measures import MEASURE, generate_measures
from tests.toy import (
    BIBO,
    BOOK,
    GENERATED,
    TENANT,
    TOY_SCHEMA,
    author_iri,
    book_iri,
    book_json,
    dune,
    encoded,
    toy_mapper,
)

pytestmark = pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request"
)

GRAPH = graph_iri(BOOK)
BOOK_TYPE = URIRef(f"{BIBO}Book")


def _flat_documents() -> Documents:
    """The toy library's parts beside their roots, minted under this tenant (PD-7)."""
    layout = "{base}{tenant_id}/{type}/{id}"
    settings = ServiceSettings(
        base="https://example.org/",
        prefix="acme",
        tenant_segment="libraries",
        creator_role="owner",
        roles_claim="roles",
        iri_policy=IriPolicy(
            tenant_template="{base}libraries/{tenant_id}",
            aggregate_template=layout,
            part_template=layout,
            loaded_graph_template=layout,
            tenant_id=IdSpec(kind=IdKind.RANDOM, length=8),
            object_id=IdSpec(kind=IdKind.RANDOM, length=13),
        ),
    )
    iris = Iris(settings, *iri_types(load_schema(TOY_SCHEMA)))
    return Documents(load_schema(TOY_SCHEMA), GENERATED, iris=iris)


@pytest.fixture(scope="module")
def default_documents() -> Documents:
    return Documents(load_schema(TOY_SCHEMA), GENERATED)


@pytest.fixture(scope="module")
def flat_documents() -> Documents:
    return _flat_documents()


@pytest.fixture(scope="module", params=["default_documents", "flat_documents"])
def each_policy_documents(request) -> Documents:
    """Under both IRI policies, parts nested under the root and beside it: for the tests that depend on the policy."""
    return request.getfixturevalue(request.param)


async def parse(default_documents: Documents, *args, **kwargs):
    """``Documents.parse`` in the toy tenant, which the flat policy needs to mint a part's IRI."""
    return await default_documents.parse(*args, tenant=TENANT, **kwargs)


def with_context(default_documents: Documents, body: dict) -> dict:
    return {"@context": default_documents.context, **body}


def assert_same_triples(left: Graph, right: Graph) -> None:
    assert_isomorphic(left, right)


@pytest.fixture
def stored() -> Graph:
    """The triples of a book as the session reads them, one new set of part IRIs per test."""
    return toy_mapper().to_graph(dune(BOOK))


def graph_of_json(default_documents: Documents, body: dict) -> Graph:
    nquads = jsonld.to_rdf(with_context(default_documents, body), {"format": "application/n-quads"})
    return Graph().parse(data=nquads, format="nt")


# --- what is served -------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
def test_the_aggregate_types_are_the_roots_with_a_path_in_the_tenant_database(
    default_documents,
) -> None:
    assert sorted(default_documents.aggregates) == [
        "audit-findings",
        "audit-results",
        "auditors",
        "audits",
        "authors",
        "book-collections",
        "books",
        "catalogue-files",
        "displays",
        "loans",
        "magazines",
        "pamphlets",
        "reviews",
        "scans",
        "shelves",
        "study-shelves",
        "terms",
    ], "the tenant root and the access record have no generic route"


@pytest.mark.spec(
    "rp-aggregate-store", "One named graph per aggregate, at a derived IRI", confidence="medium"
)
def test_the_tenant_root_is_the_class_in_the_meta_graph(default_documents) -> None:
    assert default_documents.tenant_root.name == "Library", "the toy's tenant root"


# --- reading a body ---------------------------------------------------------------------------


async def test_a_json_body_becomes_the_typed_triples_of_a_node_rooted_at_the_given_iri(
    default_documents, book_class
) -> None:
    graph, _ = await parse(
        default_documents, encoded(book_json()), JSON, book_class, BOOK, creating=True
    )
    assert (URIRef(BOOK), RDF.type, BOOK_TYPE) in graph, "the root is typed by the route's class"
    chapters = list(graph.subjects(RDF.type, URIRef(f"{BIBO}Chapter")))
    assert len(chapters) == 1, "an owned part is typed by the range of its slot"


async def minted_parts(default_documents: Documents, book_class) -> set[URIRef]:
    graph, _ = await parse(
        default_documents, encoded(book_json()), JSON, book_class, BOOK, creating=True
    )
    assert not any(isinstance(s, BNode) for s in graph.subjects()), "no blank node is left"
    return {s for s in graph.subjects() if s != URIRef(BOOK)}


@pytest.mark.spec("rp-iri-policy", "Without a policy, IRIs are today's")
async def test_a_part_without_an_iri_gets_one_under_its_root_by_the_default_policy(
    default_documents, book_class
) -> None:
    parts = await minted_parts(default_documents, book_class)
    assert parts, "parts were minted"
    assert all(str(p).startswith(f"{BOOK}/parts/") for p in parts), (
        "each minted part sits under its root"
    )


@pytest.mark.spec("rp-iri-policy", "Each kind of IRI follows its configured template")
async def test_a_part_without_an_iri_gets_one_beside_its_root_by_a_flat_policy(
    flat_documents, book_class
) -> None:
    parts = await minted_parts(flat_documents, book_class)
    assert parts, "parts were minted"
    assert all(str(p).startswith("https://example.org/") for p in parts), (
        "each minted part sits beside its root"
    )
    assert not any(str(p).startswith(f"{BOOK}/") for p in parts), (
        "no minted part sits under the root"
    )


async def test_a_json_ld_body_and_the_same_json_body_give_the_same_triples(
    default_documents, book_class
) -> None:
    given = {
        "id": BOOK,
        **book_json(),
        "chapters": [book_json()["chapters"][0] | {"id": f"{BOOK}/parts/c1"}],
    }
    given["chapters"][0]["notes"][0]["id"] = f"{BOOK}/parts/n1"
    as_json, _ = await parse(
        default_documents, encoded(given), JSON, book_class, BOOK, creating=False
    )
    typed = deepcopy(with_context(default_documents, given))
    typed["type"] = "Book"
    typed["chapters"][0]["type"] = "Chapter"
    typed["chapters"][0]["notes"][0]["type"] = "Note"
    as_ld, _ = await parse(
        default_documents, encoded(typed), JSON_LD, book_class, BOOK, creating=False
    )
    assert_same_triples(as_json, as_ld)


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
async def test_a_body_may_leave_out_the_id_on_a_replace(default_documents, book_class) -> None:
    graph, _ = await parse(
        default_documents, encoded(book_json()), JSON, book_class, BOOK, creating=False
    )
    assert (URIRef(BOOK), RDF.type, BOOK_TYPE) in graph, "the path names the root"


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
async def test_a_body_may_repeat_the_id_of_the_path_on_a_replace(
    default_documents, book_class
) -> None:
    graph, _ = await parse(
        default_documents,
        encoded({"id": BOOK, **book_json()}),
        JSON,
        book_class,
        BOOK,
        creating=False,
    )
    assert (URIRef(BOOK), RDF.type, BOOK_TYPE) in graph, "the same id is no change"


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
async def test_a_replace_with_another_id_is_refused(default_documents, book_class) -> None:
    with pytest.raises(InvalidBody, match="differs from the path"):
        await parse(
            default_documents,
            encoded({"id": book_iri(2), **book_json()}),
            JSON,
            book_class,
            BOOK,
            creating=False,
        )


@pytest.mark.spec("rp-service-api", "One generic router serves every aggregate type")
async def test_a_create_with_an_id_is_refused(default_documents, book_class) -> None:
    with pytest.raises(InvalidBody, match="assigns the IRI"):
        await parse(
            default_documents,
            encoded({"id": book_iri(2), **book_json()}),
            JSON,
            book_class,
            BOOK,
            creating=True,
        )


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
async def test_a_body_typed_as_another_class_is_refused(default_documents, book_class) -> None:
    body = {"@context": default_documents.context, "type": "Scan", **book_json()}
    with pytest.raises(InvalidBody, match="must be a"):
        await parse(default_documents, encoded(body), JSON_LD, book_class, BOOK, creating=True)


@pytest.mark.spec(
    "rp-iri-policy", "Only IRIs the policy would mint are accepted", confidence="medium"
)
async def test_a_body_that_describes_a_node_outside_the_aggregate_is_refused(
    each_policy_documents, book_class
) -> None:
    other = {"id": book_iri(9), "label": "Other", "description": "d", "type": "Book"}
    body = {
        "@context": each_policy_documents.context,
        "@graph": [{"type": "Book", **book_json()}, other],
    }
    with pytest.raises(InvalidBody):
        await parse(each_policy_documents, encoded(body), JSON_LD, book_class, BOOK, creating=True)


OUTSIDE = f"{TENANT}/books/elsewhere"
OUTSIDE_BODY = book_json() | {"chapters": [{"id": OUTSIDE, "number": 1}]}


@pytest.mark.spec("rp-iri-policy", "Only IRIs the policy would mint are accepted")
async def test_a_part_outside_the_aggregate_is_refused_when_parts_are_nested(
    default_documents, book_class
) -> None:
    with pytest.raises(InvalidBody, match="inside the aggregate"):
        await parse(default_documents, encoded(OUTSIDE_BODY), JSON, book_class, BOOK, creating=True)


@pytest.mark.spec("rp-iri-policy", "Only IRIs the policy would mint are accepted")
async def test_a_part_outside_the_aggregate_is_reported_as_named_when_parts_are_flat(
    flat_documents, book_class
) -> None:
    """No IRI says where a flat part belongs, so the caller checks it against what the aggregate stores (PD-7)."""
    _, named = await parse(
        flat_documents, encoded(OUTSIDE_BODY), JSON, book_class, BOOK, creating=True
    )
    assert named == {URIRef(OUTSIDE)}, "the part outside the aggregate is reported as named"


@pytest.mark.spec(
    "rp-aggregate-store", "One named graph per aggregate, at a derived IRI", confidence="medium"
)
async def test_a_part_cannot_take_the_iri_of_its_aggregates_graph(
    default_documents, book_class
) -> None:
    """The graph IRI carries the version and the creator, so a part there would be bookkeeping (PD-12d)."""
    body = book_json() | {"chapters": [{"id": str(GRAPH), "number": 1}]}
    with pytest.raises(InvalidBody, match="graph"):
        await parse(default_documents, encoded(body), JSON, book_class, BOOK, creating=False)


@pytest.mark.spec("rp-service-api", confidence="medium")
async def test_a_remote_context_is_not_fetched(default_documents, book_class) -> None:
    body = {"@context": "http://127.0.0.1:9/ctx.jsonld", "type": "Book", "label": "x"}
    with pytest.raises(InvalidBody, match="inline"):
        await parse(default_documents, encoded(body), JSON_LD, book_class, BOOK, creating=True)


# Classes: unparseable text ({not json; the empty text is the same), JSON that is no object
@pytest.mark.spec("rp-service-api", confidence="medium")
@pytest.mark.parametrize("data", [b"{not json", b"[1, 2]", b'"text"'])
async def test_a_body_that_is_not_a_json_object_is_refused(
    default_documents, book_class, data
) -> None:
    with pytest.raises(InvalidBody):
        await parse(default_documents, data, JSON, book_class, BOOK, creating=True)


@pytest.mark.spec("rp-service-api", confidence="medium")
async def test_the_bookkeeping_a_client_sends_is_dropped(default_documents, book_class) -> None:
    body = book_json() | {"created": "2001-01-01T00:00:00Z", "creator": "https://evil.example/u"}
    graph, _ = await parse(default_documents, encoded(body), JSON, book_class, BOOK, creating=True)
    forged = set(graph.predicates()) & v.BOOKKEEPING_PREDICATES
    assert not forged, f"only the session writes who created a graph and when: {sorted(forged)}"


# --- the shapes ---------------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
async def test_a_valid_body_passes_the_shapes(default_documents, book_class) -> None:
    graph, _ = await parse(
        default_documents, encoded(book_json()), JSON, book_class, BOOK, creating=True
    )
    await default_documents.validate(graph)


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
async def test_a_body_without_a_description_is_accepted(default_documents, book_class) -> None:
    body = {k: v for k, v in book_json().items() if k != "description"}
    graph, _ = await parse(default_documents, encoded(body), JSON, book_class, BOOK, creating=True)
    await default_documents.validate(graph)  # PD-1: a root's description is optional


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
async def test_an_unknown_field_is_refused(default_documents, book_class) -> None:
    with pytest.raises(InvalidBody, match="colour"):
        await parse(
            default_documents,
            encoded(book_json() | {"colour": "red"}),
            JSON,
            book_class,
            BOOK,
            creating=True,
        )


@pytest.mark.spec("rp-service-api", confidence="medium")
async def test_validating_leaves_the_cached_shapes_unchanged(default_documents, book_class) -> None:
    before = len(default_documents.shapes)
    graph, _ = await parse(
        default_documents, encoded(book_json()), JSON, book_class, BOOK, creating=True
    )
    await default_documents.validate(graph)
    assert len(default_documents.shapes) == before, "the shapes graph is shared by every request"


# --- the representations ----------------------------------------------------------------------


async def test_the_json_of_an_aggregate_nests_its_parts_and_has_no_context(
    default_documents, book_class, stored
) -> None:
    body = json.loads(await default_documents.render(stored, GRAPH, book_class, JSON))
    assert body["id"] == BOOK, "id holds the IRI"
    assert "@context" not in body, "the context comes by the Link header"
    assert sorted(c["number"] for c in body["chapters"]) == [1, 2], (
        "chapters are nested in the book"
    )
    assert body["chapters"][0]["notes"][0]["text"] == "a note", "and notes in their chapter"


async def test_the_json_ld_of_an_aggregate_carries_the_context(
    default_documents, book_class, stored
) -> None:
    body = json.loads(await default_documents.render(stored, GRAPH, book_class, JSON_LD))
    assert body["@context"] == default_documents.context, "a JSON-LD document is self-contained"


@pytest.mark.spec(
    "rp-service-api",
    "Plain JSON by default, RDF serialisations on request",
    "the same book three ways",
)
async def test_the_three_representations_describe_the_same_triples(
    default_documents, book_class, stored
) -> None:
    as_json = json.loads(await default_documents.render(stored, GRAPH, book_class, JSON))
    as_ld = json.loads(await default_documents.render(stored, GRAPH, book_class, JSON_LD))
    as_turtle = Graph().parse(
        data=await default_documents.render(stored, GRAPH, book_class, TURTLE), format="turtle"
    )
    assert_same_triples(graph_of_json(default_documents, as_json), stored)
    assert_same_triples(
        graph_of_json(default_documents, {k: v for k, v in as_ld.items() if k != "@context"}),
        stored,
    )
    assert_same_triples(as_turtle, stored)


async def test_what_the_service_returns_it_accepts_back(
    each_policy_documents, book_class, stored
) -> None:
    returned = json.loads(await each_policy_documents.render(stored, GRAPH, book_class, JSON))
    graph, _ = await parse(
        each_policy_documents, encoded(returned), JSON, book_class, BOOK, creating=False
    )
    assert_same_triples(graph, stored)
    await each_policy_documents.validate(graph)


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
async def test_the_bookkeeping_of_the_stored_graph_is_not_shown(
    default_documents, book_class, stored
) -> None:
    stored.add((GRAPH, URIRef("https://meaningfy.ws/ns/rdf-persistence#version"), URIRef("urn:v")))
    body = await default_documents.render(stored, GRAPH, book_class, TURTLE)
    assert "graph" not in body, "the version token is the ETag, not content"
    assert "urn:v" not in body, "the version token is the ETag, not content"


RDF_REPRESENTATIONS = [m for m in REPRESENTATIONS if m not in (JSON, JSON_LD)]


def parsed(body: str, media_type: str) -> Dataset:
    """``body`` read back by rdflib under its media type, as a dataset so a quad keeps its graph."""
    dataset = Dataset()
    dataset.parse(data=body, format=media_type)
    return dataset


@pytest.mark.parametrize("shown_as", [JSON, JSON_LD, "a summary"])
async def test_a_stored_literal_that_does_not_parse_is_invalid_stored_data(
    default_documents, book_class, stored, shown_as
) -> None:
    [(root, slot)] = stored.subject_predicates(Literal(dune(BOOK).description))
    stored.set((root, slot, Literal("stored-tenant-text", datatype=RDF.JSON)))
    with pytest.raises(StoredDataInvalid) as refused:
        if shown_as == "a summary":
            await default_documents.summaries([(root, stored)], book_class)
        else:
            await default_documents.render(stored, GRAPH, book_class, shown_as)
    assert "stored-tenant-text" not in str(refused.value), "its text does not quote the value"


@pytest.mark.spec(
    "rp-service-api",
    "Plain JSON by default, RDF serialisations on request",
    "the same book in every RDF serialisation",
)
@pytest.mark.parametrize("media_type", RDF_REPRESENTATIONS)
async def test_every_rdf_representation_holds_the_triples_of_the_aggregate(  # TC-55
    default_documents, book_class, stored, media_type
) -> None:
    body = await default_documents.render(stored, GRAPH, book_class, media_type)
    shown = Graph()
    for quad in parsed(body, media_type).quads():
        shown.add(quad[:3])
    assert_same_triples(
        shown,
        Graph().parse(
            data=await default_documents.render(stored, GRAPH, book_class, TURTLE), format="turtle"
        ),
    )


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
@pytest.mark.parametrize("media_type", RDF_REPRESENTATIONS)
async def test_an_rdf_representation_is_written_off_the_event_loop(  # L4+L5 W3
    default_documents, book_class, stored, media_type, monkeypatch
) -> None:
    writers: list[threading.Thread] = []
    graph_serialize, dataset_serialize = Graph.serialize, Dataset.serialize

    def recording(original):
        def serialize(self, *args, **kwargs):
            writers.append(threading.current_thread())
            return original(self, *args, **kwargs)

        return serialize

    monkeypatch.setattr(Graph, "serialize", recording(graph_serialize))
    monkeypatch.setattr(Dataset, "serialize", recording(dataset_serialize))
    await default_documents.render(stored, GRAPH, book_class, media_type)
    assert writers, "the aggregate was serialised"
    assert threading.current_thread() not in writers, "the event loop did not write it"


@pytest.mark.spec(
    "rp-service-api",
    "Plain JSON by default, RDF serialisations on request",
    "N-Quads name the aggregate's graph",
)
@pytest.mark.parametrize("media_type", DATASET_REPRESENTATIONS)
async def test_a_dataset_representation_puts_every_quad_in_the_graph_of_the_aggregate(  # TC-56
    default_documents, book_class, stored, media_type
) -> None:
    stored.add((GRAPH, URIRef("https://meaningfy.ws/ns/rdf-persistence#version"), URIRef("urn:v")))
    body = await default_documents.render(stored, GRAPH, book_class, media_type)
    quads = list(parsed(body, media_type).quads())
    assert quads, "the book is shown"
    assert {q[3] for q in quads} == {GRAPH}, "in the graph the aggregate was read from"
    assert all(q[0] != GRAPH for q in quads), "no statement about the graph itself"
    assert "urn:v" not in body, "no bookkeeping"


async def test_a_triple_representation_has_no_graph_name(
    default_documents, book_class, stored
) -> None:
    body = await default_documents.render(stored, GRAPH, book_class, N_TRIPLES)
    assert str(GRAPH) not in body, "N-Triples name no graph"


async def test_an_rdf_xml_predicate_without_a_local_name_is_not_acceptable(  # TC-60
    default_documents, book_class
) -> None:
    odd = Graph()
    odd.add((URIRef(BOOK), URIRef("https://ex.org/p/"), Literal("x")))
    with pytest.raises(NotAcceptable, match=re.escape(RDF_XML)):
        await default_documents.render(odd, GRAPH, book_class, RDF_XML)


@pytest.mark.parametrize("char", ["\x00", "\x08", "\x0b", "\x0c", "\x0e", "\x1f"])
async def test_a_literal_xml_cannot_hold_is_not_acceptable_as_rdf_xml(  # F-8
    default_documents, book_class, char
) -> None:
    odd = Graph()
    odd.add((URIRef(BOOK), SKOS.prefLabel, Literal(f"a{char}b")))
    with pytest.raises(NotAcceptable, match=re.escape(RDF_XML)):
        await default_documents.render(odd, GRAPH, book_class, RDF_XML)
    assert await default_documents.render(odd, GRAPH, book_class, TURTLE), "other forms can hold it"


@pytest.mark.parametrize(
    "media_type", [JSON, JSON_LD, TURTLE, N_TRIPLES, DATASET_REPRESENTATIONS[0]]
)
def test_a_form_check_passes_what_the_form_can_express(default_documents, media_type) -> None:
    default_documents.require_form(Graph(), media_type)


def test_a_form_check_refuses_a_graph_rdf_xml_cannot_express(default_documents) -> None:  # F-7
    odd = Graph()
    odd.add((URIRef(BOOK), URIRef("https://ex.org/p/"), Literal("x")))
    with pytest.raises(NotAcceptable, match=re.escape(RDF_XML)):
        default_documents.require_form(odd, RDF_XML)
    default_documents.require_form(odd, TURTLE)


@pytest.mark.parametrize("media_type", [TURTLE, N_TRIPLES, DATASET_REPRESENTATIONS[0]])
async def test_a_defect_in_a_writer_other_than_rdf_xml_is_not_a_406(  # F-9
    default_documents, book_class, media_type, monkeypatch
) -> None:
    def broken(self, *args, **kwargs):
        raise ValueError("a defect of ours")

    monkeypatch.setattr(Graph, "serialize", broken)
    monkeypatch.setattr(Dataset, "serialize", broken)
    with pytest.raises(ValueError, match="a defect of ours"):
        await default_documents.render(Graph(), GRAPH, book_class, media_type)


# --- language tags and literals through the JSON-LD path -------------------------------------------


def _with_label(graph: Graph, label: Literal) -> Graph:
    """``graph`` with the label of the book ``label``, whatever it was."""
    tagged = Graph()
    for s, p, o in graph:
        if not (s == URIRef(BOOK) and p == SKOS.prefLabel):
            tagged.add((s, p, o))
    tagged.add((URIRef(BOOK), SKOS.prefLabel, label))
    return tagged


def _objects_of(dataset: dict, literal: str) -> list[dict]:
    return [t["object"] for t in dataset["@default"] if t["object"]["value"] == literal]


def test_the_dataset_of_a_tagged_literal_holds_its_language_and_rdf_lang_string() -> None:
    graph = Graph()
    graph.add((URIRef(BOOK), SKOS.prefLabel, Literal("Dune", lang="en")))
    assert _objects_of(dataset_of(graph), "Dune") == [
        {"type": "literal", "value": "Dune", "language": "en", "datatype": str(RDF.langString)}
    ]


@pytest.mark.parametrize(
    ("literal", "expected"),
    [
        (
            Literal("a\\r"),
            {"type": "literal", "value": "a\\r", "datatype": str(XSD.string)},
        ),
        (
            Literal("7", datatype=XSD.integer),
            {"type": "literal", "value": "7", "datatype": str(XSD.integer)},
        ),
    ],
    ids=["backslash-r", "typed"],
)
def test_the_dataset_of_a_plain_or_typed_literal_has_no_language_and_keeps_its_text(
    literal: Literal, expected: dict
) -> None:
    graph = Graph()
    graph.add((URIRef(BOOK), SKOS.prefLabel, literal))
    assert _objects_of(dataset_of(graph), str(literal)) == [expected]


def test_a_backslash_and_r_survives_framing(default_documents, book_class, stored) -> None:
    framed = default_documents.frame(_with_label(stored, Literal("a\\r")), book_class)
    assert framed["label"] == "a\\r", "not a carriage return"


def test_framing_a_tagged_label_keeps_the_language_and_reads_back_as_the_same_triples(
    default_documents, book_class, stored
) -> None:
    tagged = _with_label(stored, Literal("Dune", lang="en"))
    framed = default_documents.frame(tagged, book_class)
    assert framed["label"] == {"@value": "Dune", "@language": "en"}
    assert_same_triples(
        graph_of_json(default_documents, {k: v for k, v in framed.items() if k != "@context"}),
        tagged,
    )


async def test_a_tagged_label_is_plain_in_json_and_tagged_in_json_ld(
    default_documents, book_class, stored
) -> None:
    tagged = _with_label(stored, Literal("Dune", lang="en"))
    as_json = json.loads(await default_documents.render(tagged, GRAPH, book_class, JSON))
    as_ld = json.loads(await default_documents.render(tagged, GRAPH, book_class, JSON_LD))
    assert as_json["label"] == "Dune"
    assert as_ld["label"] == {"@value": "Dune", "@language": "en"}


# --- the one implementation of a body and of a frame ---------------------------------------------


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
def test_expanding_a_json_body_gives_the_triples_of_the_typed_node(
    default_documents, book_class
) -> None:
    graph = default_documents.expand({"id": BOOK, **book_json()}, book_class)
    assert (URIRef(BOOK), RDF.type, BOOK_TYPE) in graph, "the class gives the type"
    assert len(set(graph.subjects(RDF.type, None))) == 3, "the book, its chapter and the note"


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
def test_expanding_refuses_a_key_the_class_has_no_slot_for(default_documents, book_class) -> None:
    with pytest.raises(InvalidBody, match="colour"):
        default_documents.expand(book_json() | {"colour": "red"}, book_class)


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
def test_framing_gives_back_the_body_that_was_expanded(default_documents, book_class) -> None:
    graph = default_documents.expand({"id": BOOK, **book_json()}, book_class)
    framed = default_documents.frame(graph, book_class)
    assert framed["label"] == "Dune", "the framed body gives back the label that was expanded"
    assert framed["chapters"][0]["notes"][0]["text"] == "t", (
        "the framed body gives back the nested note text that was expanded"
    )


# --- expand_iri: the inverse of the compaction framing does (TC-1, PD-1, RISK-3) -----------------

SEQUEL_OF = URIRef("https://example.org/ns/library#sequelOf")
CONTEXT = json.loads((GENERATED / "context.jsonld").read_text(encoding="utf-8"))["@context"]
PREFIXES = {
    term: ns
    for term, ns in CONTEXT.items()
    if isinstance(ns, str) and not term.startswith("@") and ns.endswith(("#", "/"))
}


@pytest.mark.spec(none="test helper")
def test_the_toy_context_declares_prefixes() -> None:
    assert {"lib", "review"} <= PREFIXES.keys(), (
        "the table below is not empty and has the toy's own"
    )


@pytest.mark.spec("rp-service-api", "A listing filter reads a compact IRI as a body does")
@pytest.mark.parametrize(("prefix", "namespace"), sorted(PREFIXES.items()))
def test_expand_iri_undoes_the_compaction_framing_does_for_every_prefix(
    default_documents, book_class, stored, prefix, namespace
) -> None:
    graph = Graph()
    graph += stored
    graph.add((URIRef(BOOK), SEQUEL_OF, URIRef(f"{namespace}x")))
    framed = default_documents.frame(graph, book_class)
    assert framed["sequel_of"] == f"{prefix}:x", "framing compacts the IRI under the prefix"
    assert default_documents.expand_iri(f"{prefix}:x") == f"{namespace}x", "expand_iri undoes it"


@pytest.mark.spec(
    "rp-service-api", "A listing filter reads a compact IRI as a body does", confidence="medium"
)
@pytest.mark.parametrize(
    "text",
    ["http://example.org/x", "https://example.org/x", "urn:isbn:123", "foo:bar", "draft", ""],
)
def test_expand_iri_leaves_what_the_context_does_not_expand_as_written(
    default_documents, text
) -> None:
    assert default_documents.expand_iri(text) == text, "no declared prefix, no change"


@pytest.mark.spec("rp-service-api", confidence="medium")
def test_the_internal_values_of_the_nodes_a_replacement_keeps_are_kept(default_documents) -> None:
    key = URIRef("https://meaningfy.ws/ns/rdf-persistence#fileKey")
    gone = URIRef(f"{BOOK}/parts/gone")
    stored = Graph()
    stored.add((URIRef(BOOK), key, Literal("K")))
    stored.add((gone, key, Literal("other")))
    stored.add((URIRef(BOOK), URIRef("urn:public"), Literal("not internal")))
    replacement = [(URIRef(BOOK), RDF.type, BOOK_TYPE)]
    assert default_documents.internal_values(stored, replacement) == [
        (URIRef(BOOK), key, Literal("K"))
    ], "only internal statements, only of nodes the replacement describes"


@pytest.mark.spec("rp-service-api", confidence="medium")
def test_the_internal_values_of_a_part_the_replacement_keeps_are_kept(default_documents) -> None:
    key = URIRef("https://meaningfy.ws/ns/rdf-persistence#fileKey")
    part = URIRef(f"{BOOK}/parts/kept")
    stored = Graph()
    stored.add((part, key, Literal("K")))
    replacement = [(part, RDF.type, BOOK_TYPE)]
    assert default_documents.internal_values(stored, replacement) == [(part, key, Literal("K"))], (
        "the internal statement of a part that persists is kept"
    )


@pytest.mark.spec("rp-service-api", confidence="medium")
def test_a_folder_without_the_frame_of_a_served_type_stops_start_up(tmp_path) -> None:
    folder = tmp_path / "generated"
    shutil.copytree(GENERATED, folder)
    (folder / "Scan.frame.jsonld").unlink()
    broken = Documents(load_schema(TOY_SCHEMA), folder)
    with pytest.raises(FileNotFoundError, match="Scan.frame"):
        broken.require_frames()


# --- a double is a JSON number, written typed in either format (PD-9) -----------------------------

MS = "https://example.org/ns/measures#"
DOUBLE = URIRef(f"{MS}dbl")
DECIMAL = URIRef(f"{MS}dec")
MEASURE_LABEL = {"label": "m"}


@pytest.fixture(scope="module")
def measures(tmp_path_factory: pytest.TempPathFactory) -> Documents:
    schema, generated = generate_measures(tmp_path_factory.mktemp("measures"))
    return Documents(load_schema(schema), generated)


@pytest.fixture(scope="module")
def measure_class(measures: Documents):
    return measures.aggregates["measures"]


async def _measure_graph(measures: Documents, measure_class, body: dict, media_type: str) -> Graph:
    """The triples of a measure body written in ``media_type``, as a replace reads them."""
    if media_type == JSON_LD:
        body = {"@context": measures.context, "type": "Measure", **body}
    graph, _ = await measures.parse(
        encoded({"id": MEASURE, **body}),
        media_type,
        measure_class,
        MEASURE,
        creating=False,
        tenant=TENANT,
    )
    return graph


@pytest.mark.spec(
    "rp-generation",
    "A decimal number has one form in JSON and TypeScript",
    "a number or a string written to a double slot",
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
@pytest.mark.parametrize(
    "written",
    [3, 3.0, "3"],
    ids=["integer", "float", "text"],
)
async def test_a_number_or_a_string_written_to_a_double_slot_is_stored_as_a_double(
    measures, measure_class, written, media_type
) -> None:
    graph = await _measure_graph(
        measures, measure_class, MEASURE_LABEL | {"dbl": written}, media_type
    )
    stored = list(graph.objects(URIRef(MEASURE), DOUBLE))
    assert [(o.datatype, float(o)) for o in stored] == [(XSD.double, 3.0)], (
        f"{written!r} in {media_type} is a double"
    )


@pytest.mark.spec(
    "rp-generation",
    "A decimal number has one form in JSON and TypeScript",
    "a boolean written to a double slot",
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
async def test_a_boolean_written_to_a_double_slot_is_refused_naming_the_slot(
    measures, measure_class, media_type
) -> None:
    with pytest.raises(InvalidBody, match="dbl"):
        await _measure_graph(measures, measure_class, MEASURE_LABEL | {"dbl": True}, media_type)


@pytest.mark.spec("rp-generation", "A decimal number has one form in JSON and TypeScript")
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
async def test_a_decimal_and_a_label_are_left_as_they_were_beside_a_double(
    measures, measure_class, media_type
) -> None:
    body = {"label": "3", "dec": "1.5", "dbl": 1.5}
    graph = await _measure_graph(measures, measure_class, body, media_type)
    root = URIRef(MEASURE)
    assert [(o.datatype, str(o)) for o in graph.objects(root, DECIMAL)] == [(XSD.decimal, "1.5")], (
        "a decimal keeps its datatype from the context"
    )
    assert [(o.datatype, str(o)) for o in graph.objects(root, SKOS.prefLabel)] == [(None, "3")], (
        "a string slot written as digits stays a plain string"
    )


@pytest.mark.spec(
    "rp-generation",
    "A decimal number has one form in JSON and TypeScript",
    "reading the three ranges",
    confidence="medium",
    part=True,
)
async def test_a_double_is_read_as_a_number_and_a_decimal_as_text(measures, measure_class) -> None:
    graph = await _measure_graph(
        measures, measure_class, MEASURE_LABEL | {"dec": "1.5", "dbl": 1.5}, JSON
    )
    framed = measures.frame(graph, measure_class)
    assert framed["dbl"] == 1.5, "a double reads under the slot's name"
    assert isinstance(framed["dbl"], float), "a double reads as a JSON number"
    assert framed["dec"] == "1.5", "a decimal reads as text"


@pytest.mark.spec(
    "rp-generation", "A decimal number has one form in JSON and TypeScript", confidence="medium"
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
async def test_a_string_an_integer_and_a_reference_are_left_as_they_were_by_the_double_helper(
    default_documents, book_class, media_type
) -> None:  # impact guard: Documents._valued serves every write
    sequel = book_iri(9)  # an aggregate of the tenant: a reference names no other (#884)
    body = book_json() | {
        "label": "3",
        "sequel_of": sequel,
        "chapters": [{"number": 1}],
    }
    if media_type == JSON_LD:
        body = with_context(default_documents, body | {"type": "Book"})
        body["chapters"] = [{"type": "Chapter", "number": 1}]
    graph, _ = await parse(
        default_documents, encoded(body), media_type, book_class, BOOK, creating=False
    )
    root = URIRef(BOOK)
    assert [(o.datatype, str(o)) for o in graph.objects(root, SKOS.prefLabel)] == [(None, "3")], (
        "a string slot keeps its text, typed as a string"
    )
    assert list(graph.objects(root, URIRef("https://example.org/ns/library#sequelOf"))) == [
        URIRef(sequel)
    ], "a reference stays an IRI"
    numbers = list(graph.objects(None, URIRef(f"{BIBO}chapter")))
    assert [(o.datatype, str(o)) for o in numbers if isinstance(o, Literal)] == [
        (XSD.integer, "1")
    ], "an integer keeps its own datatype"


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged")
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
@pytest.mark.parametrize("number", [10**21 - 1, 10**21, -(10**21), 10**30 + 7])
async def test_a_whole_number_of_any_size_is_stored_exactly_as_an_integer(
    default_documents, book_class, number, media_type
) -> None:  # JSON-LD reads a number from 1e21 on as a double (#1285)
    body = book_json() | {"chapters": [{"type": "Chapter", "number": number}]}
    if media_type == JSON_LD:
        body = with_context(default_documents, body | {"type": "Book"})
    graph, _ = await parse(
        default_documents, encoded(body), media_type, book_class, BOOK, creating=False
    )
    (stored,) = graph.objects(None, URIRef(f"{BIBO}chapter"))
    assert isinstance(stored, Literal)
    assert (stored.datatype, str(stored)) == (XSD.integer, str(number))


# --- a language string keeps its tag in every format (langstring-support PD-15, DEC-3) ------------

TITLE = URIRef("http://purl.org/dc/terms/title")
TITLES = [{"@value": "Dune", "@language": "en"}, {"@value": "Dune", "@language": "FR"}]


def _titled(stored: Graph) -> Graph:
    for title in (Literal("Dune", lang="en"), Literal("Dune", lang="FR")):
        stored.add((URIRef(BOOK), TITLE, title))
    return stored


def _sorted(values: list[dict]) -> list[dict]:
    """The value objects in a fixed order, their tags folded to lower case: tags are compared
    without regard to case (D-16), and pyld may lower-case ``@language``."""
    folded = [{**value, "@language": value["@language"].lower()} for value in values]
    return sorted(folded, key=lambda value: value["@language"])


@pytest.mark.spec(
    "rp-service-api",
    "A language tag is never dropped",
    "every format shows each title with its language",
    part=True,
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
async def test_every_json_form_shows_each_title_with_its_language(
    default_documents, book_class, stored, media_type
) -> None:
    body = json.loads(
        await default_documents.render(_titled(stored), GRAPH, book_class, media_type)
    )
    assert _sorted(body["titles"]) == _sorted(TITLES), f"{media_type} keeps both tags as written"
    assert body["label"] == "Dune", "a string slot still shows its text"


@pytest.mark.spec(
    "rp-service-api",
    "A language tag is never dropped",
    "every format shows each title with its language",
    part=True,
)
async def test_turtle_shows_each_title_as_a_tagged_literal(
    default_documents, book_class, stored
) -> None:
    text = await default_documents.render(_titled(stored), GRAPH, book_class, TURTLE)
    titles = {
        (str(o), o.language) for o in Graph().parse(data=text, format="turtle").objects(None, TITLE)
    }
    assert titles == {("Dune", "en"), ("Dune", "FR")}, "Turtle keeps both tags as written"


@pytest.mark.spec("rp-service-api", "A language tag is never dropped", confidence="medium")
async def test_a_language_is_still_dropped_from_a_string_slot_in_plain_json(
    default_documents, book_class, stored
) -> None:  # P-1: the other slots keep today's behaviour
    tagged = _titled(stored)
    tagged.remove((URIRef(BOOK), SKOS.prefLabel, None))
    tagged.add((URIRef(BOOK), SKOS.prefLabel, Literal("Dune", lang="en")))
    body = json.loads(await default_documents.render(tagged, GRAPH, book_class, JSON))
    assert body["label"] == "Dune", "a tagged literal in a string slot reads as its text"
    assert _sorted(body["titles"]) == _sorted(TITLES), "beside a title that keeps its tag"


async def _titles_graph(default_documents, book_class, titles, media_type) -> Graph:
    body = book_json() | {"titles": titles}
    if media_type == JSON_LD:
        body = with_context(default_documents, body | {"type": "Book"})
        body["chapters"] = [{"type": "Chapter", "number": 1}]
    graph, _ = await parse(
        default_documents, encoded(body), media_type, book_class, BOOK, creating=False
    )
    return graph


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", "a plain-JSON write of value objects"
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
async def test_a_write_of_value_objects_stores_tagged_literals(
    default_documents, book_class, media_type
) -> None:
    graph = await _titles_graph(default_documents, book_class, TITLES, media_type)
    stored = {(str(o), str(o.language).lower()) for o in graph.objects(URIRef(BOOK), TITLE)}
    assert stored == {("Dune", "en"), ("Dune", "fr")}, "each title is a literal with its tag"


@pytest.mark.spec(
    "rp-service-api",
    "A language tag is never dropped",
    "a plain-JSON write of value objects",
    confidence="medium",
    part=True,
)
async def test_a_bare_title_in_plain_json_is_refused_by_the_shapes(
    default_documents, book_class
) -> None:
    graph = await _titles_graph(default_documents, book_class, ["Arrakis"], JSON)
    with pytest.raises(InvalidBody, match="title"):
        await default_documents.validate(graph)


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", "a malformed language tag in a write"
)
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
@pytest.mark.parametrize(
    "tag", ["en\n", "not a tag!", "", "1en"], ids=["newline", "space", "empty", "digit"]
)
async def test_a_malformed_language_tag_in_a_write_is_refused_naming_the_titles(
    default_documents, book_class, media_type, tag
) -> None:
    with pytest.raises(InvalidBody, match="titles"):
        await _titles_graph(
            default_documents,
            book_class,
            [{"@value": "Dune", "@language": tag}],
            media_type,
        )


@pytest.mark.spec("rp-service-api", "A language tag is never dropped", confidence="medium")
async def test_a_value_object_in_another_slot_of_plain_json_is_still_refused(
    default_documents, book_class
) -> None:
    body = book_json() | {"label": {"@value": "Dune", "@language": "en"}}
    with pytest.raises(InvalidBody):
        await parse(default_documents, encoded(body), JSON, book_class, BOOK, creating=False)


# --- the JSON-LD write types a double per class, not per name (langstring-support F-4, F-2, F-5) ---

SHARED_NAME_SCHEMA = (
    (Path(__file__).parents[2] / "fixtures" / "measures" / "measures.yaml")
    .read_text()
    .replace(
        "slots: [dec, flt, dbl]",
        "slots: [dec, flt, dbl, amount, samples, weight, readings]",
    )
    .replace(
        "\nslots:\n",
        """
  Reading:
    title: Reading
    description: A reading of a measure; its dbl is text, though the measure's is a double.
    class_uri: ms:Reading
    mixins: [Described]
    slots: [dbl, amount]
    slot_usage:
      dbl:
        range: string

types:
  Weight:
    typeof: double
    description: A weight, derived from double with no URI of its own.

slots:
  amount:
    title: Amount
    description: A double amount.
    slot_uri: ms:amount
    range: double
  samples:
    title: Samples
    description: Several double samples.
    slot_uri: ms:samples
    range: double
    multivalued: true
  weight:
    title: Weight
    description: A weight, of a type derived from double.
    slot_uri: ms:weight
    range: Weight
  readings:
    title: Readings
    description: The readings of a measure; they live in its graph.
    slot_uri: ms:readings
    range: Reading
    multivalued: true
    inlined_as_list: true
    annotations:
      owned: true
""",
        1,
    )
)
AMOUNT = URIRef(f"{MS}amount")
SAMPLES = URIRef(f"{MS}samples")
WEIGHT = URIRef(f"{MS}weight")


@pytest.fixture(scope="module")
def shared(tmp_path_factory: pytest.TempPathFactory) -> Documents:
    schema, generated = generate_measures(
        tmp_path_factory.mktemp("shared"), schema_text=SHARED_NAME_SCHEMA
    )
    return Documents(load_schema(schema), generated)


async def _shared_graph(shared: Documents, body: dict, media_type: str = JSON_LD) -> Graph:
    if media_type == JSON_LD:
        body = {"@context": shared.context, "type": "Measure", **body}
    graph, _ = await shared.parse(
        encoded({"id": MEASURE, **body}),
        media_type,
        shared.aggregates["measures"],
        MEASURE,
        creating=False,
        tenant=TENANT,
    )
    return graph


def _typed(graph: Graph, predicate: URIRef) -> list[tuple]:
    """The datatype and the value of each object of ``predicate``, by value (a double's lexical form is rdflib's)."""
    return sorted(
        ((o.datatype, o.toPython()) for o in graph.objects(None, predicate)), key=lambda t: str(t)
    )


@pytest.mark.spec("rp-generation", "A decimal number has one form in JSON and TypeScript")
async def test_a_string_slot_of_another_class_with_a_double_name_stays_a_string_in_json_ld(
    shared,
) -> None:  # F-4
    body = {"label": "m", "dbl": 1.5, "readings": [{"type": "Reading", "label": "r", "dbl": "3"}]}
    graph = await _shared_graph(shared, body)
    assert _typed(graph, DOUBLE) == [(None, "3"), (XSD.double, 1.5)], (
        "the measure's dbl is a double, the reading's dbl, a string slot, stays a string"
    )


@pytest.mark.spec("rp-generation", "A decimal number has one form in JSON and TypeScript")
async def test_a_double_nested_in_an_owned_part_is_typed_in_json_ld(shared) -> None:  # F-2
    body = {"label": "m", "readings": [{"type": "Reading", "label": "r", "amount": 2}]}
    graph = await _shared_graph(shared, body)
    assert _typed(graph, AMOUNT) == [(XSD.double, 2.0)], "a double of a part is typed"


@pytest.mark.spec("rp-generation", "A decimal number has one form in JSON and TypeScript")
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
async def test_a_list_of_doubles_is_typed_and_a_boolean_among_them_is_refused(
    shared, media_type
) -> None:  # F-2
    graph = await _shared_graph(shared, {"label": "m", "samples": [1, "2.5"]}, media_type)
    assert _typed(graph, SAMPLES) == [(XSD.double, 1.0), (XSD.double, 2.5)], "each item is typed"
    with pytest.raises(InvalidBody, match="samples"):
        await _shared_graph(shared, {"label": "m", "samples": [1, True]}, media_type)


@pytest.mark.spec(
    "rp-generation", "A decimal number has one form in JSON and TypeScript", confidence="medium"
)
async def test_a_value_object_on_a_double_term_is_left_as_json_ld_gives_it(shared) -> None:  # F-2
    body = {"label": "m", "dbl": {"@value": 3}}
    graph = await _shared_graph(shared, body)
    assert _typed(graph, DOUBLE) == [(XSD.integer, 3)], "the client's own value object stands"


@pytest.mark.spec(
    "rp-generation", "A decimal number has one form in JSON and TypeScript", confidence="medium"
)
async def test_a_graph_body_is_typed_per_class_too(shared) -> None:  # F-2
    node = {"@id": MEASURE, "type": "Measure", "label": "m", "dbl": 3}
    body = {"@context": shared.context, "@graph": [node]}
    try:
        graph, _ = await shared.parse(
            encoded(body),
            JSON_LD,
            shared.aggregates["measures"],
            MEASURE,
            creating=False,
            tenant=TENANT,
        )
    except InvalidBody:
        pytest.skip("the service refuses a @graph body: nothing to type")
    assert _typed(graph, DOUBLE) == [(XSD.double, 3.0)], "a double in @graph is typed"


@pytest.mark.spec("rp-generation", "A decimal number has one form in JSON and TypeScript")
@pytest.mark.parametrize("media_type", [JSON, JSON_LD], ids=["plain-json", "json-ld"])
@pytest.mark.parametrize("written", [3, "3"], ids=["integer", "text"])
async def test_a_type_derived_from_double_is_stored_as_a_double(
    shared, media_type, written
) -> None:  # F-5
    graph = await _shared_graph(shared, {"label": "m", "weight": written}, media_type)
    assert _typed(graph, WEIGHT) == [(XSD.double, 3.0)], "a derived type is a double too"


@pytest.mark.spec(
    "rp-generation", "A decimal number has one form in JSON and TypeScript", confidence="medium"
)
def test_the_context_of_a_type_derived_from_double_has_no_datatype_tag(shared) -> None:  # F-5
    assert "@type" not in shared.context["weight"], "the context leaves it native, as a double's"


# -- the class of a member, from its stored types (PD-5) ------------------------------------------

SHELF_TYPE = URIRef("https://example.org/ns/library#Shelf")
MAGAZINE_TYPE = URIRef("https://example.org/ns/library#Magazine")
PAMPHLET_TYPE = URIRef("https://example.org/ns/library#Pamphlet")
SPECIAL_ISSUE_TYPE = URIRef("https://example.org/ns/library#SpecialIssue")
UNSERVED_TYPE = URIRef("https://example.org/ns/library#Nothing")


@pytest.fixture(scope="module")
def nested_documents() -> Documents:
    """The toy schema where a pamphlet is a kind of magazine: two served classes, one under the other."""
    view = load_schema(TOY_SCHEMA)
    view.get_class("Pamphlet").is_a = "Magazine"
    view.set_modified()
    return Documents(view, GENERATED)


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
@pytest.mark.parametrize(
    ("types", "expected"),
    [
        pytest.param([BOOK_TYPE], "Book", id="book"),
        pytest.param([SHELF_TYPE], "Shelf", id="shelf"),
        pytest.param([BOOK_TYPE, UNSERVED_TYPE], "Book", id="an-unserved-type-beside-a-served-one"),
        pytest.param([PAMPHLET_TYPE, MAGAZINE_TYPE], "Pamphlet", id="descendant-first"),
        pytest.param([MAGAZINE_TYPE, PAMPHLET_TYPE], "Pamphlet", id="descendant-last"),
        pytest.param([SHELF_TYPE, BOOK_TYPE], "Book", id="unrelated-the-first-by-name"),
        pytest.param([BOOK_TYPE, SHELF_TYPE], "Book", id="unrelated-in-either-order"),
        pytest.param([SPECIAL_ISSUE_TYPE], "Magazine", id="a-pathless-subclass-gives-its-root"),
        pytest.param(
            [SPECIAL_ISSUE_TYPE, MAGAZINE_TYPE], "Magazine", id="a-pathless-subclass-and-its-root"
        ),
    ],
)
def test_served_class_is_the_most_specific_served_type(nested_documents, types, expected) -> None:
    assert nested_documents.served_class(types).name == expected, "the same on every read"


@pytest.mark.spec("rp-service-api", "A route serves its class's subclasses as themselves")
@pytest.mark.parametrize(
    ("types", "expected"),
    [
        pytest.param([MAGAZINE_TYPE], "Magazine", id="only-the-class"),
        pytest.param(
            [MAGAZINE_TYPE, SPECIAL_ISSUE_TYPE], "SpecialIssue", id="class-and-descendant"
        ),
        pytest.param([SPECIAL_ISSUE_TYPE, MAGAZINE_TYPE], "SpecialIssue", id="descendant-first"),
        pytest.param([SPECIAL_ISSUE_TYPE], "SpecialIssue", id="descendant-only"),
        pytest.param(
            [SPECIAL_ISSUE_TYPE, PAMPHLET_TYPE], "Pamphlet", id="unrelated-leaves-the-first-by-name"
        ),
        pytest.param(
            [PAMPHLET_TYPE, SPECIAL_ISSUE_TYPE], "Pamphlet", id="unrelated-leaves-in-either-order"
        ),
        pytest.param([BOOK_TYPE, UNSERVED_TYPE], None, id="no-type-of-the-family"),
        pytest.param([], None, id="no-types"),
    ],
)
def test_stored_class_is_the_most_specific_class_of_the_family_among_the_types(
    nested_documents, types, expected
) -> None:
    magazine = nested_documents.aggregates["magazines"]
    if expected is None:
        with pytest.raises(NotFound):
            nested_documents.stored_class(magazine, types)
        return
    assert nested_documents.stored_class(magazine, types).name == expected, "the same on every read"


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
@pytest.mark.parametrize(
    "types",
    [
        pytest.param([UNSERVED_TYPE], id="unserved"),
        pytest.param([], id="none"),
    ],
)
def test_served_class_refuses_a_member_of_no_served_class(nested_documents, types) -> None:
    with pytest.raises(StoredDataInvalid):
        nested_documents.served_class(types)


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)
@pytest.mark.parametrize(
    ("types", "expected"),
    [
        pytest.param([MAGAZINE_TYPE], True, id="its-own-type"),
        pytest.param([PAMPHLET_TYPE], True, id="a-descendant"),
        pytest.param([BOOK_TYPE], False, id="an-unrelated-class"),
        pytest.param([], False, id="no-types"),
    ],
)
def test_serves_says_whether_a_class_or_a_descendant_is_among_the_types(
    nested_documents, types, expected
) -> None:
    magazine = nested_documents.aggregates["magazines"]
    assert nested_documents.serves(magazine, types) is expected, "the route's class or below"


# -- the plain body of a write: JSON as sent, JSON-LD framed (generic-write-contract PD-5, DEC-7) --


@pytest.mark.spec(
    "rp-service-api",
    "A write body is a bounded JSON object that sets no internal slot",
    confidence="medium",
)
@pytest.mark.parametrize(
    ("data", "error"),
    [
        pytest.param(b'{"label": "x"}', None, id="an-object"),
        pytest.param(b"[1, 2]", InvalidBody, id="a-list"),
        pytest.param(b"{not json", InvalidBody, id="not-json"),
        pytest.param(
            encoded({"a": [{"b": 1}, {"b": 2}, {"b": 3}]}), PayloadTooLarge, id="too-large"
        ),
    ],
)
def test_a_plain_body_is_a_json_object_within_the_bound(data, error) -> None:
    documents = Documents(
        load_schema(TOY_SCHEMA), GENERATED, limits=LimitSettings(max_document_nodes=3)
    )
    if error is None:
        assert documents.plain_body(data) == {"label": "x"}, "the object as sent"
        return
    with pytest.raises(error) as refusal:
        documents.plain_body(data)
    assert type(refusal.value) is error, "422 for a malformed body, 413 for an over-large one"


OWN_CONTEXT = json.loads((GENERATED / CONTEXT_FILE).read_text(encoding="utf-8"))[CONTEXT_KEY]
TAGGED = {"@value": "x", "@language": "en"}


@pytest.mark.parametrize(
    ("body", "refused"),
    [
        pytest.param(
            {"@context": OWN_CONTEXT, "a": {"b": {"@value": 1, "@type": "t"}}, "c": [TAGGED]},
            False,
            id="the-generated-context-and-value-objects",
        ),
        pytest.param({"@context": {**OWN_CONTEXT, "x": "y"}}, True, id="a-context-of-its-own"),
        pytest.param({"a": {"@context": OWN_CONTEXT}}, True, id="a-context-further-down"),
        pytest.param({"a": [TAGGED] * 3}, True, id="too-many-value-objects"),
        pytest.param({"a": {"@value": [1, 2]}}, True, id="a-value-holding-a-list"),
        pytest.param({"a": [{"@value": 1, "b": 2}, {}, {}]}, True, id="more-than-a-value"),
        pytest.param({"a": {"b": {"@type": "t"}}, "c": {}}, True, id="objects-with-no-value"),
    ],
)
def test_the_bound_counts_what_the_service_did_not_add(body: dict, refused: bool) -> None:
    documents = Documents(
        load_schema(TOY_SCHEMA), GENERATED, limits=LimitSettings(max_document_nodes=3)
    )

    with pytest.raises(PayloadTooLarge) if refused else nullcontext():
        documents.plain_body(encoded(body))


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged")
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param({"label": "x"}, "Magazine", id="no-type-is-the-route-class"),
        pytest.param({"type": "Pamphlet"}, "Pamphlet", id="a-subclass"),
        pytest.param({"type": "Magazine"}, "Magazine", id="the-class-itself"),
    ],
)
def test_the_class_of_a_body_is_the_route_class_or_the_subclass_it_names(
    nested_documents, body, expected
) -> None:
    magazine = nested_documents.aggregates["magazines"]
    assert nested_documents.body_class(body, magazine).name == expected, "read as _type_of reads"


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged", "a type of another class")
def test_the_class_of_a_body_typed_as_an_unrelated_class_is_refused(nested_documents) -> None:
    magazine = nested_documents.aggregates["magazines"]
    with pytest.raises(InvalidBody, match="cannot be typed"):
        nested_documents.body_class({"type": "Book"}, magazine)


@pytest.mark.spec(
    "rp-service-api",
    "A write body is a bounded JSON object that sets no internal slot",
    "the slots a client writes",
)
def test_the_field_names_of_a_class_are_its_json_names_without_the_internal_slots(
    default_documents,
) -> None:
    view = load_schema(TOY_SCHEMA)
    assert {"label", "written_by", "chapters"} <= default_documents.field_names(
        view.get_class("Book")
    ), "the slots a client writes"
    scan = default_documents.field_names(view.get_class("Scan"))
    assert "file_key" not in scan, "an internal slot is set by the service"
    assert "label" in scan, "the others stay"
    review = default_documents.field_names(view.get_class("Review"))
    assert "invalidations" not in review, "#933: a toolkit_filled slot is the toolkit's"
    assert "label" in review, "the client's slots stay"


AUTHOR_ID = author_iri(1)
PART = f"{BOOK}/parts/c1"


def ld_book(default_documents: Documents, **fields) -> dict:
    return {
        "@context": default_documents.context,
        "type": "Book",
        "label": "Dune",
        "description": "A planet.",
        "written_by": AUTHOR_ID,
        **fields,
    }


async def framed(documents: Documents, cls, body: dict, *, creating: bool, iri: str = BOOK) -> dict:
    return await documents.framed_body(encoded(body), cls, iri, creating=creating, tenant=TENANT)


@pytest.mark.spec("rp-service-api", "A consumer derives slots on the generic writes")
async def test_a_json_ld_create_body_is_framed_to_the_plain_json_a_read_gives(
    default_documents, book_class
) -> None:
    body = ld_book(default_documents, chapters=[{"type": "Chapter", "number": 1}])
    plain = await framed(default_documents, book_class, body, creating=True)
    assert plain == {
        "type": "Book",
        "label": "Dune",
        "description": "A planet.",
        "written_by": AUTHOR_ID,
        "chapters": [{"type": "Chapter", "number": 1}],
    }, "plain JSON: typed, the reference an IRI string, no minted id on the root or the part"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD replace keeps its named parts",
    confidence="medium",
    part=True,
)
async def test_a_json_ld_replace_body_keeps_the_ids_it_names(default_documents, book_class) -> None:
    body = ld_book(
        default_documents,
        id=BOOK,
        chapters=[{"id": PART, "type": "Chapter", "number": 1}],
    )
    plain = await framed(default_documents, book_class, body, creating=False)
    assert plain["id"] == BOOK, "a replace names its root"
    assert plain["chapters"] == [{"id": PART, "type": "Chapter", "number": 1}], (
        "a part the body named keeps its id"
    )


@pytest.mark.spec("rp-service-api", "A language tag is never dropped")
async def test_a_language_string_keeps_its_value_object_when_framed(
    default_documents, book_class
) -> None:
    title = {"@value": "Dune", "@language": "en"}
    plain = await framed(
        default_documents, book_class, ld_book(default_documents, titles=[title]), creating=True
    )
    assert plain["titles"] in (title, [title]), "a lang-string slot is not flattened to a string"


def stray_node(documents: Documents) -> dict:
    other = {"id": book_iri(9), "label": "Other", "description": "d", "type": "Book"}
    return {"@context": documents.context, "@graph": [ld_book(documents), other]}


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
@pytest.mark.parametrize(
    ("make", "match"),
    [
        pytest.param(stray_node, None, id="a-stray-node"),
        pytest.param(
            lambda d: ld_book(d) | {"@context": "http://127.0.0.1:9/ctx.jsonld"},
            "inline",
            id="a-remote-context",
        ),
        pytest.param(lambda d: ld_book(d) | {"type": "Scan"}, "must be a", id="an-unrelated-type"),
    ],
)
async def test_a_json_ld_body_the_parse_refuses_is_refused_the_same_before_framing(
    default_documents, book_class, make, match
) -> None:
    with pytest.raises(InvalidBody, match=match):
        await framed(default_documents, book_class, make(default_documents), creating=True)


@pytest.mark.spec(
    "rp-service-api",
    "A write body is a bounded JSON object that sets no internal slot",
    "a JSON-LD body that sets an internal slot",
)
async def test_a_json_ld_body_setting_an_internal_slot_is_refused(default_documents) -> None:
    scan_class = default_documents.aggregates["scans"]
    rp = "https://meaningfy.ws/ns/rdf-persistence#"
    body = {
        "@context": [default_documents.context, {"rp": rp}],
        "type": "Scan",
        "rp:fileKey": "S",
    }
    with pytest.raises(InvalidBody, match="file_key"):
        await framed(default_documents, scan_class, body, creating=True)


def _blanked(graph: Graph, root: str) -> Graph:
    """``graph`` with each IRI under ``root`` but the root itself a blank node: parts compared up to their minted IRIs."""
    names: dict[URIRef, BNode] = {}

    def term(node):
        if isinstance(node, URIRef) and node != URIRef(root) and str(node).startswith(f"{root}/"):
            return names.setdefault(node, BNode())
        return node

    rewritten = Graph()
    for s, p, o in graph:
        rewritten.add((term(s), p, term(o)))
    return rewritten


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
async def test_the_framed_body_parses_to_the_triples_of_the_json_ld_body(
    default_documents, book_class
) -> None:
    body = ld_book(
        default_documents,
        titles=[{"@value": "Dune", "@language": "en"}],
        chapters=[{"type": "Chapter", "number": 1, "notes": [{"type": "Note", "text": "t"}]}],
    )
    as_ld, _ = await parse(
        default_documents, encoded(body), JSON_LD, book_class, BOOK, creating=True
    )
    plain = await framed(default_documents, book_class, body, creating=True)
    as_json, _ = await parse(
        default_documents, encoded(plain), JSON, book_class, BOOK, creating=True
    )
    assert_same_triples(_blanked(as_json, BOOK), _blanked(as_ld, BOOK))
