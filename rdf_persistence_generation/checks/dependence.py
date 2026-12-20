"""The dependence check (dependent-aggregates PD-12, DEC-7; A-10, A-12): a dependent class is well formed.

A class annotated ``rp_dependent_on: <slot>`` is a dependent aggregate (a part) of the root its slot
points to (its whole). The annotation is read from the first class of the ``is_a`` chain that carries
it, so it may sit on an abstract base. The rules, each one check:

- the annotated class is a served root, or an abstract class whose concrete subclasses all are;
- a subclass does not re-annotate with another slot;
- for each concrete part, the induced slot (after ``slot_usage``) exists and is single-valued (required or optional: an optional one leaves the part standing alone);
- its range is a served root, or an abstract class whose concrete subclasses all are, never the tenant
  root nor a root the toolkit writes;
- no cycle of dependence, found over concrete classes after expanding each range to its concrete subclasses.
"""

from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import flag, is_owned, is_tenant_root
from rdf_persistence.schema.services.schema_families import (
    concrete_class_names,
    inherited_pointer,
    own_pointer,
)
from rdf_persistence.schema.services.schema_roots import is_toolkit_written, served_roots
from rdf_persistence_generation.generated.rp_generation import BoundaryRule, CheckProblem
from rdf_persistence_generation.problems import rule_problem
from rdf_persistence_generation.schema_reading import pointer_of


def _induced(view: SchemaView, name: str, slot: str) -> SlotDefinition | None:
    return next((s for s in view.class_induced_slots(name) if s.name == slot), None)


def _all_served(view: SchemaView, name: str, served: set[str]) -> bool:
    """True when ``name`` is a served root, or an abstract class whose concrete subclasses all are."""
    concrete = concrete_class_names(view, name)
    return bool(concrete) and all(found in served for found in concrete)


def _placement_problems(
    view: SchemaView, annotated: list[ClassDefinition], served: set[str]
) -> Iterator[CheckProblem]:
    for cls in annotated:
        if not _all_served(view, str(cls.name), served):
            yield rule_problem(
                BoundaryRule.DEPENDENCE,
                str(cls.name),
                f"carries rp_dependent_on: {own_pointer(view, str(cls.name))} but is not a served "
                "aggregate root, nor an abstract class whose concrete subclasses all are: "
                "annotate a root with a path, or an abstract base of such roots",
            )


def _re_annotation_problems(
    view: SchemaView, annotated: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    for cls in annotated:
        name = str(cls.name)
        own, inherited = own_pointer(view, name), inherited_pointer(view, name)
        if inherited is not None and inherited != own:
            yield rule_problem(
                BoundaryRule.DEPENDENCE,
                name,
                f"names the slot {own} but an ancestor names {inherited}: a subclass may not "
                "re-annotate with another slot, so drop the annotation or use the same slot",
            )


def _missing_slot_problems(view: SchemaView, parts: list[str]) -> Iterator[CheckProblem]:
    for name in parts:
        pointer = str(pointer_of(view, name))
        if _induced(view, name, pointer) is None:
            yield rule_problem(
                BoundaryRule.DEPENDENCE,
                name,
                f"names the pointer slot {pointer}, which is not a slot of {name}",
            )


def _cardinality_problems(view: SchemaView, parts: list[str]) -> Iterator[CheckProblem]:
    for name in parts:
        pointer = str(pointer_of(view, name))
        slot = _induced(view, name, pointer)
        if slot is not None and slot.multivalued:
            yield rule_problem(
                BoundaryRule.DEPENDENCE,
                name,
                f"pointer slot {pointer} is multivalued in {name}: a part has one whole",
            )


def _why_not_servable(view: SchemaView, range_: str, served: set[str]) -> str | None:
    """Why a range cannot be a whole; None when every concrete class it covers is a served root."""
    concrete = concrete_class_names(view, range_)
    if not concrete:
        return f"{range_} has no concrete class"
    for name in concrete:
        cls = view.get_class(name)
        if is_tenant_root(cls):
            return f"{name} is the tenant root, which no delete removes"
        if is_toolkit_written(cls):
            return f"{name} is a root the toolkit writes, which no route serves"
        if name not in served:
            return f"{name} is not a served aggregate root"
    return None


def _range_problems(view: SchemaView, parts: list[str], served: set[str]) -> Iterator[CheckProblem]:
    for name in parts:
        pointer = str(pointer_of(view, name))
        slot = _induced(view, name, pointer)
        if slot is None:
            continue
        range_ = str(slot.range)
        why = (
            _why_not_servable(view, range_, served)
            if range_ in view.all_classes()
            else f"{range_} is not a class"
        )
        if why is not None:
            yield rule_problem(
                BoundaryRule.DEPENDENCE,
                name,
                f"pointer slot {pointer} ranges over {range_}, which cannot be a whole: {why}",
            )


def _edges(view: SchemaView, parts: list[str]) -> list[tuple[str, str]]:
    """``part -> whole`` over concrete classes: each range expanded to its concrete subclasses that are parts."""
    found: list[tuple[str, str]] = []
    for name in parts:
        slot = _induced(view, name, str(pointer_of(view, name)))
        if slot is not None and str(slot.range) in view.all_classes():
            found += [
                (name, whole)
                for whole in concrete_class_names(view, str(slot.range))
                if whole in parts
            ]
    return found


def _cycles(edges: list[tuple[str, str]]) -> list[tuple[str, ...]]:
    """Every elementary cycle once, as its classes in order, starting from the smallest name."""
    found: list[tuple[str, ...]] = []
    for start in sorted({part for part, _ in edges}):

        def walk(node: str, path: tuple[str, ...], start: str = start) -> None:
            for part, whole in edges:
                if part != node:
                    continue
                if whole == start:
                    found.append(path)
                elif whole > start and whole not in path:
                    walk(whole, (*path, whole))

        walk(start, (start,))
    return found


def _cycle_problems(view: SchemaView, parts: list[str]) -> Iterator[CheckProblem]:
    for cycle in _cycles(_edges(view, parts)):
        order = " -> ".join((*cycle, cycle[0]))
        slots = ", ".join(str(pointer_of(view, name)) for name in cycle)
        yield rule_problem(
            BoundaryRule.DEPENDENCE,
            cycle[0],
            f"cycle of dependence {order} (through the slots {slots}): a whole cannot depend on its own part",
        )


def _marks(view: SchemaView, name: str) -> set[str]:
    """The slots of ``name`` that carry ``rp_delete_with_referenced: true``, own and inherited."""
    return {
        str(s.name)
        for s in view.class_induced_slots(name)
        if flag(s, RpAnnotation.RP_DELETE_WITH_REFERENCED)
    }


def _not_a_reference(view: SchemaView, slot: SlotDefinition, served: set[str]) -> str | None:
    """Why a marked slot is no reference to a served root; None when it is one."""
    if is_owned(slot):
        return "it is owned"
    if slot.inlined or slot.inlined_as_list:
        return "it is inlined"
    range_ = str(slot.range)
    if range_ not in view.all_classes():
        return f"{range_} is not a class"
    return _why_not_servable(view, range_, served)


def _marked_problems(
    view: SchemaView, classes: list[ClassDefinition], served: set[str]
) -> Iterator[CheckProblem]:
    """Rows G1 to G4 (delete-with-referenced D-2, D-6): where ``rp_delete_with_referenced`` may sit."""
    for cls in sorted(classes, key=lambda c: str(c.name)):
        name, marks = str(cls.name), _marks(view, str(cls.name))
        base = cls.is_a
        if base and inherited_pointer(view, name) and marks != _marks(view, str(base)):
            for slot in sorted(marks ^ _marks(view, str(base))):
                yield rule_problem(
                    BoundaryRule.DEPENDENCE,
                    name,
                    f"marks {slot} unlike {base}: mark it on {base}",
                )
        if name not in concrete_class_names(view, name):
            continue
        pointer = pointer_of(view, name)
        for slot in sorted(marks):
            why = (
                None
                if not pointer
                else _not_a_reference(view, view.induced_slot(slot, name), served)
            )
            if not pointer:
                text = f"marks {slot} rp_delete_with_referenced but has no rp_dependent_on"
            elif slot == pointer:
                text = f"marks its pointer slot {slot}: a part already goes with its whole"
            elif why:
                text = f"marked slot {slot} is no reference to a served root: {why}"
            else:
                continue
            yield rule_problem(BoundaryRule.DEPENDENCE, name, text)


def dependence_problems(view: SchemaView, classes: list[ClassDefinition]) -> list[CheckProblem]:
    """Every problem of the dependent classes among ``classes``, in a stable order."""
    served = {str(root.name) for root in served_roots(view)}
    annotated = [cls for cls in classes if own_pointer(view, str(cls.name))]
    parts = sorted(
        {
            found
            for cls in annotated
            for found in concrete_class_names(view, str(cls.name))
            if found in served and pointer_of(view, found)
        }
    )
    return [
        *_placement_problems(view, annotated, served),
        *_re_annotation_problems(view, annotated),
        *_missing_slot_problems(view, parts),
        *_cardinality_problems(view, parts),
        *_range_problems(view, parts, served),
        *_cycle_problems(view, parts),
        *_marked_problems(view, classes, served),
    ]
