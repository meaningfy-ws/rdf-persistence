"""The summary and lookup slots a class marks, read from ``rp_summary`` and ``rp_lookup`` (catalogue-port D-5)."""

import shutil
from pathlib import Path

import pytest

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_structure import label_slots
from rdf_persistence.schema.services.served_structure import (
    lookup_slots,
    search_slots,
    summary_slots,
)

pytestmark = pytest.mark.spec(
    "rp-metamodel", "A class marks its summary and lookup slots", confidence="medium"
)

TOY = Path(__file__).parents[2] / "fixtures" / "library" / "library.yaml"
VIEW = load_schema(TOY)


def _names(slots: list) -> list[str]:
    return [str(slot.name) for slot in slots]


@pytest.mark.spec("rp-metamodel", "A class marks its summary and lookup slots")
@pytest.mark.parametrize(
    ("cls", "summary", "lookup"),
    [
        ("Author", ["id", "label"], ["label"]),
        ("Loan", ["id", "lends", "description"], ["label"]),
        ("Magazine", ["id", "description"], ["label"]),
        ("SpecialIssue", ["id", "description"], ["label"]),
        ("Pamphlet", ["id", "label"], ["label", "description"]),
        ("Term", ["id", "term_labels", "label"], ["term_labels", "label", "definition"]),
    ],
    ids=["default", "marked", "marked-in-one-class", "inherited", "lookup-adds", "lang-string"],
)
def test_the_marks_of_a_class_give_its_summary_and_lookup_slots(
    cls: str, summary: list[str], lookup: list[str]
) -> None:
    """Spec "A class marks its summary and lookup slots": the six scenarios that read the marks."""
    element = VIEW.get_class(cls)
    assert _names(summary_slots(VIEW, element)) == summary, f"{cls} summary slots"
    assert _names(lookup_slots(VIEW, element)) == lookup, f"{cls} lookup slots"


SUBBOOK = """
id: https://example.org/ns/subbook
name: subbook
title: Sub book
description: A subclass of Book with no mark of its own.
prefixes: {s: "https://example.org/ns/s#", linkml: "https://w3id.org/linkml/"}
default_prefix: s
default_range: string
imports: [linkml:types, library]
classes:
  Paperback:
    title: Paperback
    description: A paperback.
    is_a: Book
"""


ADDS = pytest.mark.spec(
    "rp-metamodel",
    "A class marks its search slots",
    "a mark adds a search slot to the lookup slots",
)
NO_MARK = pytest.mark.spec("rp-metamodel", "A class marks its search slots", "no mark")


def _check_search_slots(cls: str, search: list[str], lookup: list[str]) -> None:
    element = VIEW.get_class(cls)
    assert _names(search_slots(VIEW, element)) == search, f"{cls} search slots"
    assert _names(lookup_slots(VIEW, element)) == lookup, f"{cls} lookup slots"


@ADDS
@pytest.mark.parametrize(
    ("cls", "search", "lookup"),
    [
        ("Book", ["label", "description"], ["label"]),
        ("Pamphlet", ["label", "description"], ["label", "description"]),
    ],
    ids=["mark-adds", "lookup-mark-once"],
)
def test_a_mark_adds_to_the_lookup_slots_once(
    cls: str, search: list[str], lookup: list[str]
) -> None:
    """TC-1.1-7, TC-1.1-8."""
    _check_search_slots(cls, search, lookup)


@NO_MARK
def test_no_mark_adds_nothing_to_the_lookup_slots() -> None:
    """TC-1.1-9."""
    _check_search_slots("Author", ["label"], ["label"])


@ADDS
def test_a_subclass_inherits_the_search_marks_of_its_parent(tmp_path: Path) -> None:
    """TC-1.1-10: a subclass of Book with no mark of its own searches ``description``."""
    shutil.copytree(
        TOY.parent,
        tmp_path / "library",
        ignore=shutil.ignore_patterns(
            "domain", "golden", "services", "web", "values", "migrations"
        ),
    )
    path = tmp_path / "library" / "paperback.yaml"
    path.write_text(SUBBOOK.replace("[linkml:types, library]", "[linkml:types, books]"))
    view = load_schema(path)
    assert "description" in _names(search_slots(view, view.get_class("Paperback"))), (
        "the subclass inherits the mark"
    )


LABELS = """
id: https://example.org/ns/labels
name: labels
title: Labels
description: A class with three label slots, declared out of order.
prefixes: {l: "https://example.org/ns/l#", linkml: "https://w3id.org/linkml/", rdfs: "http://www.w3.org/2000/01/rdf-schema#"}
default_prefix: l
default_range: string
imports: [linkml:types, rdf_persistence/model/rp_core]
classes:
  Item:
    title: Item
    description: An item.
    slots: [b_label, a_label, c_lang]
slots:
  b_label: {title: B, description: A label., slot_uri: "rdfs:label"}
  a_label: {title: A, description: A label., slot_uri: "rdfs:label"}
  c_lang: {title: C, description: A language-string label., slot_uri: "rdfs:label", range: lang_string}
"""


@pytest.mark.parametrize(
    ("cls", "expected"),
    [("Term", ["term_labels", "label"]), ("Book", ["label"])],
    ids=["language-string-first", "one-label"],
)
def test_the_label_slots_of_the_toy_put_a_language_string_first(
    cls: str, expected: list[str]
) -> None:
    """D-36: the label slots, language string first."""
    assert _names(label_slots(VIEW, VIEW.get_class(cls))) == expected, f"{cls} label slots"


def test_the_label_slots_are_ordered_language_string_first_then_by_name(tmp_path: Path) -> None:
    """D-36 amends D-7: of several label slots the language-string one leads, then the names."""
    path = tmp_path / "labels.yaml"
    path.write_text(LABELS)
    view = load_schema(path)
    assert _names(label_slots(view, view.get_class("Item"))) == ["c_lang", "a_label", "b_label"]
