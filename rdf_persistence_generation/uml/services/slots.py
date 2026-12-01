"""Attribute slots (R-5, R-6, PD-7, PD-8): the usages a class's attributes give, in position order."""

from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import ReportKind, UmlAttribute, UmlElement
from rdf_persistence_generation.uml.models.definitions import description_of
from rdf_persistence_generation.uml.models.naming import local_of
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.multiplicity import attribute_bounds
from rdf_persistence_generation.uml.services.shapes import (
    FROM_ATTRIBUTE,
    Usage,
    shape_of,
    slot_identity,
)
from rdf_persistence_generation.uml.services.xsd_types import attribute_range


def _note_stereotype(ctx: Context, element: str, attribute: UmlAttribute) -> None:
    if attribute.uml_stereotype:
        ctx.findings.note(
            ReportKind.IGNORED_STEREOTYPE,
            element,
            f"stereotype {attribute.uml_stereotype} is not used",
        )


def _attribute_usage(
    ctx: Context,
    holder: UmlElement,
    attribute: UmlAttribute,
    enumerations: Mapping[str, UmlElement],
) -> Usage | None:
    element = f"{holder.label}.{local_of(attribute.name)}"
    name = ctx.resolve(attribute.name, element)
    identities = slot_identity(ctx, name, element) if name is not None else None
    typed = attribute_range(ctx, holder, attribute, enumerations)
    bounds = attribute_bounds(ctx, element, attribute)
    _note_stereotype(ctx, element, attribute)
    if identities is None or typed is None or bounds is None:
        return None
    description = description_of(attribute.note)
    name_of_slot = str(identities[0].name)
    shape = shape_of(name_of_slot, (typed[0], description), bounds, typed[1])
    return Usage(holder, identities, (FROM_ATTRIBUTE, attribute.position or 0, name_of_slot), shape)


def _in_position_order(holder: UmlElement) -> list[UmlAttribute]:
    return sorted(
        holder.uml_class.uml_attributes or [],
        key=lambda each: (each.position or 0, each.attribute_id),
    )


def attribute_usages(
    ctx: Context, holder: UmlElement, enumerations: Mapping[str, UmlElement]
) -> list[Usage]:
    """The slots of a class's attributes, in position order; ``enumerations`` are the generated ones by label."""
    ordered = _in_position_order(holder)
    usages = (_attribute_usage(ctx, holder, attribute, enumerations) for attribute in ordered)
    return [usage for usage in usages if usage is not None]
