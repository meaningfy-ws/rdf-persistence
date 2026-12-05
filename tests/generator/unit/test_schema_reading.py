"""What the generator reads of a schema: presence alternatives, keyed slots, pointers, dotted names, references."""

from pathlib import Path

import pytest
from linkml_runtime.linkml_model.meta import PresenceEnum

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_structure import inherited_pointer, own_pointer
from rdf_persistence_generation.schema_reading import (
    ABSENT,
    ANY_OF,
    EXACTLY_ONE_OF,
    PRESENT,
    UnsupportedRuleError,
    _holds_objects,
    is_dotted_name,
    keyed_slots,
    pointer_of,
    presence_alternatives,
)

pytestmark = pytest.mark.spec("rp-service-api", confidence="medium")

ROOT = Path(__file__).parents[3]
METAMODEL = ROOT / "rdf_persistence" / "model" / "rp.yaml"

HEAD = """
id: https://example.org/ns/rules
name: rules
title: Rules
description: Classes that declare the rules the resolver reads.
prefixes: {r: "https://example.org/ns/r#", linkml: "https://w3id.org/linkml/"}
default_prefix: r
default_range: string
imports: [linkml:types]
"""

PRESENCE = (
    HEAD
    + """
classes:
  Contact:
    title: Contact
    description: A contact reachable by exactly one of mail and phone.
    slots: [mail, phone]
    exactly_one_of:
      - slot_conditions: {mail: {name: mail, required: true}}
      - slot_conditions: {phone: {name: phone, value_presence: ABSENT}}
  Reach:
    title: Reach
    description: A way to reach somebody.
    slots: [mail, phone]
    any_of:
      - slot_conditions: {mail: {name: mail, value_presence: PRESENT}}
      - slot_conditions: {phone: {name: phone, value_presence: PRESENT}}
  Customer:
    title: Customer
    description: A contact that is also a customer.
    is_a: Contact
slots:
  mail: {title: Mail, description: The mail address., range: string}
  phone: {title: Phone, description: The phone number., range: string}
"""
)

KEYS = (
    HEAD
    + """
classes:
  Entry:
    title: Entry
    description: An entry, one per name and tag.
    slots: [name, tag]
    unique_keys:
      entry_key: {unique_key_slots: [name, tag]}
      other_key: {unique_key_slots: [tag]}
  Dated:
    title: Dated
    description: An entry with a day, one per name.
    is_a: Entry
    unique_keys:
      entry_key: {unique_key_slots: [name]}
  Account:
    title: Account
    description: An account, referred to by identifier.
    slots: [acct, name]
    unique_keys:
      account_key: {unique_key_slots: [name]}
  Ledger:
    title: Ledger
    description: Entries and accounts.
    slots: [entries, dated, accounts, watchers]
slots:
  name: {title: Name, description: The name., range: string}
  tag: {title: Tag, description: The tag., range: string}
  acct: {title: Account id, description: The identifier., range: string, identifier: true}
  entries: {title: Entries, description: The entries., range: Entry, multivalued: true, inlined_as_list: true}
  dated: {title: Dated, description: The dated entries., range: Dated, multivalued: true, inlined_as_list: true}
  accounts: {title: Accounts, description: The accounts by identifier., range: Account, multivalued: true}
  watchers: {title: Watchers, description: The watchers., range: string, multivalued: true}
"""
)


SCRATCH = """
id: https://example.org/ns/scratch
name: scratch
title: Scratch
description: Abstract aggregate roots in every shape the runtime meets.
prefixes: {s: "https://example.org/ns/s#", linkml: "https://w3id.org/linkml/"}
default_prefix: s
default_range: string
imports: [linkml:types, rdf_persistence/model/rp_core, rdf_persistence/model/rp_annotations]
classes:
  Item:
    title: Item
    description: An abstract root.
    abstract: true
    mixins: [AggregateRoot]
  Mag:
    title: Mag
    description: A kind of item.
    is_a: Item
    mixins: [Described]
  Holder:
    title: Holder
    description: Points at items.
    mixins: [AggregateRoot, Described]
    slots: [one_item, many_items, many_parts]
  Part:
    title: Part
    description: An owned part.
    mixins: [Described]
slots:
  one_item: {title: One, description: One item., range: Item}
  many_items: {title: Many, description: Many items., range: Item, multivalued: true}
  many_parts: {title: Parts, description: Owned parts., range: Part, multivalued: true, inlined_as_list: true}
"""

DEPENDENCE_HEAD = """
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
    DEPENDENCE_HEAD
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
    DEPENDENCE_HEAD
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
    DEPENDENCE_HEAD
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
    DEPENDENCE_HEAD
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


@pytest.mark.spec("rp-generation", "A slot over an abstract aggregate root is a reference")
@pytest.mark.parametrize(
    ("slot", "holds_objects"),
    [
        pytest.param("one_item", False, id="abstract-root-single"),
        pytest.param("many_items", False, id="abstract-root-multivalued"),
        pytest.param("many_parts", True, id="owned-part-multivalued"),
    ],
)
def test_the_runtime_view_reads_a_slot_over_an_abstract_root_as_a_reference(
    tmp_path: Path, slot: str, holds_objects: bool
) -> None:
    path = tmp_path / "scratch.yaml"
    path.write_text(SCRATCH, encoding="utf-8")
    view = load_schema(path)
    induced = view.induced_slot(slot, "Holder")
    assert _holds_objects(view, induced) is holds_objects, (
        f"{slot}: holds objects, not {holds_objects}"
    )
    assert bool(view.is_inlined(induced)) is holds_objects, (
        f"{slot}: is_inlined, not {holds_objects}"
    )


@pytest.mark.spec("rp-metamodel", "A root may depend on another root")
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
    path = tmp_path / "dependence.yaml"
    path.write_text(schema, encoding="utf-8")
    view = load_schema(path)
    assert own_pointer(view, name) == own, "PD-4: own_pointer is the class's own annotation"
    assert inherited_pointer(view, name) == inherited, (
        "PD-4: inherited_pointer is the one of the is_a ancestors, the class left out"
    )
    assert pointer_of(view, name) == pointer, (
        "PD-4: pointer_of is the first of the is_a chain; a mixin does not count"
    )


def view_of(tmp_path: Path, schema: str):
    path = tmp_path / "rules.yaml"
    path.write_text(schema, encoding="utf-8")
    return load_schema(path)


def names(alternatives):
    return [[(slot, str(state)) for slot, state in alternative] for alternative in alternatives]


def test_presence_alternatives_list_each_slot_present_or_absent(tmp_path: Path) -> None:
    view = view_of(tmp_path, PRESENCE)
    found = presence_alternatives(view, view.get_class("Contact"), EXACTLY_ONE_OF)
    assert names(found) == [[("mail", "PRESENT")], [("phone", "ABSENT")]], (
        "required means present; value_presence is read as written"
    )
    assert all(isinstance(s, PresenceEnum) for a in found for _, s in a), "LinkML's PresenceEnum"
    assert found[0][0][1] == PRESENT, "comparable to the constants"
    assert found[1][0][1] == ABSENT, "comparable to the constants"


def test_a_rule_is_read_from_the_class_that_declares_it(tmp_path: Path) -> None:
    view = view_of(tmp_path, PRESENCE)
    assert presence_alternatives(view, view.get_class("Reach"), ANY_OF), "Reach declares any_of"
    assert presence_alternatives(view, view.get_class("Reach"), EXACTLY_ONE_OF) == [], "not this"
    assert presence_alternatives(view, view.get_class("Customer"), EXACTLY_ONE_OF) == [], (
        "a subclass declares nothing itself; the caller walks the ancestry"
    )


REFUSED = [
    ("{mail: {name: mail, required: true, value_presence: ABSENT}}", "exactly one of required"),
    ("{mail: {name: mail}}", "exactly one of required"),
    ("{mail: {name: mail, required: false}}", "required: false"),
    ("{mail: {name: mail, pattern: x}}", "pattern"),
    ("{nowhere: {name: nowhere, required: true}}", "nowhere"),
]


@pytest.mark.parametrize(("conditions", "message"), REFUSED)
def test_a_condition_other_than_a_clear_presence_is_refused(
    tmp_path: Path, conditions: str, message: str
) -> None:
    schema = PRESENCE.replace("{mail: {name: mail, required: true}}", conditions)
    view = view_of(tmp_path, schema)
    with pytest.raises(UnsupportedRuleError, match=message):
        presence_alternatives(view, view.get_class("Contact"), EXACTLY_ONE_OF)


def keyed(view, cls: str) -> list[tuple[str, str, list[str]]]:
    return [
        (str(slot.name), str(key.unique_key_name), [str(s) for s in key.unique_key_slots])
        for slot, key in keyed_slots(view, view.get_class(cls))
    ]


def test_a_slot_of_objects_is_keyed_by_the_keys_of_its_range(tmp_path: Path) -> None:
    found = keyed(view_of(tmp_path, KEYS), "Ledger")
    assert ("entries", "entry_key", ["name", "tag"]) in found, "Entry's key governs entries"
    assert ("entries", "other_key", ["tag"]) in found, "every key of the range governs it"


def test_a_slot_that_refers_by_identifier_is_not_keyed(tmp_path: Path) -> None:
    slots = {slot for slot, _, _ in keyed(view_of(tmp_path, KEYS), "Ledger")}
    assert "accounts" not in slots, "a reference holds no objects to compare"
    assert "watchers" not in slots, "a slot of strings is not keyed"


def test_the_nearest_declaration_of_a_key_name_wins(tmp_path: Path) -> None:
    found = [f for f in keyed(view_of(tmp_path, KEYS), "Ledger") if f[0] == "dated"]
    assert sorted(found) == [
        ("dated", "entry_key", ["name"]),
        ("dated", "other_key", ["tag"]),
    ], "Dated redeclares entry_key; the key of Entry it replaces must not appear as well"


def test_a_subclass_has_the_keyed_slots_it_inherits(tmp_path: Path) -> None:
    schema = KEYS.replace(
        "slots:\n  name:",
        "  Archive:\n    title: Archive\n    description: A kept ledger.\n    is_a: Ledger\nslots:\n  name:",
    )
    view = view_of(tmp_path, schema)
    assert keyed(view, "Archive") == keyed(view, "Ledger"), "inherited slots are keyed too"


@pytest.mark.spec("rp-access", confidence="medium")
def test_the_grants_of_an_access_record_are_keyed_in_the_metamodel() -> None:
    view = load_schema(METAMODEL)
    found = [
        (s.name, k.unique_key_name) for s, k in keyed_slots(view, view.get_class("TenantAccess"))
    ]
    assert found == [("grants", "grant_key")], "only the grants of an access record are keyed"


@pytest.mark.spec("rp-generation", "A Python package name holds no keyword")
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("app.models", True, id="dotted-name"),
        pytest.param("app.match", True, id="soft-keyword-part"),
        pytest.param("app", True, id="single-name"),
        pytest.param("app.class", False, id="keyword-part"),
        pytest.param("1app", False, id="digit-first"),
        pytest.param("app..x", False, id="empty-part"),
        pytest.param("", False, id="empty"),
    ],
)
def test_a_dotted_name_is_identifiers_that_are_not_keywords(text: str, expected: bool) -> None:
    assert is_dotted_name(text) is expected, f"{text!r} is a dotted Python name: {expected}"
