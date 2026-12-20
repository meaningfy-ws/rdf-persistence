from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    SlotDefinition,
    UniqueKey,
)
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import (
    RpAnnotation,
    UniqueScope,
)
from rdf_persistence.schema.services.schema_annotations import annotation_text, is_bookkeeping
from rdf_persistence.schema.services.schema_roots import is_scoped
from rdf_persistence.schema.services.schema_slots import holds_owned_part, is_lang_range
from rdf_persistence_generation.checks.hard.annotations import ALLOWED_ANNOTATIONS
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem


def _induced_slot(view: SchemaView, class_name: str, slot_name: str) -> SlotDefinition | None:
    return next((s for s in view.class_induced_slots(class_name) if s.name == slot_name), None)


def _first_reason(reasons: tuple[tuple[object, str], ...]) -> str | None:
    return next((reason for hit, reason in reasons if hit), None)


def _bad_key_slot(view: SchemaView, root: ClassDefinition, slot_name: str) -> str | None:
    """Why the slot cannot be part of a key across aggregates of ``root``; None when it can."""
    slot = _induced_slot(view, root.name, slot_name)
    if slot is None:
        return f"slot {slot_name!r} is not a slot of {root.name}"
    reasons = (
        (is_lang_range(view, slot.range), "a language string (its tag is no part of a key)"),
        (slot.multivalued, "multivalued"),
        (slot.identifier, "the identifier, written as the subject"),
        (is_bookkeeping(slot), "bookkeeping"),
        (holds_owned_part(view, slot), "an owned part"),
    )
    found = _first_reason(reasons)
    return None if found is None else f"slot {slot_name!r} is {found}"


def _key_slot_reasons(
    view: SchemaView, key: UniqueKey, below: list[ClassDefinition]
) -> Iterator[str]:
    for root in below:
        for slot in key.unique_key_slots:
            if (reason := _bad_key_slot(view, root, str(slot))) is not None:
                yield reason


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
    yield from _key_slot_reasons(view, key, below)


def _key_reasons(
    view: SchemaView,
    cls: ClassDefinition,
    key: UniqueKey,
    roots: list[ClassDefinition],
    below: list[ClassDefinition],
) -> list[str]:
    """Why ``key`` of ``cls`` enforces nothing; none for an unscoped key of a class that is no root."""
    if is_scoped(key):
        return list(_scoped_key_reasons(view, key, below))
    if cls in roots:
        scope = f"{RpAnnotation.RP_UNIQUE_SCOPE.value}: {UniqueScope.TENANT.value}"
        return [f"on a root it needs {scope}"]
    return []


def key_problems(
    view: SchemaView, cls: ClassDefinition, roots: list[ClassDefinition]
) -> Iterator[CheckProblem]:
    """PD-2: a key across aggregates must enforce something; a root's in-aggregate key would not."""
    below = [root for root in roots if cls.name in view.class_ancestors(root.name)]
    for key in cls.unique_keys.values():
        name = str(key.unique_key_name)
        for reason in dict.fromkeys(_key_reasons(view, cls, key, roots, below)):
            yield rule_problem(HardRule.UNIQUE_KEY, cls.name, f"unique key {name!r}: {reason}")
