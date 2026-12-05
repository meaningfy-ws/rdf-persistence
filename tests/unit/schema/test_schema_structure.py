"""What the schema says about its aggregates and rules, read once (PD-22): annotations, defaults, rules."""

from pathlib import Path

import pytest
from linkml_runtime.linkml_model.annotations import Annotation
from linkml_runtime.linkml_model.meta import ClassDefinition, PresenceEnum, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind,
    GraphKind,
    ModuleKind,
    RpAnnotation,
)
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_structure import (
    annotation,
    apply_defaults,
    concrete_members,
    family,
    flag,
    generation_view,
    holds_iri,
    holds_owned_part,
    holds_text,
    iri_type_of,
    is_bookkeeping,
    is_internal,
    is_owned,
    is_service_written,
    is_stored_file,
    is_tenant_root,
    json_name,
    served_roots,
    stored_file_class,
    workflow_name_of,
)
from rdf_persistence.schema.services.served_structure import (
    holds_iri_value,
    iri_types,
    refusing_classes,
    root_paths,
)
from rdf_persistence_generation.schema_reading import (
    ABSENT,
    ANY_OF,
    EXACTLY_ONE_OF,
    PRESENT,
    UnsupportedRuleError,
    is_dotted_name,
    keyed_slots,
    presence_alternatives,
)

ROOT = Path(__file__).parents[3]
TOY = ROOT / "tests" / "fixtures" / "library" / "library.yaml"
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


def view_of(tmp_path: Path, schema: str):
    path = tmp_path / "rules.yaml"
    path.write_text(schema, encoding="utf-8")
    return load_schema(path)


def names(alternatives):
    return [[(slot, str(state)) for slot, state in alternative] for alternative in alternatives]


@pytest.mark.parametrize(
    ("slot", "check", "expected"),
    [
        ("grants", is_owned, True),
        ("grants", is_internal, False),
        ("database_name", is_internal, True),
        ("version", is_bookkeeping, True),
        ("created", is_bookkeeping, True),
        ("modified", is_bookkeeping, True),
        ("creator", is_bookkeeping, True),
        ("contributor", is_bookkeeping, True),
        ("label", is_bookkeeping, False),
    ],
)
def test_a_predicate_reads_its_annotation_from_the_metamodel(slot, check, expected) -> None:
    view = load_schema(METAMODEL)
    assert check(view.get_slot(slot)) is expected, f"{check.__name__}({slot}) != {expected}"


def test_a_tag_that_is_not_there_gives_none_and_a_false_flag() -> None:
    view = load_schema(METAMODEL)
    slot = view.get_slot("label")
    assert annotation(slot, RpAnnotation.OWNED) is None, "an absent annotation reads as None"
    assert not flag(slot, RpAnnotation.OWNED), "an absent annotation is not a true flag"


def test_the_metamodel_declares_rp_loaded_graph_with_its_description() -> None:
    """PD-9: the tag is listed and documented where every `rp_` tag is."""
    declared = load_schema(METAMODEL).get_enum("RpAnnotation").permissible_values

    assert RpAnnotation.RP_LOADED_GRAPH.value == "rp_loaded_graph", "the generated enum has the tag"
    assert "rp_loaded_graph" in declared, "the metamodel declares the tag"
    assert declared["rp_loaded_graph"].description, "the tag has a description"


def test_the_tenant_root_is_the_class_in_the_meta_graph() -> None:
    view = load_schema(TOY)
    assert is_tenant_root(view.get_class("Library")), "Library lives in the meta graph"
    assert not is_tenant_root(view.get_class("Book")), "Book has a graph of its own"
    assert annotation(view.get_class("Library"), RpAnnotation.GRAPH) == GraphKind.META.value, (
        "the tenant root is in the meta graph"
    )


SERVICE_WRITTEN = (
    HEAD
    + """
classes:
  StoredFile:
    title: Stored file
    description: The mixin of a root whose content is a stored file.
    class_uri: rp:StoredFile
    mixin: true
  Plain:
    title: Plain
    description: A root written through the generic routes.
  Marked:
    title: Marked
    description: A root annotated as service-written.
    annotations: {rp_writes: service}
  Filed:
    title: Filed
    description: A root that mixes in the stored file.
    mixins: [StoredFile]
  Derived:
    title: Derived
    description: A root whose parent mixes in the stored file.
    is_a: Filed
"""
)


@pytest.mark.parametrize(
    ("name", "expected"),
    [("Plain", False), ("Marked", True), ("Filed", True), ("Derived", True)],
)
def test_a_root_is_service_written_by_annotation_or_by_a_stored_file_ancestor(
    tmp_path: Path, name: str, expected: bool
) -> None:
    view = view_of(tmp_path, SERVICE_WRITTEN)
    assert is_service_written(view, view.get_class(name)) is expected, name


def test_the_toys_scan_is_service_written_and_its_book_is_not() -> None:
    view = load_schema(TOY)
    assert is_service_written(view, view.get_class("Scan")), "a file root"
    assert not is_service_written(view, view.get_class("Book")), "a plain root"


def test_a_schema_that_never_imports_the_stored_file_has_no_stored_file_class(
    tmp_path: Path,
) -> None:
    """PD-8: a consumer schema without ``rp_files`` has none, and none of its classes is one."""
    view = view_of(tmp_path, HEAD + "classes:\n  Plain: {title: Plain, description: A class.}\n")
    assert stored_file_class(view) is None, "no class claims rp:StoredFile"
    assert not is_stored_file(view, view.get_class("Plain")), "so none is a stored file"


def test_a_stored_file_of_none_is_trusted_as_no_stored_file_class() -> None:
    """PD-6: ``None`` is "the schema has none", not "compute it"."""
    view = load_schema(TOY)
    named = stored_file_class(view)
    assert named is not None, "the toy imports the stored file"
    assert is_stored_file(view, view.get_class(named), stored_file=None) is False, "None is trusted"


def test_a_given_stored_file_class_agrees_with_the_computed_one_for_every_class() -> None:
    view = load_schema(TOY)
    given = stored_file_class(view)
    for name in view.all_classes():
        cls = view.get_class(name)
        assert is_stored_file(view, cls, stored_file=given) == is_stored_file(view, cls), name


def test_a_class_named_stored_file_without_the_class_uri_is_not_the_stored_file(
    tmp_path: Path,
) -> None:
    """PD-8: the class_uri is the criterion, no longer the name."""
    view = view_of(
        tmp_path,
        HEAD + "classes:\n  StoredFile:\n    title: Stored file\n    description: A lookalike.\n"
        "    class_uri: https://example.org/other#File\n",
    )
    assert stored_file_class(view) is None, "a lookalike by name is not the class"


def test_every_value_set_of_the_vocabulary_has_members() -> None:
    sets = {ModuleKind: 4, DatabaseKind: 3, GraphKind: 1}
    assert {k: len(k) for k in sets} == sets, "a value set of the annotation vocabulary changed"


def required(view, cls: str, slot: str) -> bool:
    return bool(view.induced_slot(slot, cls).required)


@pytest.mark.parametrize(
    ("cls", "slot", "expected"),
    [
        ("Chapter", "label", False),  # rp_unlabelled
        ("Note", "label", True),  # labelled, unchanged
        ("Book", "description", False),  # a root: optional (PD-1)
        # Class: a root has an optional description (Book stands for Scan and LibraryAccess)
        ("Chapter", "description", False),  # owned, not a root
        ("Library", "description", False),  # the tenant root is not an AggregateRoot
    ],
)
def test_the_generation_view_has_the_defaults_applied(cls: str, slot: str, expected: bool) -> None:
    assert required(generation_view(TOY), cls, slot) is expected, f"{cls}.{slot} != {expected}"


def test_the_metamodel_is_left_untouched() -> None:
    view = load_schema(METAMODEL)
    apply_defaults(view, METAMODEL.parent)
    assert not required(view, "TenantAccess", "description"), "PD-23 exempts the metamodel"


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


def test_the_grants_of_an_access_record_are_keyed_in_the_metamodel() -> None:
    view = load_schema(METAMODEL)
    found = [
        (s.name, k.unique_key_name) for s, k in keyed_slots(view, view.get_class("TenantAccess"))
    ]
    assert found == [("grants", "grant_key")], "only the grants of an access record are keyed"


@pytest.mark.parametrize(
    ("cls", "slot", "owned_part", "iri"),
    [
        ("Book", "chapters", True, False),  # owned objects
        ("Scan", "scan_of", False, True),  # a reference to another aggregate
        ("Book", "id", False, True),  # a uri-typed slot
        ("Book", "authors", False, False),  # plain text
    ],
)
def test_a_slot_holds_owned_parts_or_iris_or_neither(cls, slot, owned_part, iri) -> None:
    view = load_schema(TOY)
    induced = view.induced_slot(slot, cls)
    assert holds_owned_part(view, induced) is owned_part, f"{cls}.{slot} owned part"
    assert holds_iri(view, induced) is iri, f"{cls}.{slot} IRI"


@pytest.mark.parametrize(
    ("slot", "expected"),
    [
        ("workflow_status", True),  # a uri slot
        ("sequel_of", True),  # a reference to another aggregate
        ("label", False),  # a string slot
        ("genre", False),  # an enum slot
    ],
)
def test_an_equality_filter_names_an_iri_on_a_uri_slot_or_a_reference_not_on_text_or_an_enum(
    slot: str, expected: bool
) -> None:
    """DEC-2: the one rule the listing and the OpenAPI document share."""
    view = load_schema(TOY)
    assert holds_iri_value(view, view.induced_slot(slot, "Book")) is expected, (
        f"Book.{slot} holds_iri_value"
    )


TEMPLATES = ROOT / "rdf_persistence" / "model" / "technical" / "schema" / "rp_schema_templates.yaml"


@pytest.mark.parametrize(
    ("slot", "expected"),
    [
        ("label", True),
        ("description", True),
        ("isbn", True),
        ("authors", True),
        ("published", False),  # a date
        ("genre", False),  # an enum
        ("shelf", False),  # a reference
        ("sequel_of", False),  # a reference
        ("workflow_status", False),  # a uri
        ("chapters", False),  # owned parts, ranged by a class
    ],
)
def test_a_slot_holds_text_when_it_is_written_as_a_plain_literal(slot, expected) -> None:
    """TC-02 (PD-3): the listable slots of the toy Book."""
    view = load_schema(TOY)
    assert holds_text(view, view.induced_slot(slot, "Book")) is expected, f"Book.{slot}"


def test_a_type_derived_from_string_with_its_own_uri_is_not_text() -> None:
    """TC-02 (PD-3): sparql_term is a string by repr, rp:SparqlTerm by datatype; it is also the default range."""
    view = load_schema(TEMPLATES)
    slot = view.induced_slot("registry", "RegistryTerms")
    assert slot.range == "sparql_term", "the slot is ranged by the derived type"
    assert not holds_text(view, slot), "a datatype of its own is not a plain literal"


@pytest.mark.parametrize(
    ("name", "alias", "expected"),
    [
        ("file key", None, "file_key"),  # Class: no alias (file_key is the same)
        ("problem_slug", "slug", "slug"),
    ],
)
def test_the_json_name_of_a_slot_is_its_alias_or_its_name_in_snake_case(
    name, alias, expected
) -> None:
    assert json_name(SlotDefinition(name=name, alias=alias)) == expected, (
        "the JSON name of the slot is the one expected"
    )


def test_the_iri_types_of_the_toy_library_are_its_roots_and_its_owned_classes() -> None:
    roots, owned = iri_types(load_schema(TOY))
    assert "book" in roots, "Book is a concrete aggregate root"
    assert {"chapter", "note"} <= owned, "the classes reached through owned slots"
    assert not roots & owned, "a type is a root's or a part's, not both"


@pytest.mark.parametrize(
    ("name", "annotated", "expected"),
    [
        ("OntologyFile", None, "ontology-file"),
        ("RDFFile", None, "rdf-file"),
        ("Term", None, "term"),
        ("OntologyFile", "ofile", "ofile"),
    ],
)
def test_the_iri_type_is_the_annotation_else_the_kebab_case_name(name, annotated, expected) -> None:
    cls = ClassDefinition(name=name)
    if annotated:
        cls.annotations[RpAnnotation.RP_IRI_TYPE.value] = Annotation(
            tag=RpAnnotation.RP_IRI_TYPE.value, value=annotated
        )
    assert iri_type_of(cls) == expected, f"{name} annotated {annotated}"


def test_the_defaults_leave_a_root_description_slot_usage_alone() -> None:
    view = generation_view(TOY)
    assert "description" not in view.get_class("Book").slot_usage, "PD-1: no root default"
    assert "label" in view.get_class("Chapter").slot_usage, "rp_unlabelled keeps its default"


SYSTEM_BASE = (
    HEAD
    + """
classes:
  AggregateRoot:
    mixin: true
  SystemBase:
    abstract: true
    mixins: [AggregateRoot]
    annotations: {database: system}
  AccessRecord:
    is_a: SystemBase
    annotations: {rp_path: accesses}
  Book:
    mixins: [AggregateRoot]
    annotations: {rp_path: books}
"""
)


def test_the_comment_is_a_root_the_generic_router_does_not_serve() -> None:
    """TC-45: its audience would leak through a generic GET (PD-11)."""
    served = [root.name for root in served_roots(load_schema(TOY))]
    assert "Comment" not in served, "no generic route, listing or frame for a comment"


def test_the_comment_still_has_an_iri_type_the_policy_mints_and_recognises() -> None:
    """TC-46"""
    roots, _ = iri_types(load_schema(TOY))
    assert "rp-comment" in roots, "the IRI policy mints and recognises comment IRIs"


def test_the_transition_is_no_served_root() -> None:
    """A transition is an activity of the provenance graph, no aggregate: no route or listing serves it."""
    served = [root.name for root in served_roots(load_schema(TOY))]
    assert "Transition" not in served, "no generic route for a transition"
    assert "Book" in served, "the workflow mixin changes nothing for the book's route"


def test_the_transition_has_no_iri_type_the_policy_mints() -> None:
    roots, _ = iri_types(load_schema(TOY))
    assert "rp-transition" not in roots, "an activity has a urn:uuid, not an aggregate IRI"


TOOLKIT_WRITTEN = (
    HEAD
    + """
classes:
  AggregateRoot:
    mixin: true
  Note:
    mixins: [AggregateRoot]
    annotations: {rp_path: notes, rp_writes: toolkit}
  Book:
    mixins: [AggregateRoot]
    annotations: {rp_path: books}
"""
)


def test_a_root_the_toolkit_writes_is_no_served_root_but_keeps_its_iri_type() -> None:
    view = SchemaView(TOOLKIT_WRITTEN)
    assert [root.name for root in served_roots(view)] == ["Book"], "the note is not served"
    assert iri_types(view)[0] == {"note", "book"}, "but its IRIs are minted and recognised"


ROOT_PATHS = (
    HEAD
    + """
classes:
  AggregateRoot:
    mixin: true
  Book:
    mixins: [AggregateRoot]
    annotations: {rp_path: books}
  Ledger:
    mixins: [AggregateRoot]
    annotations: {rp_path: ledgers, rp_iri_type: ledger-entry, database: application}
  Pathless:
    mixins: [AggregateRoot]
  SystemRecord:
    mixins: [AggregateRoot]
    annotations: {rp_path: records, database: system}
"""
)


def test_the_root_paths_of_a_schema_are_the_type_and_path_of_each_tenant_and_application_root() -> (
    None
):
    assert root_paths(SchemaView(ROOT_PATHS)) == [("book", "books"), ("ledger-entry", "ledgers")], (
        "a root of the tenant or the application with a path; none of the system or without one"
    )


def test_the_root_paths_of_the_toy_library_hold_its_books_and_shelves() -> None:
    assert {("book", "books"), ("shelf", "shelves")} <= set(root_paths(load_schema(TOY))), (
        "the toy's served roots with their paths"
    )


WORKFLOWS = (
    HEAD
    + """
classes:
  Item:
    title: Item
    description: A base that names a workflow.
    annotations: {workflow: review}
  Novel:
    title: Novel
    description: Inherits it.
    is_a: Item
  Essay:
    title: Essay
    description: Names its own.
    is_a: Item
    annotations: {workflow: other}
  Blank:
    title: Blank
    description: A blank annotation counts for nothing.
    is_a: Item
    annotations: {workflow: ""}
  Plain:
    title: Plain
    description: Names none.
"""
)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Item", "review"),
        ("Novel", "review"),
        ("Essay", "other"),
        ("Blank", "review"),
        ("Plain", None),
    ],
)
def test_the_workflow_of_a_class_is_the_first_name_up_its_is_a_chain(name, expected) -> None:
    assert workflow_name_of(SchemaView(WORKFLOWS), name) == expected, name


REFUSING = (
    HEAD
    + """
classes:
  Guarded:
    title: Guarded
    description: Refuses deletion while referenced.
    class_uri: r:Guarded
    annotations: {rp_on_referenced_delete: refuse}
  Special:
    title: Special
    description: A subclass of a refusing class.
    class_uri: r:Special
    is_a: Guarded
  Policy:
    title: Policy
    description: A mixin that refuses deletion while referenced.
    class_uri: r:Policy
    mixin: true
    annotations: {rp_on_referenced_delete: refuse}
  Mixed:
    title: Mixed
    description: Mixes in the refusing mixin, which does not carry over.
    class_uri: r:Mixed
    mixins: [Policy]
  Quoted:
    title: Quoted
    description: Writes the value in quotes.
    class_uri: r:Quoted
    annotations: {rp_on_referenced_delete: "refuse"}
  Plain:
    title: Plain
    description: Says nothing.
    class_uri: r:Plain
"""
)
R = "https://example.org/ns/r#"


def test_the_refusing_classes_of_the_toy_are_the_authors_and_the_audit_findings() -> None:
    assert refusing_classes(load_schema(TOY)) == frozenset(
        {
            URIRef("https://example.org/ns/library#Author"),
            URIRef("https://example.org/ns/library#AuditFinding"),
        }
    )


def test_a_subclass_of_a_refusing_class_refuses_but_a_mixing_in_class_does_not() -> None:
    refusing = refusing_classes(SchemaView(REFUSING))
    assert refusing == frozenset(
        URIRef(R + name) for name in ("Guarded", "Special", "Policy", "Quoted")
    ), "is_a inherits, a mixin does not pass it on, the mixin itself refuses"
    assert URIRef(R + "Mixed") not in refusing


CASED_REFUSING = (
    HEAD
    + """
classes:
  Capitalised:
    title: Capitalised
    description: Writes the refuse value with a capital.
    class_uri: r:Capitalised
    annotations: {rp_on_referenced_delete: Refuse}
  Shouting:
    title: Shouting
    description: Writes the refuse value in capitals.
    class_uri: r:Shouting
    annotations: {rp_on_referenced_delete: REFUSE}
"""
)


def test_a_refuse_value_in_any_case_refuses_deletion_as_the_generator_accepts_it() -> None:
    assert refusing_classes(SchemaView(CASED_REFUSING)) == frozenset(
        URIRef(R + name) for name in ("Capitalised", "Shouting")
    )


FAMILY = (
    HEAD
    + """
classes:
  Root:
    title: Root
    description: The class whose family is asked for.
    class_uri: r:Root
  Child:
    title: Child
    description: A concrete is_a child.
    is_a: Root
    class_uri: r:Child
  Hollow:
    title: Hollow
    description: An abstract is_a child.
    is_a: Root
    abstract: true
    class_uri: r:Hollow
  User:
    title: User
    description: A class that takes the root as a mixin.
    mixins: [Root]
    class_uri: r:User
  Aside:
    title: Aside
    description: A class apart.
    class_uri: r:Aside
"""
)


@pytest.mark.parametrize(
    ("concrete", "expected"),
    [
        pytest.param(False, ["Root", "Child", "Hollow", "User"], id="all-kinds"),
        pytest.param(True, ["Root", "Child", "User"], id="concrete-only"),
    ],
)
def test_a_family_is_the_class_then_its_descendants_by_name_a_mixin_user_included(
    concrete: bool, expected: list[str]
) -> None:
    """The mixin rule: a class that takes a served class as a mixin is in its family."""
    members = family(SchemaView(FAMILY), "Root", concrete=concrete)
    assert [c.name for c in members] == expected, "the class first, then its descendants by name"


def test_a_class_without_descendants_is_its_own_family() -> None:
    assert [c.name for c in family(SchemaView(FAMILY), "Aside")] == ["Aside"], "only itself"


ABSTRACT_FAMILY = FAMILY.replace(
    "    class_uri: r:Root\n", "    abstract: true\n    class_uri: r:Root\n", 1
)


@pytest.mark.parametrize(
    ("schema", "name", "expected"),
    [
        pytest.param(FAMILY, "Root", ["Root", "Child", "User"], id="concrete-range-first"),
        pytest.param(ABSTRACT_FAMILY, "Root", ["Child", "User"], id="abstract-range-left-out"),
        pytest.param(FAMILY, "Aside", ["Aside"], id="no-descendant-is-itself"),
        pytest.param(ABSTRACT_FAMILY, "Hollow", [], id="abstract-with-no-concrete-descendant"),
    ],
)
def test_the_concrete_members_of_a_range_are_the_range_first_then_its_concrete_descendants(
    schema: str, name: str, expected: list[str]
) -> None:
    """D-1: an abstract or mixin range is no member; a descendant that is abstract or a mixin is none either."""
    assert concrete_members(SchemaView(schema), name) == expected, "range first, then by name"


def test_a_root_under_a_system_database_ancestor_is_no_served_root() -> None:
    """F-5: the database annotation is inherited, as in_system_database reads it."""
    view = SchemaView(SYSTEM_BASE)
    assert [root.name for root in served_roots(view)] == ["Book"], "only the book is a served root"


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
