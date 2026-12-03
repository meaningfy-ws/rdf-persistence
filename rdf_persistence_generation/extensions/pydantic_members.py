"""The members of a class family, for the generated Python (D-1, D-2): computed once on the whole run's view.

A module's own view misses a descendant declared in a module that imports it, so ``render`` computes
the members on the target root's view and hands each module's generator this map. A slot that holds
its class inline (never a reference) is then typed as the union of the members of its range.
"""

import re
from dataclasses import dataclass, field

from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_structure import concrete_members

UNION = " | "


@dataclass
class Members:
    """The concrete members of each class that has two or more, and the schema that declares each member."""

    by_range: dict[str, list[str]] = field(default_factory=dict)
    homes: dict[str, SchemaDefinition] = field(default_factory=dict)


def members_of_run(view: SchemaView) -> Members:
    """The members of every class of ``view``, the whole run's view; a class with fewer than two has none."""
    by_range = {
        name: found for name in view.all_classes() if len(found := concrete_members(view, name)) > 1
    }
    owners = view.element_by_schema_map()
    schemas = {schema.name: schema for schema in view.schema_map.values()}
    homes = {member: schemas[owners[member]] for found in by_range.values() for member in found}
    return Members(by_range=by_range, homes=homes)


def as_union(annotation: str, range_name: str, members: list[str]) -> str:
    """``annotation`` with the class ``range_name`` replaced by the ``members`` joined by `` | ``.

    The members are already Python names; the annotation keeps its ``list[...]`` and ``Optional[...]``.
    """
    return re.sub(rf"\b{re.escape(range_name)}\b", UNION.join(members), annotation)
