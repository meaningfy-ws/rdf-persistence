"""XSD types (PD-7, D-10, D-12): the range and ``minimum_value`` an attribute's declared type gives."""

from collections.abc import Mapping
from typing import Final

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    UmlAttribute,
    UmlElement,
)
from rdf_persistence_generation.uml.models.naming import local_of
from rdf_persistence_generation.uml.services.context import Context, literals_of
from rdf_persistence_generation.uml.services.shapes import URI

PLAIN_LITERAL: Final = "rdf:PlainLiteral"
XSD_RANGES: Final[dict[str, tuple[str, int | None]]] = {
    "xsd:string": ("string", None),
    "xsd:normalizedString": ("string", None),
    "xsd:anyURI": (URI, None),
    "xsd:boolean": ("boolean", None),
    "xsd:date": ("date", None),
    "xsd:dateTime": ("datetime", None),
    "xsd:time": ("time", None),
    "xsd:integer": ("integer", None),
    "xsd:int": ("integer", None),
    "xsd:long": ("integer", None),
    "xsd:nonNegativeInteger": ("integer", 0),
    "xsd:positiveInteger": ("integer", 1),
    "xsd:decimal": ("decimal", None),
    "xsd:double": ("double", None),
    "xsd:float": ("float", None),
    "rdf:langString": ("lang_string", None),  # PD-17: rp_core declares it
}


def _typed_by_not_generated(
    ctx: Context, element: str, attribute: UmlAttribute, declared: str
) -> bool:
    """Whether the type is an enumeration the run does not generate: no slot, one report line (R-30)."""
    if not ctx.not_generated_enum(attribute.classifier_id):
        return False
    ctx.findings.note(
        ReportKind.NOT_GENERATED,
        element,
        f"typed by {declared}, which is not generated, so no slot (R-30)",
    )
    return True


def attribute_range(
    ctx: Context,
    holder: UmlElement,
    attribute: UmlAttribute,
    enumerations: Mapping[str, UmlElement],
) -> tuple[str, int | None] | None:
    """The range and ``minimum_value`` an attribute's type gives (PD-7, D-10, D-12), or None with a problem.

    ``enumerations`` holds every enumeration by label, the first of a label (built once, PD-7).
    """
    element = f"{holder.label}.{local_of(attribute.name)}"
    declared = (attribute.declared_type or "").strip()
    if _typed_by_not_generated(ctx, element, attribute, declared):
        return None
    target = ctx.classified.elements.get(attribute.classifier_id or -1) or enumerations.get(
        declared
    )
    if target is not None and target.is_enum:
        return (target.label if literals_of(target) else URI), None
    return _plain_type(ctx, element, declared)


def _plain_type(ctx: Context, element: str, declared: str) -> tuple[str, int | None] | None:
    if declared == PLAIN_LITERAL:
        ctx.findings.no_rule(
            element, f"{declared} has no toolkit range, use lang_string (rdf:langString)"
        )
    elif declared in XSD_RANGES:
        return XSD_RANGES[declared]
    else:
        ctx.findings.no_rule(element, f"type {declared or 'none'}")
    return None
