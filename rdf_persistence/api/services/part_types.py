"""The class a part in a write body is, before any IRI is minted (class-hierarchy-parts D-5).

One rule for a plain JSON body and a JSON-LD body: the part names its class by ``type`` / ``@type``
(a name, an IRI, or a list of them), and that class must be one the range's slot may hold.
"""

from collections.abc import Callable
from typing import Any

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.schema.services.schema_structure import concrete_members
from rdf_persistence.schema.services.specificity import most_specific


def _listed(named: Any) -> list[Any]:
    """What a ``type`` names, as a list: a list as it is, one value alone, none as an empty list."""
    if isinstance(named, list):
        return named
    return [] if named is None else [named]


def named_part_class(
    view: SchemaView,
    named: Any,
    range_name: str,
    class_named: Callable[[Any], str],
) -> str:
    """The class of a part ranging over ``range_name`` that names ``named`` (a value, a list, or None).

    In order: (1) each name must be a class of the range's family, which ``class_named`` decides
    and refuses otherwise; (2) the most specific of them, the range when the part names none;
    (3) that class must be one of the range's concrete members.

    Raises:
        InvalidBody: A name is outside the family, or the class is abstract.
    """
    classes = [class_named(name) for name in _listed(named)]
    chosen = (most_specific(view, classes) if classes else range_name) or range_name
    members = concrete_members(view, range_name)
    if chosen not in members:
        raise InvalidBody(f"a {chosen} is abstract: name one of {', '.join(members)}")
    return chosen
