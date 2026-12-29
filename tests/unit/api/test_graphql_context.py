"""The JSON-LD context of the GraphQL names: what an object of an answer says in RDF (graphql-rest-coverage D-15)."""

import importlib
import sys
from typing import Any

import pytest
from pyld import jsonld
from rdflib import Graph
from rdflib.compare import isomorphic

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.graphql_context import graphql_context
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.persistence.services.jsonld import LOADER
from tests.measures import generate_measures
from tests.toy_service import ToyService
from tests.unit.api.transition_scene import library_with

CONTEXT = "The service publishes a JSON-LD context for the GraphQL names"

# Two slots with one GraphQL name (``ilk``), one with a datatype in one class only (``seen``),
# and a class and a slot that state their GraphQL names.
NAMES = """
id: https://example.org/ns/names
name: names
title: Names
description: Two classes that share the names of their GraphQL fields.
prefixes:
  n: https://example.org/ns/names#
  linkml: https://w3id.org/linkml/
  rp: https://meaningfy.ws/ns/rdf-persistence#
default_prefix: n
default_range: string
imports: [linkml:types, rdf_persistence/model/rp_core, rdf_persistence/model/rp_annotations]
annotations: {module_kind: domain}
classes:
  Alpha:
    title: Alpha
    description: The class whose slots are as declared.
    class_uri: n:Alpha
    mixins: [AggregateRoot, Described]
    slots: [alpha_ilk, seen, extent]
    annotations: {rp_path: alphas, database: tenant}
  Beta:
    title: Beta
    description: The class that uses a slot differently.
    class_uri: n:Beta
    mixins: [AggregateRoot, Described]
    slots: [beta_ilk, seen]
    slot_usage:
      seen: {range: date}
    annotations: {rp_path: betas, database: tenant, rp_graphql_name: Second}
slots:
  alpha_ilk:
    title: Alpha ilk
    description: The ilk of an Alpha.
    slot_uri: n:alphaIlk
    annotations: {rp_graphql_name: ilk}
  beta_ilk:
    title: Beta ilk
    description: The ilk of a Beta.
    slot_uri: n:betaIlk
    annotations: {rp_graphql_name: ilk}
  seen: {title: Seen, description: When it was seen., slot_uri: "n:seen"}
  extent:
    title: Extent
    description: How long it is.
    slot_uri: n:pages
    annotations: {rp_graphql_name: pageCount}
"""

PREFIXES = """
@prefix adms: <http://www.w3.org/ns/adms#> .
@prefix bibo: <http://purl.org/ontology/bibo/> .
@prefix ex: <https://example.org/> .
@prefix lib: <https://example.org/ns/library#> .
@prefix n: <https://example.org/ns/names#> .
@prefix review: <https://example.org/ns/library/workflows/review/> .
@prefix schema: <http://schema.org/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""
IRI = "https://example.org/1"
OTHER = "https://example.org/2"
BOOK = {"id": IRI, "__typename": "Book"}


def context_of(kit: ServiceKit) -> dict[str, Any]:
    return graphql_context(kit, build_schema(kit))


@pytest.fixture(scope="module")
def library() -> dict[str, Any]:
    """The context of the toy library."""
    return context_of(ToyService().kit)


@pytest.fixture(scope="module")
def names(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """The context of a service whose model is the toy library's with ``NAMES``, generated."""
    root = tmp_path_factory.mktemp("graphql_context")
    folder = library_with(root).parent.rename(root / "ms")  # the package the measures project names
    (folder / "names.yaml").write_text(NAMES)
    text = (folder / "library.yaml").read_text().replace("  - scans\n", "  - scans\n  - names\n")
    schema, _ = generate_measures(folder, text)
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(root))
        try:
            package = importlib.import_module("ms.domain.generated")
            return context_of(ToyService(schema=schema, package=package).kit)
        finally:  # other tests generate a package of this name
            for module in [m for m in sys.modules if m == "ms" or m.startswith("ms.")]:
                del sys.modules[module]


def assert_says(context: dict[str, Any], answered: dict[str, Any], turtle: str) -> None:
    """``answered``, read with ``context`` and nothing loaded, gives the triples of ``turtle`` and no other."""
    quads = jsonld.to_rdf(
        {"@context": context, **answered}, {**LOADER, "format": "application/n-quads"}
    )
    read = Graph().parse(data=quads, format="nt")
    assert isomorphic(read, Graph().parse(data=PREFIXES + turtle, format="turtle")), (
        f"{answered} is read as:\n{quads}"
    )


@pytest.mark.spec("rp-graphql-surface", CONTEXT)
@pytest.mark.parametrize(
    ("answered", "turtle"),
    [
        pytest.param(BOOK, "ex:1 a bibo:Book .", id="id and type name"),
        pytest.param(
            {**BOOK, "workflow_status": "review:draft"},
            "ex:1 a bibo:Book ; adms:status review:draft .",
            id="a value with a prefix",
        ),
        pytest.param(
            {**BOOK, "label": "Dune", "genre": "poetry"},
            'ex:1 a bibo:Book ; skos:prefLabel "Dune" ; schema:genre schema:Poetry .',
            id="fields under their JSON names",
        ),
        pytest.param(
            {**BOOK, "version": "7", "allowed_actions": ["read"], "held_roles": ["librarian"]},
            "ex:1 a bibo:Book .",
            id="names that are no slot",
        ),
        pytest.param(
            {"id": IRI, "__typename": "Scan", "content_url": "https://example.org/1/content"},
            "ex:1 a lib:Scan .",
            id="the address of a file's content",
        ),
        pytest.param(
            {**BOOK, "written_by": {"id": OTHER, "__typename": "Author", "label": "Ada"}},
            'ex:1 a bibo:Book ; lib:writtenBy ex:2 . ex:2 a lib:Author ; skos:prefLabel "Ada" .',
            id="a followed reference",
        ),
        pytest.param(
            {**BOOK, "written_by": {"id": OTHER, "label": "Ada"}},
            "ex:1 a bibo:Book ; lib:writtenBy ex:2 .",
            id="a followed reference with no type name",
        ),
        pytest.param(
            {**BOOK, "chapters": [{"__typename": "Chapter", "number": 1}]},
            "ex:1 a bibo:Book ; lib:chapter [ a bibo:Chapter ; bibo:chapter 1 ] .",
            id="a part",
        ),
        pytest.param({"id": IRI, "label": "Dune"}, "", id="no type name"),
    ],
)
def test_an_object_says_what_its_class_and_slots_mean(
    library: dict[str, Any], answered: dict[str, Any], turtle: str
) -> None:
    assert_says(library, answered, turtle)


@pytest.mark.spec("rp-graphql-surface", CONTEXT)
@pytest.mark.parametrize(
    ("answered", "turtle"),
    [
        pytest.param(
            {"__typename": "Alpha", "pageCount": "7"}, '[ a n:Alpha ; n:pages "7" ] .', id="stated"
        ),
        pytest.param(
            {"__typename": "Alpha", "extent": "7"}, "[ a n:Alpha ] .", id="the JSON name instead"
        ),
        pytest.param(
            {"__typename": "Alpha", "seen": "2026-01-01"},
            '[ a n:Alpha ; n:seen "2026-01-01" ] .',
            id="REST's flat definition",
        ),
        pytest.param(
            {"__typename": "Second", "seen": "2026-01-01"},
            '[ a n:Beta ; n:seen "2026-01-01"^^xsd:date ] .',
            id="REST's definition for the class",
        ),
    ],
)
def test_a_field_has_its_graphql_name_and_rest_s_definition(
    names: dict[str, Any], answered: dict[str, Any], turtle: str
) -> None:
    assert_says(names, answered, turtle)


@pytest.mark.spec("rp-graphql-surface", CONTEXT, "two classes with a field of one name")
@pytest.mark.parametrize(
    ("type_name", "turtle"),
    [
        ("Alpha", '[ a n:Alpha ; <https://example.org/ns/names#alphaIlk> "x" ] .'),
        ("Second", '[ a n:Beta ; <https://example.org/ns/names#betaIlk> "x" ] .'),
    ],
)
def test_a_field_two_classes_share_means_each_class_s_own_property(
    names: dict[str, Any], type_name: str, turtle: str
) -> None:
    assert_says(names, {"__typename": type_name, "ilk": "x"}, turtle)
