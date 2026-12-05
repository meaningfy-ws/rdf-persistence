"""The links of dependence a schema declares, read from its view (dependent-aggregates PD-2, D-6)."""

from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import DependenceLink
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_structure import (
    concrete_class_names,
    dependence_links,
    inherited_pointer,
    own_pointer,
)
from rdf_persistence.schema.services.served_structure import whole_class_iris
from rdf_persistence_generation.schema_reading import pointer_of

R = "https://example.org/ns/r#"

HEAD = """
id: https://example.org/ns/dependence
name: dependence
title: Dependence
description: Roots that depend on other roots.
prefixes: {r: "https://example.org/ns/r#", linkml: "https://w3id.org/linkml/"}
default_prefix: r
default_range: string
imports: [linkml:types, rdf_persistence/model/rp_core]
"""

WHOLES = """
classes:
  Shelf:
    title: Shelf
    description: A whole.
    mixins: [AggregateRoot]
    annotations: {rp_path: shelves}
  BigShelf:
    title: Big shelf
    description: A kind of whole.
    is_a: Shelf
    annotations: {rp_path: big-shelves}
"""

SLOTS = """
slots:
  shelf: {title: Shelf, description: The whole., range: Shelf, required: true}
  subject: {title: Subject, description: The whole., range: Shelf, required: true}
"""

CONCRETE_PART = (
    HEAD
    + WHOLES
    + """
  Audit:
    title: Audit
    description: A part, annotated itself.
    mixins: [AggregateRoot]
    slots: [shelf]
    annotations: {rp_path: audits, rp_dependent_on: shelf}
  Plain:
    title: Plain
    description: A root that depends on nothing.
    mixins: [AggregateRoot]
    annotations: {rp_path: plains}
"""
    + SLOTS
)

ABSTRACT_BASE = (
    HEAD
    + WHOLES
    + """
  Note:
    title: Note
    description: An abstract base of parts.
    abstract: true
    mixins: [AggregateRoot]
    slots: [subject]
    annotations: {rp_dependent_on: subject}
  Memo:
    title: Memo
    description: A part.
    is_a: Note
    annotations: {rp_path: memos}
  Remark:
    title: Remark
    description: Another part.
    is_a: Note
    annotations: {rp_path: remarks}
"""
    + SLOTS
)

CONCRETE_ROOT = (
    HEAD
    + WHOLES
    + """
  Output:
    title: Output
    description: A part, annotated itself.
    mixins: [AggregateRoot]
    slots: [shelf]
    annotations: {rp_path: outputs, rp_dependent_on: shelf}
  Metric:
    title: Metric
    description: A subclass of a part.
    is_a: Output
    annotations: {rp_path: metrics}
"""
    + SLOTS
)

MIXED_IN = (
    HEAD
    + WHOLES
    + """
  Tagged:
    title: Tagged
    description: A mixin that carries the annotation.
    mixin: true
    slots: [shelf]
    annotations: {rp_dependent_on: shelf}
  Memo:
    title: Memo
    description: A root that mixes Tagged in.
    mixins: [AggregateRoot, Tagged]
    annotations: {rp_path: memos}
"""
    + SLOTS
)


def links_of(tmp_path: Path, schema: str) -> list[DependenceLink]:
    path = tmp_path / "dependence.yaml"
    path.write_text(schema, encoding="utf-8")
    return dependence_links(load_schema(path))


def test_dependence_links_read_the_annotation_and_subclasses(tmp_path: Path) -> None:
    assert links_of(tmp_path, CONCRETE_PART) == [
        DependenceLink(
            part_classes=[f"{R}Audit"],
            pointer=f"{R}shelf",
            whole_classes=[f"{R}BigShelf", f"{R}Shelf"],
        )
    ], (
        "PD-2: one link for Audit; the whole is its range and the concrete subclasses of it; Plain has none"
    )


def test_an_abstract_annotated_base_gives_one_link_with_its_concrete_subclasses(
    tmp_path: Path,
) -> None:
    assert links_of(tmp_path, ABSTRACT_BASE) == [
        DependenceLink(
            part_classes=[f"{R}Memo", f"{R}Remark"],
            pointer=f"{R}subject",
            whole_classes=[f"{R}BigShelf", f"{R}Shelf"],
        )
    ], "PD-2: the abstract Note is no part itself; one link lists Memo and Remark, sorted"


def test_a_concrete_subclass_of_an_annotated_root_is_a_part_of_the_same_link(
    tmp_path: Path,
) -> None:
    assert links_of(tmp_path, CONCRETE_ROOT) == [
        DependenceLink(
            part_classes=[f"{R}Metric", f"{R}Output"],
            pointer=f"{R}shelf",
            whole_classes=[f"{R}BigShelf", f"{R}Shelf"],
        )
    ], "PD-2: Metric is dependent through its is_a ancestor; one link lists both classes"


def test_the_annotation_of_a_mixin_gives_no_link(tmp_path: Path) -> None:
    assert links_of(tmp_path, MIXED_IN) == [], (
        "PD-2: a mixin's annotation does not count; Memo only mixes Tagged in"
    )


def view_of(tmp_path: Path, schema: str) -> SchemaView:
    path = tmp_path / "dependence.yaml"
    path.write_text(schema, encoding="utf-8")
    return load_schema(path)


@pytest.mark.parametrize(
    ("schema", "name", "expected"),
    [
        (ABSTRACT_BASE, "Note", ["Memo", "Remark"]),
        (ABSTRACT_BASE, "Memo", ["Memo"]),
        (CONCRETE_ROOT, "Output", ["Metric", "Output"]),
        (MIXED_IN, "Tagged", []),
    ],
    ids=["abstract-gives-subclasses", "concrete-leaf", "concrete-with-subclass", "mixin-has-none"],
)
def test_concrete_class_names(tmp_path: Path, schema: str, name: str, expected: list[str]) -> None:
    assert concrete_class_names(view_of(tmp_path, schema), name) == expected, (
        "PD-4: the concrete classes of the name and its is_a descendants, sorted; abstract and mixin left out"
    )


@pytest.mark.parametrize(
    ("schema", "name", "own", "inherited", "pointer"),
    [
        (CONCRETE_PART, "Audit", "shelf", None, "shelf"),
        (ABSTRACT_BASE, "Note", "subject", None, "subject"),
        (ABSTRACT_BASE, "Memo", None, "subject", "subject"),
        (CONCRETE_ROOT, "Metric", None, "shelf", "shelf"),
        (CONCRETE_PART, "Plain", None, None, None),
        (MIXED_IN, "Memo", None, None, None),
    ],
    ids=["own", "abstract-base", "inherited", "subclass-of-part", "none", "mixin-not-counted"],
)
def test_the_pointer_helpers(
    tmp_path: Path,
    schema: str,
    name: str,
    own: str | None,
    inherited: str | None,
    pointer: str | None,
) -> None:
    view = view_of(tmp_path, schema)
    assert own_pointer(view, name) == own, "PD-4: own_pointer is the class's own annotation"
    assert inherited_pointer(view, name) == inherited, (
        "PD-4: inherited_pointer is the one of the is_a ancestors, the class left out"
    )
    assert pointer_of(view, name) == pointer, (
        "PD-4: pointer_of is the first of the is_a chain; a mixin does not count"
    )


@pytest.mark.parametrize(
    ("links", "expected"),
    [
        ([], frozenset()),
        (
            [
                DependenceLink(part_classes=["p1"], pointer="x", whole_classes=["a", "b"]),
                DependenceLink(part_classes=["p2"], pointer="y", whole_classes=["b", "c"]),
            ],
            frozenset({"a", "b", "c"}),
        ),
    ],
    ids=["no-links-no-wholes", "union-of-whole-classes"],
)
def test_whole_class_iris(links: list[DependenceLink], expected: frozenset[str]) -> None:
    assert whole_class_iris(links) == expected, (
        "PD-4: the union of the whole classes of every link; a part class is no whole"
    )
