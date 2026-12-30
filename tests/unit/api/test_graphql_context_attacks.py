"""Attacks on the JSON-LD context of the GraphQL names (graphql-rest-coverage D-15, INV-8).

The rows of ``graphql_parity.feature`` read whole answers on both stores; here is what fits no row.
"""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from hypothesis import given
from hypothesis import strategies as st
from rdflib import RDF, Graph, URIRef

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.entrypoints.graphql_context import graphql_context
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services.schema import load_schema
from tests.measures import FIXTURE, MEASURE, SCHEMA, generate_measures
from tests.parity_context import BIBO, LIB, held_by_rest, not_held, published, read_as_rdf
from tests.toy_service import ADA, ToyService, principal_of
from tests.unit.api.graphql_kit import NO_WORKFLOWS
from tests.unit.api.graphql_writes import library, made, post
from tests.unit.api.transition_scene import BOOK_TAG, library_with

CONTEXT = "The service publishes a JSON-LD context for the GraphQL names"
AS_RDF = "an aggregate of an answer read as RDF"


def as_graphql(value: Any) -> Any:
    """A JSON body of the HTTP API as GraphQL answers it: each object's class under ``__typename``."""
    if isinstance(value, list):
        return [as_graphql(item) for item in value]
    if not isinstance(value, dict):
        return value
    return {("__typename" if key == "type" else key): as_graphql(v) for key, v in value.items()}


def both_say(kit: ServiceKit, context: dict[str, Any], body: dict[str, Any]) -> tuple[Graph, Graph]:
    """What the stored ``body`` says in GraphQL, read with ``context``, and in the HTTP API's JSON-LD."""
    cls = kit.view.get_class(body["type"])
    stored = kit.documents.expand(body, cls)
    plain, linked = (
        json.loads(asyncio.run(kit.documents.render(stored, graph_iri(body["id"]), cls, form)))
        for form in (JSON, JSON_LD)
    )
    return read_as_rdf(as_graphql(plain), context), read_as_rdf(linked, linked["@context"])


# --- every kind of value ---------------------------------------------------------------------------

TOY = ToyService().kit
TOY_CONTEXT = graphql_context(TOY, build_schema(TOY))

odd = st.sampled_from(
    ["@id", "@type", "lib:Shelf", "review:draft", "http:x", "label", "Book", "#x", "../x", ""]
)
iris = st.sampled_from(["lib:Shelf", "review:draft", "http:x", "urn:x:label", "schema:Poetry"])
# each part with an IRI, as it is served: with no blank node, two graphs are compared as sets
parts = st.uuids().map(lambda uuid: uuid.urn)
texts = odd | st.text(st.characters(exclude_categories=["Cs", "Cc"]))
several = st.lists(texts, max_size=3)
titles = st.builds(
    lambda text, tag: {"@value": text, "@language": tag},
    texts,
    st.sampled_from(["en", "FR", "de-AT", "sr-Latn-RS"]),
)
notes = st.fixed_dictionaries(
    {"id": parts, "type": st.sampled_from(["Note", "MarginNote"])},
    optional={"text": texts, "class": st.lists(iris, max_size=3), "about": iris},
)
chapters = st.fixed_dictionaries(
    {"id": parts, "type": st.just("Chapter")},
    optional={"number": st.integers(-(2**60), 2**60), "notes": st.lists(notes, max_size=2)},
)
books = st.fixed_dictionaries(
    {"id": st.just("https://example.org/1"), "type": st.just("Book")},
    optional={
        "label": texts | st.none(),
        "authors": several,
        "titles": st.lists(titles, max_size=3),
        "published": st.dates().map(str) | st.none(),
        "genre": st.sampled_from(["fiction", "nonfiction", "poetry"]),
        "workflow_status": st.just("review:draft"),
        "written_by": iris,
        "chapters": st.lists(chapters, max_size=2),
    },
)


@pytest.mark.spec("rp-graphql-surface", CONTEXT, AS_RDF)
@given(body=books)
def test_any_value_says_in_graphql_what_it_says_over_rest(body: dict[str, Any]) -> None:
    says, rest = both_say(TOY, TOY_CONTEXT, body)
    assert (URIRef(body["id"]), RDF.type, BIBO.Book) in says, "the premise: it says something"
    assert set(says) == set(rest)


@pytest.fixture(scope="module")
def measures(tmp_path_factory: pytest.TempPathFactory) -> tuple[ServiceKit, dict[str, Any]]:
    """The measures with a slot named as a prefix, ``callmark``, and one of doubles; and their context."""
    schema = (FIXTURE / SCHEMA).read_text()
    for old, new in (
        ("prefixes:\n", "prefixes:\n  callmark: https://example.org/callmark/\n"),
        ("slots: [dec,", "slots: [callmark, sort_iri, whole, many, dec,"),
        (
            "\nslots:\n",
            "\nslots:\n"
            "  callmark: {title: Mark, description: A mark., slot_uri: 'ms:mark'}\n"
            "  sort_iri: {title: Sort, description: A sort., slot_uri: 'ms:sort', range: uriorcurie}\n"
            "  whole: {title: Whole, description: A count., slot_uri: 'ms:whole', range: integer}\n"
            "  many: {title: Many, description: Doubles., slot_uri: 'ms:many', range: double, multivalued: true}\n",
        ),
    ):
        assert schema.count(old) == 1, f"the fixture still has {old!r}"
        schema = schema.replace(old, new)
    path, folder = generate_measures(tmp_path_factory.mktemp("attacks") / "measures", schema)
    view = load_schema(path)
    documents = Documents(view, folder)
    stand_in = SimpleNamespace(
        view=view, documents=documents, toolkit=ToolkitSettings(), workflows=NO_WORKFLOWS
    )
    kit = cast(ServiceKit, stand_in)
    return kit, graphql_context(kit, build_schema(kit))


@pytest.mark.spec("rp-graphql-surface", CONTEXT, AS_RDF)
@pytest.mark.parametrize(
    ("fields", "triples"),
    [
        pytest.param({"callmark": "x", "sort_iri": "callmark:1"}, 2, id="a slot named as a prefix"),
        pytest.param({"dec": "3.0", "flt": "3.0"}, 2, id="a whole decimal and float"),
        pytest.param({"dec": "-0.0", "flt": "-0.0"}, 2, id="negative zero"),
        pytest.param({"dbl": 1e300, "flt": "1e-30"}, 2, id="very large and very small"),
        pytest.param({"whole": 2**53 + 1}, 1, id="an integer beyond 2^53"),
        pytest.param({"many": [0.5, 5e-324]}, 2, id="several doubles"),
    ],
)
def test_a_slot_says_in_graphql_what_it_says_over_rest(
    measures: tuple[ServiceKit, dict[str, Any]], fields: dict[str, Any], triples: int
) -> None:
    says, rest = both_say(*measures, {"id": MEASURE, "type": "Measure", **fields})
    assert len(says) == 1 + triples, f"the premise: its class and each value: {set(says)}"
    assert set(says) == set(rest)


# --- what is served ----------------------------------------------------------------------------------

DESCRIPTION = (
    "    slot_usage:\n      description:\n        annotations:\n          rp_search: true\n    # An"
)
NAMED = [
    (BOOK_TAG, f"{BOOK_TAG}      rp_graphql_name: Tome\n"),
    (
        DESCRIPTION,
        DESCRIPTION.replace(
            "slot_usage:\n", "slot_usage:\n      id: {annotations: {rp_graphql_name: iri}}\n"
        ),
    ),
]


@pytest.mark.spec("rp-graphql-surface", CONTEXT, AS_RDF)
async def test_a_class_and_its_identifier_with_graphql_names_say_what_rest_says(
    tmp_path: Path,
) -> None:
    async with library(toy_args={"schema": library_with(tmp_path, *NAMED)}) as scene:
        book = await made(
            scene, "books", {"label": "Messiah", "description": "d", "sequel_of": scene.book_iri}
        )
        tome = "iri __typename label"
        answer = await post(
            scene,
            f"query($id: ID!) {{ tome(id: $id) {{ {tome} sequel_of {{ {tome} }} }} }}",
            id=book,
        )
        says = read_as_rdf(answer["data"]["tome"], await published(scene))
        held = [await held_by_rest(scene, ADA, "books", iri) for iri in (book, scene.book_iri)]

    typed = {iri for iri in (book, scene.book_iri) if (URIRef(iri), RDF.type, BIBO.Book) in says}
    assert typed == {book, scene.book_iri}, "the premise: each object has its IRI and its class"
    assert not not_held(says, held[0] + held[1])


@pytest.mark.spec("rp-graphql-surface", CONTEXT, AS_RDF)
async def test_a_stored_part_of_an_unknown_class_claims_no_class() -> None:
    """``_kind`` would type it as its parent class, a class the HTTP API does not give it."""
    async with library() as scene:
        kit = scene.service.kit
        iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
        chapter = {"type": "Chapter", "notes": [{"type": "Note", "label": "n"}]}
        body = {"id": iri, "type": "Book", "label": "b", "chapters": [chapter]}
        graph = kit.documents.expand(body, kit.view.get_class("Book"))
        note = graph.value(predicate=RDF.type, object=LIB.Note)
        assert note is not None, "the premise: the note is stored typed"
        graph.set((note, RDF.type, URIRef("urn:x:Odd")))
        async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
            await session.add_graph(iri, graph)
        answer = await post(
            scene,
            "query($id: ID!) { book(id: $id)"
            " { id __typename chapters { __typename notes { __typename label } } } }",
            id=iri,
        )
        held = await held_by_rest(scene, ADA, "books", iri)

    assert (URIRef(iri), RDF.type, BIBO.Book) in held, "the premise: REST answers the book"
    assert (None, RDF.type, LIB.Note) not in held, "the premise: REST gives the part no class"
    # today GraphQL answers no book at all, so nothing is claimed
    assert not not_held(read_as_rdf(answer["data"]["book"] or {}, TOY_CONTEXT), held), answer


# --- the public address --------------------------------------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", CONTEXT)
@pytest.mark.parametrize(
    ("method", "under_tenant", "query", "headers", "status"),
    [
        pytest.param("GET", False, "", {"Authorization": "Bearer none"}, 200, id="a bad token"),
        pytest.param("GET", False, "?id=1&@context=x", {}, 200, id="a query string"),
        pytest.param("GET", False, "", {"Accept": "text/turtle"}, 200, id="another format"),
        pytest.param("HEAD", False, "", {}, 405, id="HEAD"),
        pytest.param("POST", False, "", {}, 405, id="POST"),
        pytest.param("GET", True, "", {}, 404, id="under a tenant"),
    ],
)
async def test_the_address_answers_as_that_of_rest_s_context_and_stays_the_same(
    method: str, under_tenant: bool, query: str, headers: dict[str, str], status: int
) -> None:
    async with library() as scene:
        before = await published(scene)
        prefix = scene.tenant if under_tenant else ""
        answer, rest = [
            await scene.http.request(method, f"{prefix}/{name}{query}", headers=headers)
            for name in ("graphql-context.jsonld", "context.jsonld")
        ]
        assert (answer.status_code, rest.status_code) == (status, status)
        assert await published(scene) == before, "no request changes it for the next"
    if status == 200:
        assert answer.json() == {"@context": before}, "the one document"


def iris_of(context: dict[str, Any]) -> set[str]:
    """The IRI of each term, those of the scoped contexts too."""

    def full(iri: str) -> str:
        prefix, colon, local = iri.partition(":")
        if not colon:
            return f"{context['@vocab']}{iri}"
        known = context.get(prefix, f"{prefix}:")
        return f"{known['@id'] if isinstance(known, dict) else known}{local}"

    def each(terms: dict[str, Any]) -> set[str]:
        meanings = [meaning for meaning in terms.values() if isinstance(meaning, dict)]
        found = {full(m["@id"]) for m in meanings if not m.get("@id", "@").startswith("@")}
        return found.union(*(each(meaning.get("@context", {})) for meaning in meanings))

    return each(context)


@pytest.mark.spec("rp-graphql-surface", CONTEXT)
def test_the_context_names_no_iri_that_rest_s_context_does_not() -> None:
    named = iris_of(TOY_CONTEXT)
    assert {str(BIBO.Book), str(BIBO.isbn)} <= named, "the premise: a class and a slot are named"
    assert named <= iris_of(TOY.documents.context)
