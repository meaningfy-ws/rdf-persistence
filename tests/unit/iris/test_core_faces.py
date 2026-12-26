"""The face test of stage 3 of split-the-themes (D-12): the public face of the core, as literals.

Taken on ``develop`` before any move. A class or function records each public member's name, kind
and parameters ``(name, kind, default)``; a module records its public functions. Tasks 3.2 to 3.4
move code behind these faces and prove, by this file, that nothing in the public surface changed.
"""

import inspect
from pathlib import Path

import pytest

import rdf_persistence
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.core.domain import sparql, sparql_check, sparql_patterns
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.schema.services import (
    schema,
    schema_annotations,
    schema_families,
    schema_roots,
    schema_slots,
    schema_structure,
    service_views,
    template_terms,
    vocabulary,
)
from tests.face_helpers import REQ, SELF, VK, VP, K, P, differences, face_of

_FACE_MEMBERS = (
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a face keeps its members",
)


def _req(*names: str) -> tuple:
    return tuple((name, P, REQ) for name in names)


def _method(*params: tuple) -> tuple:
    return ("method", params)


def _of(self_: bool, *names: str, **more: tuple) -> tuple:
    """A method's parameters: ``self`` if asked, the required names, then the ``more`` given."""
    return _method(*((SELF,) if self_ else ()), *_req(*names), *more.values())


ATTRIBUTE = ("attribute", ())
FROZEN = ("relations", K, "frozenset()")
# the default of ``roots``: where the toolkit's own modules live, a path of this checkout
TOOLKIT_ROOTS = ("roots", K, f"({Path(inspect.getfile(rdf_persistence)).parent!r},)")

IRIS_FACE = {
    "__init__": _method(
        SELF,
        *_req("settings"),
        ("root_types", P, "frozenset()"),
        ("owned_types", P, "frozenset()"),
        ("id_source", P, "draw_id"),
    ),
    "effective_policy": ATTRIBUTE,
    "nested_parts": ATTRIBUTE,
    "application": ATTRIBUTE,
    "part_needs_type": _of(True),
    "require_roots_apart": _of(True, "roots"),
    "mint_tenant": _of(True),
    "tenant": _of(True, "tenant_id"),
    "tenant_id_of": _of(True, "tenant_iri"),
    "access": _of(True, "tenant"),
    "meta": _of(True, "tenant"),
    "registry": _of(True, "tenant"),
    "provenance": _of(True, "tenant"),
    "mint_aggregate": _of(True, "tenant", "cls_type", "rp_path"),
    "aggregate": _of(True, "tenant", "cls_type", "rp_path", "object_id"),
    "mint_part": _of(True, "tenant", "root", "cls_type"),
    "mint_loaded_graph": _of(True, "tenant", "root"),
    "activity": _of(True, "tenant", "activity_uuid"),
    "principal": _of(True, "issuer", "sub"),
    "account_of": _of(True, "principal"),
    "resource_name": _of(True, "tenant"),
    "is_activity": _of(True, "tenant", "iri"),
    "activity_uuid": _of(True, "iri"),
    "is_aggregate": _of(True, "tenant", "iri"),
    "aggregate_id_of": _of(True, "iri"),
    "is_loaded_graph": _of(True, "tenant", "iri", root=("root", P, "None")),
    "is_aggregate_graph": _of(True, "tenant", "iri"),
    "tenant_of_access": _of(True, "access_record_iri"),
}
ACCESS_RULES_FACE = {
    "__init__": _of(True, "role_definitions", iris=("iris", P, "<Iris instance>")),
    "with_iris": _of(True, "iris"),
    "validate_grants": _of(True, "grants", "tenant"),
    "undefined_roles": _of(True, "grants", "tenant"),
    "administered": _of(True, "grants", "tenant"),
    "require": _of(True, "caller", "access", "target_iri", "action", relations=FROZEN),
    "require_application": _of(True, "caller", "action"),
    "require_tenant_creation": _of(True, "caller", "creator_roles"),
    "may": _of(True, "caller", "access", "target_iri", "action", relations=FROZEN),
    "roles": _of(True, "caller", "access", "target_iri", relations=FROZEN),
    "defines": _of(True, "role"),
    "grantable": _of(True, "role"),
    "roles_at": _method(SELF, ("levels", VP, REQ)),
    "prohibits": _of(True, "caller", "access", "target_iri", "action"),
    "allowed_actions": _of(True, "caller", "access", "target_iri", relations=FROZEN),
    "hidden_graphs": _of(False, "caller", "access"),
    "prohibited_targets": _of(False, "caller", "access", "action", implied=("implied", K, REQ)),
}


def _functions(**signatures: tuple) -> dict:
    """A module's public functions, each as ``face_of`` records a function (name -> kind, parameters)."""
    return {name: _method(*params) for name, params in signatures.items()}


def _view(*names: str) -> tuple:
    return _req("view", *names)


_ELEMENT_TAG = _req("element", "tag")
_VIEW_CLASS = _view("cls")
_VIEW_NAME = _view("name")
_VIEW_SLOT = _view("slot")
_VIEW_CLASSES = _view("classes")
_ONLY_SLOT = _req("slot")
_ONLY_CLS = _req("cls")
_ONLY_VIEW = _req("view")
SCHEMA_STRUCTURE_FUNCTIONS = _functions(
    annotation_text=_ELEMENT_TAG,
    annotation=_ELEMENT_TAG,
    workflow_name_of=_view("class_name"),
    refuses_deletion=_view("class_name"),
    flag=_ELEMENT_TAG,
    is_owned=_ONLY_SLOT,
    json_name=_ONLY_SLOT,
    graphql_name=_req("element"),
    field_name=_req("name"),
    is_python_name=_req("alias"),
    slot_field=_ONLY_SLOT,
    holds_owned_part=_VIEW_SLOT,
    holds_iri=_VIEW_SLOT,
    datatype_of=_view("range_"),
    is_lang_range=_view("range_name"),
    holds_lang_string=_VIEW_SLOT,
    holds_text=_VIEW_SLOT,
    is_internal=_ONLY_SLOT,
    is_client_written=_ONLY_SLOT,
    is_bookkeeping=_ONLY_SLOT,
    is_unlabelled=_ONLY_CLS,
    is_tenant_root=_ONLY_CLS,
    stored_file_class=_ONLY_VIEW,
    is_stored_file=(*_VIEW_CLASS, ("stored_file", K, "<_Unset instance>")),
    is_service_written=(*_VIEW_CLASS, ("stored_file", K, "<_Unset instance>")),
    is_toolkit_written=_ONLY_CLS,
    is_toolkit_schema=(*_req("folder"), TOOLKIT_ROOTS),
    own_schemas=_view("folder"),
    own_classes=_req("schemas"),
    declared_slot_names=_ONLY_CLS,
    declared_slots=_ONLY_CLS,
    aggregate_roots=_VIEW_CLASSES,
    root_classes=_view("folder"),
    database_of=_VIEW_CLASS,
    database_roots=_view("database"),
    served_roots=(*_ONLY_VIEW, ("database", P, "<DatabaseKind.TENANT: 'tenant'>")),
    owned_slots=_VIEW_CLASSES,
    owned_classes=_VIEW_CLASSES,
    kebab_case=_req("name"),
    iri_type_of=_ONLY_CLS,
    apply_defaults=(*_view("folder"), TOOLKIT_ROOTS),
    generation_view=(*_req("path"), TOOLKIT_ROOTS),
    is_scoped=_req("key"),
    unique_keys_of=_view("range_"),
    in_system_database=_VIEW_CLASS,
    keyed_roots=_VIEW_CLASSES,
    family=(*_VIEW_NAME, ("concrete", K, "False")),
    extension_of=_VIEW_NAME,
    concrete_members=_VIEW_NAME,
    concrete_class_names=_VIEW_NAME,
    own_pointer=_VIEW_NAME,
    inherited_pointer=_VIEW_NAME,
    write_form=_req("name"),
    derived_slots=_VIEW_NAME,
    is_held=_VIEW_SLOT,
    client_written_roots=_ONLY_VIEW,
    held_members=_VIEW_SLOT,
    write_set=_view("folder"),
    dependence_links=_ONLY_VIEW,
    label_slots=_VIEW_CLASS,
    listable_slots=_VIEW_CLASS,
    family_kinds=_VIEW_CLASS,
    family_listable_slots=_VIEW_CLASS,
)
SCHEMA_FUNCTIONS = _functions(
    metamodel_importmap=(),
    generated_folder=_req("schema_path"),
    load_schema=_req("path"),
    service_view=(*_req("path"), ("load", K, "load_schema")),
    clear_service_views=(),
    give_identifier_to_abstract_roots=_ONLY_VIEW,
    is_toolkit_module=_req("schema"),
    slot_iri=_view("schema", "slot"),
    slot_name_clashes=_ONLY_VIEW,
    toolkit_carriers=_VIEW_NAME,
    merge_slot_usage_annotations=_ONLY_VIEW,
    prefer_application_slots=_ONLY_VIEW,
)
_KEYS = (("values", K, REQ), ("excluded", K, REQ))
VOCABULARY_FUNCTIONS = _functions(
    predicate=(*_req("slot"), ("view", P, "None")),
    class_iri=_req("name"),
    activity_types=(*_req("name"), ("view", P, "None")),
    meanings=_req("members"),
    media_types=(*_req("members"), ("view", P, "None")),
    registry_terms=_req("registry"),
    key_held_terms=(*_req("registry"), *_KEYS),
    key_branch_terms=(*_req("registry"), *_KEYS, ("index", K, REQ)),
    owner_terms=_req("root"),
    listing_terms=(
        *_req("registry"),
        *((name, K, REQ) for name in ("target", "patterns", "hidden", "order", "limit", "offset")),
        ("sort_value", K, "None"),
    ),
    stamp_guard_terms=(
        *_req("stamps"),
        ("schema_id", K, REQ),
        ("from_version", K, REQ),
    ),
)
_PAIRS = _req("variable", "pairs")
_SUBJECT_PREDICATES = _req("subject", "predicates")
SPARQL_FUNCTIONS = _functions(
    is_absolute_iri=_req("value"),
    term=_req("value"),
    fill=(*_req("template"), ("terms", VK, REQ)),
    fragment=(*_req("template"), ("terms", VK, REQ)),
    fill_terms=(*_req("template", "terms"), ("more", VK, REQ)),
    fragment_terms=(*_req("template", "terms"), ("more", VK, REQ)),
    join=_req("parts"),
    union=_req("parts"),
    triples_block=_req("triples"),
    term_list=_req("values"),
    match_patterns=_PAIRS,
    contains_patterns=_PAIRS,
    hop_patterns=_req("subject", "predicate", "target", "suffix", "hidden", "inner"),
    no_value_patterns=_req("variable", "predicates"),
    value_patterns=_SUBJECT_PREDICATES,
    absent_patterns=_SUBJECT_PREDICATES,
    optional_value_patterns=(*_SUBJECT_PREDICATES, *_req("default")),
    value_variables=_req("number"),
    count=_req("value"),
    order_by=(("keys", VP, REQ),),
    checked_group=(*_req("text"), ("template", K, REQ), ("forbidden", K, "()")),
)


def _module_functions(*modules) -> dict:
    """The public functions the modules define themselves, as ``face_of`` records each.

    A split face (task 3.3) is its module and its parts: the functions moved behind it count.
    """
    return {
        name: face_of(function)[name]
        for module in modules
        for name, function in vars(module).items()
        if inspect.isfunction(function)
        and function.__module__ == module.__name__
        and not name.startswith("_")
    }


# the two helpers a part's sibling imports, public since the split (D-1.5)
PUBLIC_SINCE_SPLIT = _functions(held_classes=_VIEW_NAME, concrete_iris=_VIEW_NAME)


@pytest.mark.spec(*_FACE_MEMBERS)
@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        pytest.param(Iris, IRIS_FACE, id="Iris"),
        pytest.param(AccessRules, ACCESS_RULES_FACE, id="AccessRules"),
    ],
)
def test_the_class_face_is_the_recorded_literal(subject, expected):
    """A class's face on today's code equals its literal; a difference names its member."""
    assert differences(face_of(subject), expected) == [], "the public face moved"


@pytest.mark.spec(*_FACE_MEMBERS)
@pytest.mark.parametrize(
    ("modules", "expected"),
    [
        pytest.param(
            (
                schema_structure,
                schema_annotations,
                schema_slots,
                schema_roots,
                schema_families,
            ),
            SCHEMA_STRUCTURE_FUNCTIONS | PUBLIC_SINCE_SPLIT,
            id="schema_structure",
        ),
        pytest.param((schema, service_views), SCHEMA_FUNCTIONS, id="schema"),
        pytest.param((vocabulary, template_terms), VOCABULARY_FUNCTIONS, id="vocabulary"),
        pytest.param((sparql, sparql_patterns, sparql_check), SPARQL_FUNCTIONS, id="sparql"),
    ],
)
def test_the_module_functions_are_the_recorded_literal(modules, expected):
    """A module's public functions on today's code equal their literal; a difference names one."""
    assert differences(_module_functions(*modules), expected) == [], "the public functions moved"
