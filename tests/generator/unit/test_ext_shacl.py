"""Golden test and behaviour of the gen-shacl extension (PD-7, PD-24, PD-25)."""

from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, RDF, SH

from rdf_persistence_generation.extensions.shacl import render
from rdf_persistence_generation.steps.order import SHAPES_STEP

from .golden import assert_matches_toy, run_toy

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)

RP = "https://meaningfy.ws/ns/rdf-persistence#"
BOOKKEEPING = {
    URIRef(f"{RP}version"),
    DCTERMS.created,
    DCTERMS.modified,
    DCTERMS.creator,
    DCTERMS.contributor,
}
LIB = "https://example.org/ns/library#"


@pytest.fixture(scope="module")
def shapes(generated_toy: Path) -> Graph:
    return Graph().parse(generated_toy / "shapes.ttl")


def ignored(shapes: Graph, shape: str) -> set[URIRef]:
    node = shapes.value(URIRef(shape), SH.ignoredProperties)
    return set(Collection(shapes, node))  # type: ignore[arg-type]


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_the_toy_shapes_equal_the_committed_tree(tmp_path: Path) -> None:
    assert_matches_toy(run_toy(SHAPES_STEP, tmp_path), "domain/generated/shapes.ttl")


def test_shapes_are_written_next_to_the_python_output(generated_toy: Path) -> None:
    assert (generated_toy / "library.py").is_file(), "the Python output sits in the same folder"
    assert (generated_toy / "shapes.ttl").is_file(), "the shapes sit next to the Python output"


@pytest.mark.parametrize("shape", ["Chapter", "Book", "Library", "LibraryAccess"])
def test_a_closed_shape_ignores_the_bookkeeping_predicates(shapes: Graph, shape: str) -> None:
    assert ignored(shapes, f"{LIB}{shape}") >= BOOKKEEPING, f"{shape} must ignore the bookkeeping"


def test_the_ignored_list_keeps_the_type_predicate(shapes: Graph) -> None:
    assert RDF.type in ignored(shapes, f"{LIB}Chapter"), "rdf:type must stay ignored"


@pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)
@pytest.mark.spec("rp-generation", "The identifier slot is never a property")
def test_the_identifier_slot_gives_no_property_shape(shapes: Graph) -> None:
    """#277: the identifier is the node's IRI, never a triple, so no property asks for one."""
    iri_paths = [
        shapes.value(prop, SH.path)
        for prop in shapes.subjects(SH.nodeKind, SH.IRI)
        if (prop, SH.path, DCTERMS.identifier) in shapes
    ]
    assert not iri_paths, "a property shape on dcterms:identifier asks for an IRI"
    template = URIRef(f"{LIB}Template")
    on_identifier = [
        p
        for p in shapes.objects(template, SH.property)
        if (p, SH.path, DCTERMS.identifier) in shapes
    ]
    assert len(on_identifier) == 1, "the business identifier keeps its own property shape"


def test_the_application_slot_named_like_an_internal_one_keeps_its_iri(shapes: Graph) -> None:
    """#278: the toy's own ``version`` is on dcat:version, never on the toolkit's rp:version."""
    template = URIRef(f"{LIB}Template")
    paths = {shapes.value(p, SH.path) for p in shapes.objects(template, SH.property)}
    assert URIRef("http://www.w3.org/ns/dcat#version") in paths, "the module's version"
    assert URIRef(f"{RP}version") not in paths, "the toolkit's internal version"


def test_a_mixin_shape_is_left_open_and_without_bookkeeping(shapes: Graph) -> None:
    mixin = URIRef(f"{RP}AggregateRoot")
    assert not BOOKKEEPING & ignored(shapes, str(mixin)), "an open shape needs no ignored list"


SHARED = """
id: https://example.org/ns/shared
name: shared
title: Shared
description: Two classes sharing one class_uri.
prefixes: {s: "https://example.org/ns/s#", linkml: "https://w3id.org/linkml/"}
default_prefix: s
default_range: string
imports: [linkml:types]
classes:
  Base:
    title: Base
    description: A base class.
    class_uri: s:Thing
  Narrow:
    title: Narrow
    description: A subclass with the same class_uri.
    is_a: Base
    class_uri: s:Thing
"""


@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
def test_two_classes_sharing_a_class_uri_get_two_shapes(tmp_path: Path) -> None:
    path = tmp_path / "shared.yaml"
    path.write_text(SHARED, encoding="utf-8")
    graph = Graph().parse(data=render(path)[0].text, format="turtle")
    thing = URIRef("https://example.org/ns/s#Thing")
    expected = {URIRef("https://example.org/ns/s#Base"), URIRef("https://example.org/ns/s#Narrow")}
    assert set(graph.subjects(SH.targetClass, thing)) == expected, (
        "each class needs a shape of its own"
    )


def test_a_slot_that_refers_to_another_aggregate_is_not_checked_for_a_class(shapes: Graph) -> None:
    path = URIRef("http://schema.org/exampleOfWork")
    prop = next(
        p for p in shapes.objects(URIRef(f"{LIB}Scan"), SH.property) if (p, SH.path, path) in shapes
    )
    assert (prop, SH.node, None) not in shapes, "a reference must not require the target's triples"
    assert (prop, SH["class"], None) not in shapes, "a reference must not require the target's type"
    assert (prop, SH.nodeKind, SH.IRI) in shapes, "a reference is still an IRI"


def test_an_owned_part_is_checked_against_its_own_shape(shapes: Graph) -> None:
    path = URIRef(f"{LIB}chapter")
    prop = next(
        p for p in shapes.objects(URIRef(f"{LIB}Book"), SH.property) if (p, SH.path, path) in shapes
    )
    assert (prop, SH.node, URIRef(f"{LIB}Chapter")) in shapes, (
        "an owned part must conform to its shape"
    )


IDENTIFIED = """
id: https://example.org/ns/identified
name: identified
title: Identified
description: One class with an identifier and one without.
prefixes: {s: "https://example.org/ns/s#", linkml: "https://w3id.org/linkml/"}
default_prefix: s
default_range: string
imports: [linkml:types]
classes:
  Named:
    title: Named
    description: An object identified by its IRI.
    slots: [id, note, hidden]
  Anonymous:
    title: Anonymous
    description: An object that has no identifier, a blank node.
    slots: [note]
slots:
  id:
    title: Identifier
    description: The IRI.
    range: uri
    identifier: true
  note:
    title: Note
    description: A note.
  hidden:
    title: Hidden
    description: Written by the toolkit, never by a client.
    required: true
    annotations: {internal: true}
"""


@pytest.fixture(scope="module")
def identified_shapes(tmp_path_factory: pytest.TempPathFactory) -> Graph:
    path = tmp_path_factory.mktemp("identified") / "identified.yaml"
    path.write_text(IDENTIFIED, encoding="utf-8")
    return Graph().parse(data=render(path)[0].text, format="turtle")


def test_the_shape_of_an_identified_class_requires_an_iri_node(identified_shapes: Graph) -> None:
    shape = URIRef("https://example.org/ns/s#Named")
    assert (shape, SH.nodeKind, SH.IRI) in identified_shapes, "a node with an identifier is an IRI"


def test_the_shape_of_a_class_without_an_identifier_has_no_node_kind(
    identified_shapes: Graph,
) -> None:
    shape = URIRef("https://example.org/ns/s#Anonymous")
    assert (shape, SH.nodeKind, None) not in identified_shapes, "a blank node is allowed"


def test_an_internal_slot_is_optional_in_the_shape_though_the_class_requires_it(
    identified_shapes: Graph,
) -> None:
    path = URIRef("https://example.org/ns/s#hidden")
    shape = URIRef("https://example.org/ns/s#Named")
    (prop,) = [
        p
        for p in identified_shapes.objects(shape, SH.property)
        if (p, SH.path, path) in identified_shapes
    ]
    assert (prop, SH.minCount, None) not in identified_shapes, (
        "the toolkit writes it, not the client"
    )
    assert (prop, SH.maxCount, None) in identified_shapes, "the rest of the property stays"


EXTENDED = """
id: https://example.org/ns/rev
name: rev
title: Rev
description: A schema with a declared extension of Comment.
prefixes: {ex: "https://example.org/ns/rev#", oa: "http://www.w3.org/ns/oa#", linkml: "https://w3id.org/linkml/"}
default_prefix: ex
default_range: string
imports: [linkml:types, rdf_persistence/model/rp_discussion]
classes:
  ReviewComment:
    title: Review comment
    description: A comment with a severity.
    is_a: Comment
    class_uri: oa:Annotation
    annotations: {rp_extends: Comment}
    slots: [severity]
slots:
  severity:
    title: Severity
    description: How bad.
    slot_uri: ex:severity
"""
OA = "http://www.w3.org/ns/oa#"
SEVERITY = URIRef("https://example.org/ns/rev#severity")


def rendered(tmp_path: Path, text: str) -> Graph:
    path = tmp_path / "rev.yaml"
    path.write_text(text, encoding="utf-8")
    return Graph().parse(data=render(path)[0].text, format="turtle")


def annotation_shapes(graph: Graph) -> list:
    return list(graph.subjects(SH.targetClass, URIRef(f"{OA}Annotation")))


@pytest.fixture(scope="module")
def extended_shapes(tmp_path_factory: pytest.TempPathFactory) -> Graph:
    return rendered(tmp_path_factory.mktemp("extended"), EXTENDED)


@pytest.mark.spec(
    "rp-generation",
    "An extension's shape stands in for its toolkit class's",
    "one shape for the annotation",
)
def test_an_extension_is_the_one_closed_shape_of_its_toolkit_class_iri(
    extended_shapes: Graph,
) -> None:
    (shape,) = annotation_shapes(extended_shapes)
    assert shape == URIRef("https://example.org/ns/rev#ReviewComment"), "the extension stands in"
    assert (shape, SH.closed, Literal(True)) in extended_shapes, "the shape is closed"
    paths = {extended_shapes.value(p, SH.path) for p in extended_shapes.objects(shape, SH.property)}
    assert {SEVERITY, URIRef(f"{OA}bodyValue")} <= paths, "its own and inherited properties"


@pytest.mark.spec(
    "rp-generation",
    "An extension's shape stands in for its toolkit class's",
    "one shape for the annotation",
)
def test_a_comment_graph_with_the_extension_slot_conforms(extended_shapes: Graph) -> None:
    node = URIRef("https://example.org/data/c1")
    data = Graph()
    data.add((node, RDF.type, URIRef(f"{OA}Annotation")))
    data.add((node, URIRef(f"{OA}bodyValue"), Literal("text")))
    data.add((node, URIRef(f"{OA}hasTarget"), URIRef("https://example.org/data/b1")))
    data.add((node, URIRef(f"{OA}motivatedBy"), URIRef(f"{OA}commenting")))
    data.add((node, SEVERITY, Literal("high")))
    conforms, _, report = validate(data, shacl_graph=extended_shapes)
    assert conforms, report


@pytest.mark.spec(
    "rp-generation",
    "An extension's shape stands in for its toolkit class's",
    "one shape for the annotation",
)
def test_a_schema_without_the_declaration_keeps_the_toolkit_class_shape(tmp_path: Path) -> None:
    graph = rendered(tmp_path, EXTENDED.replace("annotations: {rp_extends: Comment}", ""))
    assert URIRef(f"{RP}Comment") in annotation_shapes(graph), "Comment keeps its shape"
