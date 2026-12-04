"""The members of a class family, for the generated Python (D-1, D-2): computed once on the whole run's view.

A module's own view misses a descendant declared in a module that imports it, so ``render`` computes
the members on the target root's view and hands each module's generator this map. A slot that holds
its class inline (never a reference) is then typed as the union of the members of its range.
"""

import re
from dataclasses import dataclass, field

from linkml.generators.common.build import ClassResult
from linkml.generators.pydanticgen.template import PydanticClass
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_structure import concrete_members, is_held
from rdf_persistence_generation.extensions.pydantic_validators import ValidatedClass

UNION = " | "


@dataclass
class Members:
    """The concrete members of each class that has two or more, and the schema that declares each member."""

    by_range: dict[str, list[str]] = field(default_factory=dict)
    homes: dict[str, SchemaDefinition] = field(default_factory=dict)
    unioned: set[str] = field(
        default_factory=set
    )  # the members of a range some held slot is typed as


def members_of_run(view: SchemaView) -> Members:
    """The members of every class of ``view``, the whole run's view; a class with fewer than two has none."""
    by_range = {
        name: found for name in view.all_classes() if len(found := concrete_members(view, name)) > 1
    }
    owners = view.element_by_schema_map()
    schemas = {schema.name: schema for schema in view.schema_map.values()}
    homes = {member: schemas[owners[member]] for found in by_range.values() for member in found}
    return Members(by_range=by_range, homes=homes, unioned=_unioned(view, by_range))


def _unioned(view: SchemaView, by_range: dict[str, list[str]]) -> set[str]:
    """The members of every range that some held slot of the run is typed as."""
    return {
        member
        for name in view.all_classes()
        for slot in view.class_induced_slots(name)
        if slot.range in by_range and is_held(view, slot)
        for member in by_range[str(slot.range)]
    }


def is_member(members: Members, class_name: str) -> bool:
    """Whether ``class_name`` is a member of a union some generated field is typed as (D-13)."""
    return class_name in members.unioned


def marked_member(result: ClassResult) -> ClassResult:
    """``result`` whose class body carries ``__rp_member__ = True``, so its dump names its class (D-13)."""
    fields = {name: getattr(result.cls, name) for name in PydanticClass.model_fields}
    extra = {"rule_validators": {}, "allows_extra": False}
    if isinstance(result.cls, ValidatedClass):
        extra = {
            "rule_validators": result.cls.rule_validators,
            "allows_extra": result.cls.allows_extra,
        }
    result.cls = ValidatedClass(**fields, **extra, rp_member=True)
    return result


def as_union(annotation: str, range_name: str, members: list[str]) -> str:
    """``annotation`` with the class ``range_name`` replaced by the ``members`` joined by `` | ``.

    The members are already Python names; the annotation keeps its ``list[...]`` and ``Optional[...]``.
    """
    return re.sub(rf"\b{re.escape(range_name)}\b", UNION.join(members), annotation)
