import re
from collections.abc import Iterator
from pathlib import Path

from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
)
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import (
    RpAnnotation,
)
from rdf_persistence.iris.domain.layout import LAYOUT_WORDS
from rdf_persistence.schema.services.schema import (
    AGGREGATE_ROOT,
    SERVED_SCHEMAS,
    load_schema,
)
from rdf_persistence.schema.services.schema_annotations import (
    annotation,
    annotation_text,
    is_bookkeeping,
    is_internal,
    is_tenant_root,
    workflow_name_of,
)
from rdf_persistence.schema.services.schema_families import (
    client_written_roots,
    family,
    write_form,
    write_set,
)
from rdf_persistence.schema.services.schema_roots import (
    aggregate_roots,
    iri_type_of,
    is_stored_file,
    keyed_roots,
    owned_classes,
    served_roots,
)
from rdf_persistence_generation.checks.application import application_problems
from rdf_persistence_generation.checks.extension import extension_problems
from rdf_persistence_generation.checks.hard.annotations import (
    SEGMENT_ANNOTATIONS,
    SLOT_NAMES_PATTERN,
)
from rdf_persistence_generation.checks.hard.keys import key_problems
from rdf_persistence_generation.checks.hard.marks import mark_problems
from rdf_persistence_generation.checks.toolkit_filled import toolkit_filled_problems
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem
from rdf_persistence_generation.schema_reading import UNDER_WORKFLOW, inherits_from_metamodel

DESCRIBED = "Described"


RESERVED_PREFIX = "rp-"  # the segments of the toolkit's own roots, such as rp-comments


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
        yield from _undescribed_problems(view, cls, own)


def _undescribed_problems(
    view: SchemaView, cls: ClassDefinition, own: set[str]
) -> Iterator[CheckProblem]:
    if inherits_from_metamodel(view, cls, own):
        return
    if DESCRIBED not in view.class_ancestors(cls.name):
        yield rule_problem(HardRule.DESCRIBED, cls.name, "a root or owned class includes Described")


def _minted_classes(
    view: SchemaView, classes: list[ClassDefinition], roots: list[ClassDefinition]
) -> list[ClassDefinition]:
    owned = owned_classes(view, classes)
    return [
        cls
        for cls in classes
        if (cls in roots or cls.name in owned) and not cls.mixin and not cls.abstract
    ]


def _iri_type_problems(
    view: SchemaView, classes: list[ClassDefinition], roots: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    """PD-8: roots and owned classes (the ones the toolkit mints IRIs for) have distinct, unreserved types."""
    by_type: dict[str, list[str]] = {}
    for cls in _minted_classes(view, classes, roots):
        by_type.setdefault(iri_type_of(cls), []).append(cls.name)
    yield from _type_clashes(by_type)


def _type_clashes(by_type: dict[str, list[str]]) -> Iterator[CheckProblem]:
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
    found = _first_reason(reasons)
    return None if found is None else f"{slot_name!r} is {found}"


def _first_reason(reasons: tuple[tuple[object, str], ...]) -> str | None:
    return next((reason for hit, reason in reasons if hit), None)


def _derived_problems(
    view: SchemaView, cls: ClassDefinition, derivable: set[str]
) -> Iterator[CheckProblem]:
    """D-5: ``rp_derived`` names induced, client-sendable slots, on a class ``_derivable`` answers."""
    tag = RpAnnotation.RP_DERIVED
    text = annotation_text(cls, tag)
    if text is None or not re.fullmatch(SLOT_NAMES_PATTERN, text):
        return  # a value that breaks the pattern is refused by `annotation_problems`
    if cls.name not in derivable:
        yield rule_problem(
            HardRule.ANNOTATION,
            cls.name,
            f"{tag.value}: {text!r} is on a class that is neither a client-written served root, "
            "a file class nor an ancestor of one",
        )
    yield from _derived_slot_problems(view, cls, text)


def _derived_slot_problems(
    view: SchemaView, cls: ClassDefinition, text: str
) -> Iterator[CheckProblem]:
    tag = RpAnnotation.RP_DERIVED
    for slot_name in dict.fromkeys(text.split()):
        if (reason := _bad_derived_slot(view, cls, slot_name)) is not None:
            yield rule_problem(HardRule.ANNOTATION, cls.name, f"{tag.value}: {text!r}: {reason}")


def _derivable(view: SchemaView) -> set[str]:
    """The classes of the family of a client-written served root or a served file class, and that root's ``is_a`` ancestors (D-19, file-hooks D-5)."""
    files = [root for root in served_roots(view) if is_stored_file(view, root)]
    roots = [root.name for root in (*client_written_roots(view), *files)]
    return {*_family_names(view, roots), *_ancestor_names(view, roots)}


def _family_names(view: SchemaView, roots: list[str]) -> Iterator[str]:
    return (kind.name for root in roots for kind in family(view, root))


def _ancestor_names(view: SchemaView, roots: list[str]) -> Iterator[str]:
    return (ancestor for root in roots for ancestor in view.class_ancestors(root, mixins=False))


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


def class_problems(
    view: SchemaView, classes: list[ClassDefinition], folder: Path
) -> Iterator[CheckProblem]:
    roots = aggregate_roots(view, classes)
    keyed = keyed_roots(view, classes)
    derivable = _derivable(view)
    yield from toolkit_filled_problems(view, classes)
    yield from extension_problems(view)
    if classes:
        yield from _write_form_problems(view, folder, classes)
    for cls in classes:
        yield from _derived_problems(view, cls, derivable)
        yield from key_problems(view, cls, keyed)
        yield from _reserved_segment_problems(cls)
        yield from _workflow_problems(view, cls, roots)
    for root in roots:
        yield from mark_problems(view, root)
    yield from _path_problems(view, roots)
    yield from application_problems(view, classes, roots)
    yield from _described_problems(view, classes, roots)
    yield from _iri_type_problems(view, classes, roots)
