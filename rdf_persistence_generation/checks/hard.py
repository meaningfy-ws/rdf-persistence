"""The hard check (task 1.6): IRIs, titles, descriptions, meanings, paths, IRI types and mixins of the schema."""

import re
from collections.abc import Iterator
from enum import Enum
from functools import cache
from pathlib import Path

import yaml
from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    Element,
    PermissibleValue,
    SchemaDefinition,
    SlotDefinition,
    UniqueKey,
)
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind,
    GraphKind,
    ModuleKind,
    OnReferencedDelete,
    RpAnnotation,
    UniqueScope,
    WritesKind,
)
from rdf_persistence.iris.domain.layout import LAYOUT_WORDS
from rdf_persistence.persistence.services.list_parameters import CURSOR, FIELDS
from rdf_persistence.schema.services.schema import (
    AGGREGATE_ROOT,
    PACKAGE_DIR,
    SERVED_SCHEMAS,
    load_schema,
    slot_iri,
    slot_name_clashes,
    toolkit_carriers,
)
from rdf_persistence.schema.services.schema_annotations import (
    annotation,
    annotation_text,
    flag,
    is_bookkeeping,
    is_internal,
    is_tenant_root,
    workflow_name_of,
)
from rdf_persistence.schema.services.schema_families import (
    client_written_roots,
    family,
    family_listable_slots,
    write_form,
    write_set,
)
from rdf_persistence.schema.services.schema_roots import (
    aggregate_roots,
    iri_type_of,
    is_scoped,
    keyed_roots,
    owned_classes,
    root_classes,
    served_roots,
)
from rdf_persistence.schema.services.schema_slots import (
    holds_lang_string,
    holds_owned_part,
    holds_text,
    is_lang_range,
    is_toolkit_schema,
    label_slots,
    own_classes,
    own_schemas,
)
from rdf_persistence_generation.checks.application import application_problems
from rdf_persistence_generation.checks.boundary import technical_classes
from rdf_persistence_generation.checks.default_instance import default_instance_problems
from rdf_persistence_generation.checks.form_hints import form_hint_problems
from rdf_persistence_generation.checks.toolkit_filled import toolkit_filled_problems
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem
from rdf_persistence_generation.schema_reading import UNDER_WORKFLOW, inherits_from_metamodel

QUOTES = ('"', "'")  # the styles of a quoted YAML scalar

# The metaslot each element rule requires: a rule id is not an attribute name.
ELEMENT_METASLOTS = ((HardRule.TITLE, "title"), (HardRule.DESCRIPTION, "description"))
VALUE_METASLOTS = (*ELEMENT_METASLOTS, (HardRule.MEANING, "meaning"))
DESCRIBED = "Described"
CORE_MODEL = PACKAGE_DIR / "model" / "rp_core.yaml"
URL_SEGMENT = "url_segment"  # the slot of rp_core whose pattern every route segment follows
BOOLEAN = ("true", "false")
LABEL = "label"  # the key of a summary that holds a label slot's value
VERSION_KEY = "version"  # the root key of a schema's YAML source that holds its version
RESERVED_PREFIX = "rp-"  # the segments of the toolkit's own roots, such as rp-comments
SEGMENT_ANNOTATIONS = (
    RpAnnotation.RP_PATH,
    RpAnnotation.RP_IRI_TYPE,
)  # the ones a segment of a route or IRI
SLOT_NAME_PATTERN = (
    "^[a-z][a-z0-9_]*$"  # a snake_case LinkML slot name, the value of rp_dependent_on
)
SLOT_NAMES_PATTERN = (
    "^[a-z][a-z0-9_]*( [a-z][a-z0-9_]*)*$"  # snake_case slot names, one space apart: rp_derived
)
POSITIVE_INTEGER_PATTERN = "^[1-9][0-9]*$"  # rp_max_file_bytes
PATTERNED_ANNOTATIONS = (
    *SEGMENT_ANNOTATIONS,
    RpAnnotation.WORKFLOW,
    RpAnnotation.RP_DEPENDENT_ON,
    RpAnnotation.RP_DERIVED,
    RpAnnotation.RP_MAX_FILE_BYTES,
)
# Read from the toolkit's own metamodel only (permissible values); `vocabulary.media_types` checks it at import.
METAMODEL_ANNOTATIONS = (RpAnnotation.MEDIA_TYPE,)
# Every annotation the toolkit reads, and the values it accepts (the enums of rp_core). rp_path takes
# a pattern instead, checked on its own.
ALLOWED_ANNOTATIONS = {
    RpAnnotation.DATABASE: tuple(kind.value for kind in DatabaseKind),
    RpAnnotation.GRAPH: tuple(kind.value for kind in GraphKind),
    RpAnnotation.MODULE_KIND: tuple(kind.value for kind in ModuleKind),
    RpAnnotation.RP_WRITES: tuple(kind.value for kind in WritesKind),
    RpAnnotation.RP_ON_REFERENCED_DELETE: tuple(kind.value for kind in OnReferencedDelete),
    RpAnnotation.OWNED: BOOLEAN,
    RpAnnotation.INTERNAL: BOOLEAN,
    RpAnnotation.RP_UNLABELLED: BOOLEAN,
    RpAnnotation.BOOKKEEPING: BOOLEAN,
    RpAnnotation.TOOLKIT_FILLED: BOOLEAN,
    RpAnnotation.PAYLOAD: BOOLEAN,
    RpAnnotation.RP_UNIQUE_SCOPE: tuple(scope.value for scope in UniqueScope),
    RpAnnotation.RP_LOADED_GRAPH: BOOLEAN,
    RpAnnotation.RP_SUMMARY: BOOLEAN,
    RpAnnotation.RP_LOOKUP: BOOLEAN,
    RpAnnotation.RP_SEARCH: BOOLEAN,
}
# The keys of a summary the toolkit writes itself (D-7); a slot of any of these names cannot be one.
SUMMARY_KEYS = frozenset({"iri", "type", "rp_path", "id", "label"})
# The annotations of the generation metamodel the check reads, and their values (D-52).
GENERATION_ALLOWED_ANNOTATIONS: dict[Enum, tuple[str, ...]] = {
    GenerationAnnotation.FIELD_NAME: ("slot",),
    GenerationAnnotation.DEFAULT_INSTANCE: ("true", "false"),  # a boolean, read case-blind (D-55)
}


def _has_default_prefix(schema: SchemaDefinition) -> bool:
    return bool(schema.default_prefix) and schema.default_prefix in (schema.prefixes or {})


def _element_problems(
    element: object, name: str, explicit_iri: str | None, schema: SchemaDefinition
) -> Iterator[CheckProblem]:
    if not explicit_iri and not _has_default_prefix(schema):
        yield rule_problem(
            HardRule.IRI, name, "no IRI: no explicit URI and no default_prefix in prefixes"
        )
    for rule, metaslot in ELEMENT_METASLOTS:
        if not getattr(element, metaslot, None):
            yield rule_problem(rule, name, f"no {metaslot}")


def _unique_key_problems(cls: ClassDefinition) -> Iterator[CheckProblem]:
    """A key name ends up in the names of generated validators, so it must be an identifier."""
    for key in cls.unique_keys.values():
        name = str(key.unique_key_name)
        if not (name.isidentifier() and name.isascii()):
            yield rule_problem(
                HardRule.UNIQUE_KEY, cls.name, f"unique key {name!r} is not an identifier"
            )


def _bad_key_slot(view: SchemaView, root: ClassDefinition, slot_name: str) -> str | None:
    """Why the slot cannot be part of a key across aggregates of ``root``; None when it can."""
    slot = next((s for s in view.class_induced_slots(root.name) if s.name == slot_name), None)
    if slot is None:
        return f"slot {slot_name!r} is not a slot of {root.name}"
    reasons = (
        (is_lang_range(view, slot.range), "a language string (its tag is no part of a key)"),
        (slot.multivalued, "multivalued"),
        (slot.identifier, "the identifier, written as the subject"),
        (is_bookkeeping(slot), "bookkeeping"),
        (holds_owned_part(view, slot), "an owned part"),
    )
    found = next((reason for hit, reason in reasons if hit), None)
    return None if found is None else f"slot {slot_name!r} is {found}"


def _scoped_key_reasons(
    view: SchemaView, key: UniqueKey, below: list[ClassDefinition]
) -> Iterator[str]:
    """Why the scoped ``key`` cannot be enforced across the aggregates of the roots ``below`` its class."""
    scope, allowed = RpAnnotation.RP_UNIQUE_SCOPE, ALLOWED_ANNOTATIONS[RpAnnotation.RP_UNIQUE_SCOPE]
    if (value := annotation_text(key, scope)) not in allowed:
        yield f"{scope.value}: {value!r} is not one of {allowed}"
    if not below:
        yield "it is on a class that is neither a tenant-database aggregate root nor an ancestor of one"
    if key.consider_nulls_inequal is False and value != UniqueScope.TENANT.value:
        yield f"consider_nulls_inequal: false needs {scope.value}: {UniqueScope.TENANT.value}"
    for root in below:
        for slot in key.unique_key_slots:
            if (reason := _bad_key_slot(view, root, str(slot))) is not None:
                yield reason


def _key_problems(
    view: SchemaView, cls: ClassDefinition, roots: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    """PD-2: a key across aggregates must enforce something; a root's in-aggregate key would not."""
    below = [root for root in roots if cls.name in view.class_ancestors(root.name)]
    for key in cls.unique_keys.values():
        name = str(key.unique_key_name)
        if is_scoped(key):
            reasons = list(_scoped_key_reasons(view, key, below))
        elif cls in roots:
            scope = f"{RpAnnotation.RP_UNIQUE_SCOPE.value}: {UniqueScope.TENANT.value}"
            reasons = [f"on a root it needs {scope}"]
        else:
            continue
        for reason in dict.fromkeys(reasons):
            yield rule_problem(HardRule.UNIQUE_KEY, cls.name, f"unique key {name!r}: {reason}")


def _schema_problems(schema: SchemaDefinition) -> Iterator[CheckProblem]:
    for cls in schema.classes.values():
        yield from _element_problems(cls, cls.name, cls.class_uri, schema)
        for attribute in cls.attributes.values():
            yield from _element_problems(attribute, attribute.name, attribute.slot_uri, schema)
        yield from _unique_key_problems(cls)
    for slot in schema.slots.values():
        yield from _element_problems(slot, slot.name, slot.slot_uri, schema)
    for enum in schema.enums.values():
        yield from _element_problems(enum, enum.name, enum.enum_uri, schema)
        for value in enum.permissible_values.values():
            yield from _value_problems(enum.name, value)


def _value_problems(enum: str, value: PermissibleValue) -> Iterator[CheckProblem]:
    name = value.text
    for rule, metaslot in VALUE_METASLOTS:
        if not getattr(value, metaslot, None):
            yield rule_problem(rule, name, f"permissible value of {enum} has no {metaslot}")


def _annotated_elements(schema: SchemaDefinition) -> Iterator[Element]:
    yield schema
    for cls in schema.classes.values():
        yield cls
        yield from cls.attributes.values()
    yield from schema.slots.values()
    yield from schema.enums.values()


@cache
def segment_pattern() -> str:
    """The pattern an ``rp_path`` or ``rp_iri_type`` value must match: the one of the metamodel's ``url_segment`` slot."""
    return str(load_schema(CORE_MODEL).get_slot(URL_SEGMENT).pattern)


def pattern_of(tag: Enum) -> str:
    """The pattern the value of a patterned annotation must match: slot names for ``rp_dependent_on`` and ``rp_derived``, else a URL segment."""
    if tag == RpAnnotation.RP_DERIVED:
        return SLOT_NAMES_PATTERN
    if tag == RpAnnotation.RP_MAX_FILE_BYTES:
        return POSITIVE_INTEGER_PATTERN
    return SLOT_NAME_PATTERN if tag == RpAnnotation.RP_DEPENDENT_ON else segment_pattern()


def _lowered(element: object, tag: Enum) -> str | None:
    """The lower-cased value of the element's annotation ``tag``, of either annotation enum."""
    text = annotation_text(element, tag)
    return None if text is None else text.lower()


def _annotation_problems(schema: SchemaDefinition) -> Iterator[CheckProblem]:
    for element in _annotated_elements(schema):
        name = str(element.name)
        for tag, allowed in (*ALLOWED_ANNOTATIONS.items(), *GENERATION_ALLOWED_ANNOTATIONS.items()):
            value = _lowered(element, tag)
            if value is not None and value not in allowed:
                yield rule_problem(
                    HardRule.ANNOTATION, name, f"{tag.value}: {value!r} is not one of {allowed}"
                )
        for tag in PATTERNED_ANNOTATIONS:
            text = annotation_text(element, tag)
            pattern = pattern_of(tag)
            if text is not None and not re.fullmatch(pattern, text):
                yield rule_problem(
                    HardRule.ANNOTATION,
                    name,
                    f"{tag.value}: {text!r} does not match {pattern}",
                )
        yield from form_hint_problems(element, segment_pattern())


def _inherited_path(view: SchemaView, cls: ClassDefinition) -> bool:
    ancestry = view.class_ancestors(cls.name, mixins=False)
    return any(annotation(view.get_class(name), RpAnnotation.RP_PATH) for name in ancestry)


def _path_problems(view: SchemaView, roots: list[ClassDefinition]) -> Iterator[CheckProblem]:
    for root in roots:
        if not is_tenant_root(root) and not _inherited_path(view, root):
            yield rule_problem(
                HardRule.RP_PATH, root.name, "an aggregate root needs the rp_path annotation"
            )


def _described_problems(
    view: SchemaView, classes: list[ClassDefinition], roots: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    own = {cls.name for cls in classes}
    owned = owned_classes(view, classes)
    for cls in roots + [c for c in classes if c.name in owned and c not in roots]:
        if inherits_from_metamodel(view, cls, own):
            continue
        if DESCRIBED not in view.class_ancestors(cls.name):
            yield rule_problem(
                HardRule.DESCRIBED, cls.name, "a root or owned class includes Described"
            )


def _iri_type_problems(
    view: SchemaView, classes: list[ClassDefinition], roots: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    """PD-8: roots and owned classes (the ones the toolkit mints IRIs for) have distinct, unreserved types."""
    owned = owned_classes(view, classes)
    minted = [
        cls
        for cls in classes
        if (cls in roots or cls.name in owned) and not cls.mixin and not cls.abstract
    ]
    by_type: dict[str, list[str]] = {}
    for cls in minted:
        by_type.setdefault(iri_type_of(cls), []).append(cls.name)
    for iri_type, names in by_type.items():
        if iri_type in LAYOUT_WORDS:
            yield rule_problem(
                HardRule.IRI_TYPE, names[0], f"the type {iri_type!r} is reserved by the IRI layout"
            )
        if len(names) > 1:
            yield rule_problem(
                HardRule.IRI_TYPE, names[0], f"{', '.join(names)} share the type {iri_type!r}"
            )


def _reserved_segment_problems(cls: ClassDefinition) -> Iterator[CheckProblem]:
    """PD-11: the toolkit's own roots use the ``rp-`` prefix, so an application's path or type may not."""
    for tag in SEGMENT_ANNOTATIONS:
        text = annotation_text(cls, tag)
        if text is not None and text.startswith(RESERVED_PREFIX):
            yield rule_problem(
                HardRule.RESERVED_SEGMENT,
                cls.name,
                f"{tag.value}: {text!r} starts with {RESERVED_PREFIX!r}, which the toolkit's own "
                f"roots use; rename it without that prefix",
            )


def _workflow_problems(
    view: SchemaView, cls: ClassDefinition, roots: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    """PD-18: the ``workflow`` annotation and the ``UnderWorkflow`` mixin go together on an aggregate root."""
    tag = RpAnnotation.WORKFLOW.value
    ancestors = view.class_ancestors(cls.name)
    if annotation_text(cls, RpAnnotation.WORKFLOW) is not None:
        yield from _annotated_workflow_problems(cls, ancestors)
    elif cls in roots and UNDER_WORKFLOW in ancestors and workflow_name_of(view, cls.name) is None:
        yield rule_problem(
            HardRule.WORKFLOW,
            cls.name,
            f"includes {UNDER_WORKFLOW} with no workflow: add the annotation {tag}: <name>",
        )


def _annotated_workflow_problems(
    cls: ClassDefinition, ancestors: list[str]
) -> Iterator[CheckProblem]:
    """A class that names a workflow is an aggregate root, not the tenant root, with the mixin."""
    tag = RpAnnotation.WORKFLOW.value
    if is_tenant_root(cls):
        yield rule_problem(
            HardRule.WORKFLOW, cls.name, f"the tenant root has no workflow: remove {tag}"
        )
    elif AGGREGATE_ROOT not in ancestors:
        yield rule_problem(
            HardRule.WORKFLOW,
            cls.name,
            f"a {tag} goes only on an aggregate root (not the tenant root): "
            f"remove {tag} or include AggregateRoot",
        )
    elif UNDER_WORKFLOW not in ancestors:
        yield rule_problem(
            HardRule.WORKFLOW, cls.name, f"{tag} needs the mixin: include {UNDER_WORKFLOW}"
        )


def _bad_derived_slot(view: SchemaView, cls: ClassDefinition, slot_name: str) -> str | None:
    """Why a write transformer cannot fill the slot of ``cls``; None when it can."""
    slot = next((s for s in view.class_induced_slots(cls.name) if s.name == slot_name), None)
    if slot is None:
        return f"{slot_name!r} is no slot of {cls.name}"
    reasons = (
        (slot.identifier, "the identifier, which the service mints"),
        (is_internal(slot), "internal"),
        (is_bookkeeping(slot), "bookkeeping"),
    )
    found = next((reason for hit, reason in reasons if hit), None)
    return None if found is None else f"{slot_name!r} is {found}"


def _derived_problems(
    view: SchemaView, cls: ClassDefinition, written: set[str]
) -> Iterator[CheckProblem]:
    """D-5: ``rp_derived`` names induced, client-sendable slots, on a client-written served root or its ``is_a`` ancestor."""
    tag = RpAnnotation.RP_DERIVED
    text = annotation_text(cls, tag)
    if text is None or not re.fullmatch(SLOT_NAMES_PATTERN, text):
        return  # a value that breaks the pattern is refused by `_annotation_problems`
    if cls.name not in written:
        yield rule_problem(
            HardRule.ANNOTATION,
            cls.name,
            f"{tag.value}: {text!r} is on a class that is neither a client-written served root "
            "nor an ancestor of one",
        )
    for slot_name in dict.fromkeys(text.split()):
        if (reason := _bad_derived_slot(view, cls, slot_name)) is not None:
            yield rule_problem(HardRule.ANNOTATION, cls.name, f"{tag.value}: {text!r}: {reason}")


def _summary_reason(
    slot: SlotDefinition, listable: dict[str, SlotDefinition], labels: set[str]
) -> str | None:
    """Why ``slot`` cannot be a summary slot of a class whose listing takes ``listable``; None when it can (D-5)."""
    name = underscore(slot.name)
    if name in SUMMARY_KEYS and not (name == LABEL and name in labels):
        return f"{name!r} is a key of a summary: rename the slot"
    if name not in listable:
        return f"{name!r} is not a slot the listing takes (the identifier, an owned part, an internal or a bookkeeping slot)"
    return None


def _lookup_reason(
    view: SchemaView, slot: SlotDefinition, listable: dict[str, SlotDefinition]
) -> str | None:
    """Why ``slot`` cannot be a lookup slot of a class whose listing takes ``listable``; None when it can (D-5)."""
    name = underscore(slot.name)
    if slot.identifier:
        return f"{name!r} is the identifier, which a lookup always matches exactly"
    if name not in listable:
        return f"{name!r} is not a slot the listing takes (an owned part, an internal or a bookkeeping slot)"
    if not (holds_text(view, slot) or holds_lang_string(view, slot)):
        return f"{name!r} is neither text nor a language string"
    return None


def _search_reason(
    view: SchemaView, slot: SlotDefinition, listable: dict[str, SlotDefinition]
) -> str | None:
    """Why ``slot`` cannot be a search slot: the lookup's reasons, the identifier's worded for search (DEC-4)."""
    if slot.identifier:
        return f"{underscore(slot.name)!r} is the identifier, which is never a search slot"
    return _lookup_reason(view, slot, listable)


def _mark_problems(view: SchemaView, cls: ClassDefinition) -> Iterator[CheckProblem]:
    """D-5: the slots ``cls`` marks ``rp_summary`` or ``rp_lookup`` are ones a summary or a lookup can carry."""
    listable = family_listable_slots(view, cls)
    labels = {underscore(slot.name) for slot in label_slots(view, cls)}
    for slot in view.class_induced_slots(cls.name):
        for tag, reason in (
            (RpAnnotation.RP_SUMMARY, _summary_reason(slot, listable, labels)),
            (RpAnnotation.RP_LOOKUP, _lookup_reason(view, slot, listable)),
            (RpAnnotation.RP_SEARCH, _search_reason(view, slot, listable)),
        ):
            if flag(slot, tag) and reason:
                yield rule_problem(HardRule.ANNOTATION, cls.name, f"{tag.value}: slot {reason}")


def warning_problems(view: SchemaView, folder: Path) -> list[CheckProblem]:
    """What the generator warns about and does not refuse (D-19, D-33 S1-10).

    A listable slot of a served class named like a reserved listing parameter (``fields``,
    ``cursor``): over HTTP the parameter wins, so the slot can no longer be filtered on; ``Session.find``
    and the rules still can.
    """
    classes = _stored_classes(own_schemas(view, folder), folder)
    return [
        CheckProblem(
            element=cls.name,
            message=f"slot {name!r} is named like the reserved listing parameter {name!r}: "
            "a listing over HTTP cannot filter on it; Session.find and rules still can",
        )
        for cls in aggregate_roots(view, classes)
        if annotation_text(cls, RpAnnotation.RP_PATH)
        for name in sorted(family_listable_slots(view, cls))
        if name in (FIELDS, CURSOR)
    ]


def _client_written(view: SchemaView) -> set[str]:
    """The classes of the family of a client-written served root, and that root's ``is_a`` ancestors (D-19)."""
    roots = [root.name for root in client_written_roots(view)]
    return {
        *(kind.name for root in roots for kind in family(view, root)),
        *(ancestor for root in roots for ancestor in view.class_ancestors(root, mixins=False)),
    }


def _reserved_served_types() -> set[str]:
    """The names of the classes and enums the served schemas declare, which a declared name may not take."""
    served = [load_schema(path).schema for path in SERVED_SCHEMAS]
    return {name for schema in served for name in (*schema.classes, *schema.enums)}


def _write_form_problems(
    view: SchemaView, folder: Path, classes: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    """D-5: no class or served type is named like the write form, or the write family, of a class that has one."""
    written = write_set(view, folder)
    declared = {cls.name for cls in classes}
    reserved = _reserved_served_types()
    families = {root.name for root in served_roots(view)} & set(written)
    for name in written:
        yield from _name_clash(write_form(name), "write form", name, declared, reserved)
    for name in sorted(families):
        yield from _name_clash(
            f"{write_form(name)}Family", "write family", name, declared, reserved
        )


def _name_clash(
    taken: str, kind: str, of: str, declared: set[str], reserved: set[str]
) -> Iterator[CheckProblem]:
    """The problem when ``taken``, the ``kind`` of ``of``, is the name of a declared class or a served type."""
    if taken in declared:
        yield rule_problem(HardRule.WRITE_FORM, taken, f"{taken} is the {kind} of {of}")
    elif taken in reserved:
        yield rule_problem(
            HardRule.WRITE_FORM, of, f"its {kind} {taken} is a type the service serves"
        )


def _class_problems(
    view: SchemaView, classes: list[ClassDefinition], folder: Path
) -> Iterator[CheckProblem]:
    roots = aggregate_roots(view, classes)
    keyed = keyed_roots(view, classes)
    written = _client_written(view)
    yield from toolkit_filled_problems(view, classes)
    if classes:
        yield from _write_form_problems(view, folder, classes)
    for cls in classes:
        yield from _derived_problems(view, cls, written)
        yield from _key_problems(view, cls, keyed)
        yield from _reserved_segment_problems(cls)
        yield from _workflow_problems(view, cls, roots)
    for root in roots:
        yield from _mark_problems(view, root)
    yield from _path_problems(view, roots)
    yield from application_problems(view, classes, roots)
    yield from _described_problems(view, classes, roots)
    yield from _iri_type_problems(view, classes, roots)


def _version_problems(view: SchemaView) -> Iterator[CheckProblem]:
    """The root schema's ``version`` is a quoted string in the YAML source (PD-1): ``1.10`` is read as 1.1."""
    rule = HardRule.QUOTED_VERSION
    if not view.schema.source_file:
        yield rule_problem(
            rule, str(view.schema.name), "has no source file to read the `version:` from"
        )
        return
    source = Path(str(view.schema.source_file))
    name = source.name
    root = yaml.compose(source.read_text(encoding="utf-8"))
    if not isinstance(root, yaml.MappingNode):
        yield rule_problem(rule, name, "must be a YAML mapping with a root `version:`")
        return
    version = next((value for key, value in root.value if key.value == VERSION_KEY), None)
    if version is None:
        yield rule_problem(rule, name, "a target with migrations needs a root `version:`")
    elif version.style not in QUOTES:
        yield rule_problem(
            rule,
            name,
            f'`version: {version.value}` must be a quoted string (`version: "{version.value}"`): '
            "an unquoted number loses its zeros",
        )


def stored_schema_problems(
    view: SchemaView, folder: Path, migrations: Path | None
) -> list[CheckProblem]:
    """The declarations a stored schema needs (PD-1, PD-14).

    A target whose own modules define a root class sets ``migrations`` (the folder, read with
    ``config.migrations_folder``); a target that sets it has a quoted root ``version``.
    """
    if migrations:
        return list(_version_problems(view))
    roots = [cls.name for cls in root_classes(view, folder)]
    if not roots:
        return []
    return [
        rule_problem(
            HardRule.MIGRATIONS_FOLDER,
            ", ".join(roots),
            "a target that stores its own root classes needs a `migrations` folder in its "
            "[tool.rp-generate] entry",
        )
    ]


def _stored_classes(schemas: list[SchemaDefinition], folder: Path) -> list[ClassDefinition]:
    """The classes the root and owned-class rules apply to: none of the toolkit's own (PD-23), none of a technical module (D-49)."""
    if is_toolkit_schema(folder, roots=toolkit_roots()):
        return []
    exempt = {id(cls) for cls in technical_classes(schemas)}
    return [cls for cls in own_classes(schemas) if id(cls) not in exempt]


def hard_problems(view: SchemaView, folder: Path) -> list[CheckProblem]:
    """Every problem of the schemas kept in ``folder``, in a stable order.

    The toolkit's own schemas get the element rules but not the root and owned-class rules (PD-23);
    nor do the classes of a module annotated ``module_kind: technical``, which are never stored (D-49).
    """
    schemas = own_schemas(view, folder)
    classes = _stored_classes(schemas, folder)
    own = {schema.name for schema in schemas}
    return [
        *(p for schema in schemas for p in _schema_problems(schema)),
        *(p for schema in schemas for p in _annotation_problems(schema)),
        *default_instance_problems(view, schemas),
        *_class_problems(view, classes, folder),
        *_slot_name_problems(view, own),
        *_slot_iri_problems(view, own),
    ]


def _slots_by_iri(view: SchemaView) -> dict[str, set[tuple[str, str]]]:
    """An index: IRI -> (slot name, module name), module by module, the identifiers left out (DEC-2)."""
    view.imports_closure()
    by_iri: dict[str, set[tuple[str, str]]] = {}
    for schema in view.schema_map.values():
        for slot in _declared_slots(schema):
            iri = slot_iri(view, schema, slot)
            by_iri.setdefault(iri, set()).add((str(slot.name), schema.name))
    return by_iri


def _declared_slots(schema: SchemaDefinition) -> Iterator[SlotDefinition]:
    """The slots and the class attributes ``schema`` declares, but not those marked ``identifier``."""
    attributes = (attr for cls in schema.classes.values() for attr in cls.attributes.values())
    return (slot for slot in (*schema.slots.values(), *attributes) if not slot.identifier)


def _slot_iri_problems(view: SchemaView, own: set[str]) -> Iterator[CheckProblem]:
    """Two slots of different names on one IRI, when one of them is declared in ``own`` (#206)."""
    for iri, declarations in sorted(_slots_by_iri(view).items()):
        mine = sorted(name for name, module in declarations if module in own)
        if mine and len({name for name, _ in declarations}) > 1:
            listed = ", ".join(f"{name} of {module}" for name, module in sorted(declarations))
            message = f"the slots {listed} resolve to {iri}: reuse one slot, or give the other its own slot_uri"
            yield rule_problem(HardRule.SLOT_IRI, mine[0], message)


def _slot_name_problems(view: SchemaView, own: set[str]) -> Iterator[CheckProblem]:
    """An application slot named like a toolkit slot a toolkit class carries, with another IRI (#278)."""
    for schema, slot, key, theirs in slot_name_clashes(view):
        carriers = toolkit_carriers(view, str(theirs.name))
        if schema.name not in own or not carriers:
            continue  # an uncarried toolkit slot gave way to the application's (load_schema)
        toolkit = view.schema_map[key]
        yield rule_problem(
            HardRule.TOOLKIT_SLOT_NAME,
            str(slot.name),
            f"the slot {slot.name} of {schema.name} (<{slot_iri(view, schema, slot)}>) takes the "
            f"name of the toolkit slot {theirs.name} of {toolkit.name} "
            f"(<{slot_iri(view, toolkit, theirs)}>), which {', '.join(carriers)} carries: "
            "rename the application slot",
        )
