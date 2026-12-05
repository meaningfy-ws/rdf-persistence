"""Golden test and behaviour of the gen-shacl extension (PD-7, PD-24, PD-25)."""

from pathlib import Path

import pytest
from linkml.generators.shaclgen import ShaclGenerator
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, RDF, RDFS, SH

from rdf_persistence_generation.extensions.shacl import render
from rdf_persistence_generation.steps import SHAPES_STEP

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


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "a slot group")
def test_the_stock_generator_numbers_a_property_shape_by_its_slot_index(tmp_path: Path) -> None:
    """The extension finds a slot's shape by this numbering (`property_shapes`); a change must fail here."""
    path = tmp_path / "identified.yaml"
    path.write_text(IDENTIFIED, encoding="utf-8")
    stock = ShaclGenerator(str(path))
    graph = stock.as_graph()
    for cls in stock.schemaview.all_classes().values():
        shape = URIRef(stock.schemaview.get_uri(cls, expand=True, native=True))
        by_order = {
            int(str(o)): p
            for p in graph.objects(shape, SH.property)
            for o in graph.objects(p, SH.order)
        }
        for index, slot in enumerate(stock.schemaview.class_induced_slots(cls.name)):
            path_iri = URIRef(stock.schemaview.get_uri(slot, expand=True))
            assert (by_order[index], SH.path, path_iri) in graph, (
                f"{cls.name}: the shape numbered {index} is not the path of slot {slot.name}"
            )


def test_the_shape_of_an_identified_class_requires_an_iri_node(identified_shapes: Graph) -> None:
    shape = URIRef("https://example.org/ns/s#Named")
    assert (shape, SH.nodeKind, SH.IRI) in identified_shapes, "a node with an identifier is an IRI"


def test_the_shape_of_a_class_without_an_identifier_has_no_node_kind(
    identified_shapes: Graph,
) -> None:
    shape = URIRef("https://example.org/ns/s#Anonymous")
    assert (shape, SH.nodeKind, None) not in identified_shapes, "a blank node is allowed"


HINTED = """
id: https://example.org/ns/hinted
name: hinted
title: Hinted
description: One class with slots in groups, filled by the toolkit and with widgets.
prefixes: {s: "https://example.org/ns/s#", linkml: "https://w3id.org/linkml/"}
default_prefix: s
default_range: string
imports: [linkml:types]
classes:
  Book:
    title: Book
    description: A book.
    slots: [title, isbn, filled, plain, audit]
    annotations: {rp_derived: audit}
  Ebook:
    title: Ebook
    description: A book read on a screen; its derived slot comes from Book.
    is_a: Book
slots:
  identity:
    title: Identity
    description: The group of the identifying slots.
    is_grouping_slot: true
    rank: 1
  loose:
    title: Loose
    description: A group without a rank.
    is_grouping_slot: true
  title:
    title: Title
    description: The title.
    slot_group: identity
    annotations: {rp_editor: textArea, rp_viewer: html}
  isbn:
    title: ISBN
    description: The number.
    slot_group: identity
  filled:
    title: Filled
    description: Written by the toolkit.
    slot_group: loose
    annotations: {toolkit_filled: true}
  plain:
    title: Plain
    description: A slot with no hint.
  audit:
    title: Audit
    description: Derived by a write transformer.
"""
S = "https://example.org/ns/s#"
SHUI = "http://www.w3.org/ns/shacl-ui/"


@pytest.fixture(scope="module")
def hinted(tmp_path_factory: pytest.TempPathFactory) -> Graph:
    path = tmp_path_factory.mktemp("hinted") / "hinted.yaml"
    path.write_text(HINTED, encoding="utf-8")
    return Graph().parse(data=render(path)[0].text, format="turtle")


def prop_of(graph: Graph, slot: str, klass: str = "Book") -> BNode:
    path = URIRef(f"{S}{slot}")
    (prop,) = [
        p for p in graph.objects(URIRef(f"{S}{klass}"), SH.property) if (p, SH.path, path) in graph
    ]
    return prop  # type: ignore[return-value]


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "a slot group")
def test_the_slots_of_a_group_point_at_one_labelled_and_ordered_property_group(
    hinted: Graph,
) -> None:
    group = URIRef(f"{S}groups/identity")
    for slot in ("title", "isbn"):
        assert (prop_of(hinted, slot), SH.group, group) in hinted, f"{slot} must be in the group"
    assert set(hinted.subjects(RDF.type, SH.PropertyGroup)) >= {group}, "the group is declared"
    assert list(hinted.subjects(RDF.type, SH.PropertyGroup)).count(group) == 1, "once"
    assert list(hinted.objects(group, RDFS.label)) == [Literal("Identity")], "its title"
    assert list(hinted.objects(group, SH.order)) == [Literal(1)], "its rank"


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "a slot group")
def test_a_group_without_a_rank_has_no_order(hinted: Graph) -> None:
    group = URIRef(f"{S}groups/loose")
    assert (group, RDF.type, SH.PropertyGroup) in hinted, "the group is declared"
    assert (group, SH.order, None) not in hinted, "no rank, no sh:order"


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "a derived slot")
@pytest.mark.parametrize(
    ("klass", "slot", "read_only"),
    [
        ("Book", "audit", True),
        ("Book", "filled", True),
        ("Book", "plain", False),
        ("Ebook", "audit", True),
    ],
    ids=["derived", "toolkit-filled", "neither", "derived through an is_a ancestor"],
)
def test_a_derived_or_toolkit_filled_slot_is_read_only(
    hinted: Graph, klass: str, slot: str, read_only: bool
) -> None:
    held = (prop_of(hinted, slot, klass), URIRef(f"{SHUI}readOnly"), Literal(True)) in hinted
    assert held is read_only, f"{klass}.{slot}: read-only must be {read_only}"


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "an editor and a viewer")
def test_an_editor_and_a_viewer_annotation_give_the_terms_of_the_table(hinted: Graph) -> None:
    prop = prop_of(hinted, "title")
    assert (prop, URIRef(f"{SHUI}editor"), URIRef(f"{SHUI}TextAreaEditor")) in hinted, "editor"
    assert (prop, URIRef(f"{SHUI}viewer"), URIRef(f"{SHUI}HTMLViewer")) in hinted, "viewer"


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "a slot group")
def test_a_slot_with_no_group_or_annotation_gets_no_hint_triple(hinted: Graph) -> None:
    prop = prop_of(hinted, "plain")
    hints = {SH.group, URIRef(f"{SHUI}readOnly"), URIRef(f"{SHUI}editor"), URIRef(f"{SHUI}viewer")}
    assert not hints & set(hinted.predicates(prop)), "a plain slot must carry no hint"


def _without_hints(shapes: Graph) -> Graph:
    """The same shapes with every form-hint triple removed: ``shui:`` predicates, ``sh:group``, the groups."""
    groups = set(shapes.subjects(RDF.type, SH.PropertyGroup))
    bare = Graph()
    for s, p, o in shapes:
        if s in groups or p == SH.group or str(p).startswith(SHUI):
            continue
        bare.add((s, p, o))
    return bare


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "validation unchanged")
@pytest.mark.parametrize(
    ("body", "conforms"),
    [
        (f'<{S}b1> a <{S}Book> ; <{S}title> "A title" .', True),
        (f"<{S}b1> a <{S}Book> ; <{S}title> 5 .", False),
    ],
    ids=["a valid body", "an invalid body"],
)
def test_the_hints_leave_the_validation_of_a_body_unchanged(
    hinted: Graph, body: str, conforms: bool
) -> None:
    from pyshacl import validate

    data = Graph().parse(data=body, format="turtle")
    bare = _without_hints(hinted)
    assert len(bare) < len(hinted), "the hints were there to remove"

    with_hints = validate(data, shacl_graph=hinted, inference="none")[0]
    without_hints = validate(data, shacl_graph=bare, inference="none")[0]

    assert without_hints is conforms, "the shapes before the hints give the expected verdict"
    assert with_hints is without_hints, "the shapes with the hints give the same verdict"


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
