"""The slots a class's writes derive, read from ``rp_derived`` (generic-api-client-types D-5, T5)."""

from pathlib import Path

import pytest

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_structure import derived_slots, write_form

pytestmark = pytest.mark.spec(
    "rp-generation", "A class names the slots its writes derive", confidence="medium"
)

SCHEMA = """
id: https://example.org/ns/derived
name: derived
title: Derived
description: Roots whose writes derive slots.
prefixes: {r: "https://example.org/ns/r#", linkml: "https://w3id.org/linkml/"}
default_prefix: r
default_range: string
imports: [linkml:types, rdf_persistence/model/rp_core]
classes:
  Coded:
    title: Coded
    description: A mixin that names a derived slot.
    mixin: true
    slots: [code]
    annotations: {rp_derived: code}
  Item:
    title: Item
    description: An abstract root whose writes derive two slots.
    abstract: true
    mixins: [AggregateRoot]
    slots: [code, summary]
    annotations: {rp_derived: summary code}
  Gadget:
    title: Gadget
    description: A served subclass that derives one more slot.
    is_a: Item
    mixins: [Coded]
    slots: [note]
    annotations: {rp_path: gadgets, rp_derived: note code}
  Plain:
    title: Plain
    description: A root that derives nothing, mixing in Coded.
    mixins: [AggregateRoot, Coded]
    annotations: {rp_path: plains}
slots:
  code: {title: Code, description: A code.}
  summary: {title: Summary, description: A summary.}
  note: {title: Note, description: A note.}
"""


@pytest.mark.spec(
    "rp-generation",
    "A class names the slots its writes derive",
    "a subclass carries its parent's derived slots",
)
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Item", ("code", "summary")),
        ("Gadget", ("code", "note", "summary")),
        ("Plain", ()),
    ],
    ids=["own", "inherited-by-is-a-deduplicated", "not-from-a-mixin"],
)
def test_derived_slots(tmp_path: Path, name: str, expected: tuple[str, ...]) -> None:
    path = tmp_path / "derived.yaml"
    path.write_text(SCHEMA)
    assert derived_slots(load_schema(path), name) == expected, name


def test_the_write_form_of_a_class_is_named_by_one_suffix() -> None:
    assert write_form("Book") == "BookWrite", "the one source of the suffix"
