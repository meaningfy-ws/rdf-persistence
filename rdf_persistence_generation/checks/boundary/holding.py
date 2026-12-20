from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import ModuleKind
from rdf_persistence.schema.services.schema_annotations import is_tenant_root
from rdf_persistence.schema.services.schema_roots import aggregate_roots
from rdf_persistence.schema.services.schema_slots import declared_slots
from rdf_persistence_generation.checks.boundary.kinds import (
    NEVER_STORED,
    VALUE,
    kind_of,
    technical_classes,
)
from rdf_persistence_generation.generated.rp_generation import BoundaryRule, CheckProblem
from rdf_persistence_generation.problems import rule_problem


def _held_slots(
    view: SchemaView, cls: ClassDefinition, homes: dict[str, tuple[str, str]]
) -> Iterator[tuple[str, str]]:
    """The (slot, range) pairs of the slots ``cls`` declares that range over a never-stored class."""
    induced = {slot.name: slot for slot in view.class_induced_slots(cls.name)}
    for name in sorted(declared_slots(cls) & induced.keys()):
        if str(induced[name].range) in homes:
            yield name, str(induced[name].range)


WHY_NOT_HELD = {
    ModuleKind.TECHNICAL.value: "only a technical module holds a technical class",
    VALUE: "a stored class never holds a value",
}


def _may_hold(holder: str | None, held: str) -> bool:
    """A technical module holds anything; a value module holds a value; the rest hold neither (DEC-5)."""
    return holder == ModuleKind.TECHNICAL.value or (holder == VALUE and held == VALUE)


def _held_ancestors(
    view: SchemaView, cls: ClassDefinition, homes: dict[str, tuple[str, str]]
) -> Iterator[str]:
    """The never-stored classes ``cls`` extends by ``is_a`` or ``mixins``: a stored class inherits them whole."""
    for ancestor in view.class_ancestors(cls.name, reflexive=False):
        if str(ancestor) in homes:
            yield str(ancestor)


def _held_where(
    view: SchemaView, cls: ClassDefinition, homes: dict[str, tuple[str, str]]
) -> list[tuple[str, str]]:
    """The (held class, where it is held) pairs of ``cls``: by its slots, then by its ancestors."""
    return [
        (held, f"in the slot {name} of {cls.name}") for name, held in _held_slots(view, cls, homes)
    ] + [(held, f"as an ancestor of {cls.name}") for held in _held_ancestors(view, cls, homes)]


def holding_problems(
    view: SchemaView, schemas: list[SchemaDefinition], homes: dict[str, tuple[str, str]]
) -> Iterator[CheckProblem]:
    """D-55 (4), DEC-5: a stored module never holds a technical or value class, by a slot or by inheritance."""
    for schema in schemas:
        kind = kind_of(schema)
        for cls in schema.classes.values():
            for held, where in _held_where(view, cls, homes):
                home, held_kind = homes[held]
                if _may_hold(kind, held_kind):
                    continue
                yield rule_problem(
                    BoundaryRule.MODULE_KIND,
                    schema.name,
                    f"is a module of {kind or 'no'} kind and holds {held}, a class of the {held_kind} "
                    f"module {home}, {where}: {WHY_NOT_HELD[held_kind]}",
                )


def _declared_roots(
    view: SchemaView, schemas: list[SchemaDefinition], kind: str
) -> list[ClassDefinition]:
    """The classes of the modules of ``kind`` that are an aggregate root or a tenant root."""
    never_stored = technical_classes([s for s in schemas if kind_of(s) == kind])
    roots = {root.name for root in aggregate_roots(view, never_stored)}
    return [cls for cls in never_stored if cls.name in roots or is_tenant_root(cls)]


def never_stored_root_problems(
    view: SchemaView, schemas: list[SchemaDefinition]
) -> Iterator[CheckProblem]:
    """D-55 (4), DEC-2: a technical or value class is never stored, so it declares no root."""
    for kind in NEVER_STORED:
        for cls in _declared_roots(view, schemas, kind):
            yield rule_problem(
                BoundaryRule.MODULE_KIND,
                cls.name,
                f"is an aggregate root in a {kind} module: a {kind} class is never stored, "
                "so it declares no root",
            )
