from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import ModuleKind, RpAnnotation
from rdf_persistence.schema.services.schema import AGGREGATE_ROOT
from rdf_persistence.schema.services.schema_annotations import (
    ACTIVITY,
    annotation,
    is_owned,
    is_tenant_root,
)
from rdf_persistence.schema.services.schema_roots import aggregate_roots, owned_classes
from rdf_persistence.schema.services.schema_slots import declared_slots
from rdf_persistence_generation.checks.boundary.kinds import VALUE, kind_of
from rdf_persistence_generation.generated.rp_generation import BoundaryRule, CheckProblem
from rdf_persistence_generation.problems import rule_problem

# Classes reached by IRI, never owned (PD-23).
REFERENCE_CLASSES = ("Principal", ACTIVITY)

_NO_TECHNICAL_OR_ACCESS = (ModuleKind.TECHNICAL.value, ModuleKind.ACCESS.value)
# DEC-3, by the module's own kind: (the kinds it must not import, the hint appended to the problem).
# A plain mapping, not a class: the repository declares data classes in LinkML.
IMPORT_RULES: dict[str, tuple[tuple[str, ...], str]] = {
    ModuleKind.DOMAIN.value: (_NO_TECHNICAL_OR_ACCESS, ""),
    VALUE: (_NO_TECHNICAL_OR_ACCESS, ": move the class into a value or domain module"),
}


def _is_activity(view: SchemaView, class_name: str) -> bool:
    return ACTIVITY in view.class_ancestors(class_name)


def _use_cases(view: SchemaView, classes: list[ClassDefinition]) -> set[str]:
    """A use case is a message, never stored by itself (PD-20), so it needs no owner."""
    return {cls.name for cls in classes if _is_activity(view, cls.name)}


def _needs_no_owner(cls: ClassDefinition, kept: set[str]) -> bool:
    return bool(cls.mixin or cls.abstract or cls.name in kept or is_tenant_root(cls))


def ownership_problems(
    view: SchemaView, classes: list[ClassDefinition], technical: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    """Technical classes are exempt, and what they own does not count: a request shape is never stored."""
    exempt = {id(cls) for cls in technical}
    stored = [cls for cls in classes if id(cls) not in exempt]
    roots = {root.name for root in aggregate_roots(view, classes)}
    kept = roots | owned_classes(view, stored) | _use_cases(view, stored)
    for cls in stored:
        if _needs_no_owner(cls, kept):
            continue
        yield rule_problem(
            BoundaryRule.OWNERSHIP, cls.name, "is neither an aggregate root nor owned by any root"
        )


def _may_be_referred_to(view: SchemaView, range_: str) -> bool:
    ancestors = view.class_ancestors(range_)
    return AGGREGATE_ROOT in ancestors or any(name in ancestors for name in REFERENCE_CLASSES)


def _is_unowned_reference(
    view: SchemaView, slot: SlotDefinition, homes: dict[str, tuple[str, str]]
) -> bool:
    is_class_range = slot.range in view.all_classes() and str(slot.range) not in homes
    return is_class_range and not is_owned(slot) and not _may_be_referred_to(view, slot.range)


def reference_problems(
    view: SchemaView, classes: list[ClassDefinition], homes: dict[str, tuple[str, str]]
) -> Iterator[CheckProblem]:
    """A slot over a never-stored class is the holding rule's to report, so it is skipped here (D-2)."""
    for cls in classes:
        induced = {slot.name: slot for slot in view.class_induced_slots(cls.name)}
        for name in sorted(declared_slots(cls) & induced.keys()):
            slot = induced[name]
            if _is_unowned_reference(view, slot, homes):
                yield rule_problem(
                    BoundaryRule.REFERENCE,
                    name,
                    f"of {cls.name} points to {slot.range}, which is neither a root nor a reference class: "
                    f"annotate the slot owned: true to hold {slot.range} inline, "
                    f"or make {slot.range} an aggregate root, "
                    "or point the slot at a root, Principal or Activity",
                )


def _stored_use_cases(view: SchemaView, names: set[str]) -> set[str]:
    return {
        name
        for name in names
        if _is_activity(view, name) and AGGREGATE_ROOT not in view.class_ancestors(name)
    }


def direction_problems(view: SchemaView, classes: list[ClassDefinition]) -> Iterator[CheckProblem]:
    """PD-20: the stored model never refers to a use case, so a slot of a class that is not an activity does not range over one."""
    use_cases = _stored_use_cases(view, {cls.name for cls in classes})
    for cls in classes:
        if _is_activity(view, cls.name):
            continue
        induced = {slot.name: slot for slot in view.class_induced_slots(cls.name)}
        for name in sorted(declared_slots(cls) & induced.keys()):
            if induced[name].range in use_cases:
                yield rule_problem(
                    BoundaryRule.ACTIVITY_DIRECTION,
                    name,
                    f"of {cls.name} ranges over {induced[name].range}, a use case: the stored model "
                    "does not refer to the activities module; "
                    "range over Activity, or move the slot to the activity class",
                )


def module_name(entry: str) -> str:
    """The module an ``imports`` entry names: its last segment, without a path or a prefix."""
    return entry.split("/")[-1].split(":")[-1]


def _imported(view: SchemaView, schema: SchemaDefinition) -> Iterator[SchemaDefinition]:
    by_name = {other.name: other for other in view.schema_map.values()}
    for imported in schema.imports:
        found = by_name.get(module_name(imported))
        if found is not None:
            yield found


def module_problems(view: SchemaView, schemas: list[SchemaDefinition]) -> Iterator[CheckProblem]:
    """A domain or value module imports no technical or access module (DEC-3); a value one is told where to go."""
    for schema in schemas:
        own_kind = kind_of(schema)
        if (rule := IMPORT_RULES.get(own_kind or "")) is None:
            continue
        forbidden, hint = rule
        for imported in _imported(view, schema):
            kind = annotation(imported, RpAnnotation.MODULE_KIND)
            if kind in forbidden:
                yield rule_problem(
                    BoundaryRule.MODULE_KIND,
                    schema.name,
                    f"is a {own_kind} module and imports {imported.name}, a {kind} module{hint}",
                )
