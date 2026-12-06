"""Golden test and behaviour of the form-hints extension (PD-25, PD-27)."""

from pathlib import Path

import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import to_canonical_graph
from rdflib.namespace import RDF, RDFS, SH

from rdf_persistence_generation.extensions.shacl import render

from .golden import assert_matches_golden

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)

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


def _hint_triples(shapes: Graph) -> Graph:
    """Only the form-hint triples: ``shui:`` predicates, ``sh:group``, the groups; each hinted property shape keeps its ``sh:path``."""
    groups = set(shapes.subjects(RDF.type, SH.PropertyGroup))
    hints = Graph()
    for s, p, o in shapes:
        if s in groups or p == SH.group or str(p).startswith(SHUI):
            hints.add((s, p, o))
    for s in {s for s, _, _ in hints if s not in groups}:
        for path in shapes.objects(s, SH.path):
            hints.add((s, SH.path, path))
    return hints


def _without_hints(shapes: Graph) -> Graph:
    """The same shapes with every form-hint triple removed: ``shui:`` predicates, ``sh:group``, the groups."""
    groups = set(shapes.subjects(RDF.type, SH.PropertyGroup))
    bare = Graph()
    for s, p, o in shapes:
        if s in groups or p == SH.group or str(p).startswith(SHUI):
            continue
        bare.add((s, p, o))
    return bare


def test_the_hint_triples_of_the_hinted_schema_match_the_golden_graph(
    hinted: Graph, tmp_path: Path
) -> None:
    to_canonical_graph(_hint_triples(hinted)).serialize(tmp_path / "hints.ttl", format="turtle")
    assert_matches_golden("form_hints", tmp_path)


@pytest.mark.spec("rp-generation", "The shapes carry form hints", "a slot group")
def test_the_stock_generator_numbers_a_property_shape_by_its_slot_index(tmp_path: Path) -> None:
    """The extension finds a slot's shape by this numbering (`property_shapes`); a change must fail here."""
    from linkml.generators.shaclgen import ShaclGenerator

    path = tmp_path / "hinted.yaml"
    path.write_text(HINTED, encoding="utf-8")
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
