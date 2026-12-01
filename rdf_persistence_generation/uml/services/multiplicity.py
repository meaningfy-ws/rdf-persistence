"""Multiplicity (R-5, D-11): the bounds an attribute or a link states, as the slot flags they give."""

import re
from typing import Final

from linkml_runtime.linkml_model import SlotDefinition

from rdf_persistence_generation.generated.rp_generation import ReportKind, UmlAttribute
from rdf_persistence_generation.uml.services.context import Context

MULTIPLICITY: Final = (
    "multiplicity"  # the name of the slot that carries a multiplicity's limits only
)
UNSPECIFIED: Final = "0..*"
_RANGE_ONLY = re.compile(r"(\d+)\.\.(\d+|\*)")
_EXACT = re.compile(r"\d+")
MANY: Final = "*"
MINIMUM: Final = "minimum_cardinality"
MAXIMUM: Final = "maximum_cardinality"


def _flag(value: bool) -> bool | None:
    """A LinkML flag: True when it holds, unset (not False) when it does not, as the output states it."""
    return True if value else None


def parse_bounds(text: str) -> SlotDefinition | None:
    """``l..u``, ``n`` or ``*`` as the slot flags a multiplicity gives (D-11); None for anything else.

    The slot carries the limits only, ``required``, ``multivalued`` and the two cardinalities, under the name
    ``MULTIPLICITY``; ``shape_of`` copies them. A ``u`` below ``l`` is not a multiplicity.
    """
    text = text.strip()
    if text == MANY:
        return SlotDefinition(name=MULTIPLICITY, multivalued=True)
    if _EXACT.fullmatch(text):
        return _bounds(int(text), int(text))
    match = _RANGE_ONLY.fullmatch(text)
    if match is None:
        return None
    upper = None if match.group(2) == MANY else int(match.group(2))
    lower = int(match.group(1))
    return None if upper is not None and upper < lower else _bounds(lower, upper)


def _bounds(lower: int, upper: int | None) -> SlotDefinition:
    many = upper is None or upper > 1
    return SlotDefinition(
        name=MULTIPLICITY,
        required=_flag(lower >= 1),
        multivalued=_flag(many),
        minimum_cardinality=lower if lower > 1 else None,
        maximum_cardinality=upper if upper is not None and upper > 1 else None,
    )


def own_minimum(shape: SlotDefinition) -> int:
    """The lower bound a shape's multiplicity gives: the stored minimum, else 1 when required, else 0 (D-7)."""
    if shape.minimum_cardinality is not None:
        return int(shape.minimum_cardinality)
    return 1 if shape.required else 0


def own_maximum(shape: SlotDefinition) -> int | None:
    """The upper bound a shape's multiplicity gives: the stored maximum, else 1 when single-valued, else None (D-7).

    ``None`` is unbounded. A single-valued ``0..1`` stores no maximum, so this is not ``maximum_cardinality``.
    """
    if shape.maximum_cardinality is not None:
        return int(shape.maximum_cardinality)
    return None if shape.multivalued else 1


def attribute_bounds(ctx: Context, element: str, attribute: UmlAttribute) -> SlotDefinition | None:
    """The bounds of an attribute as stored; both missing is the unspecified multiplicity (D-11)."""
    if attribute.lower_bound is None and attribute.upper_bound is None:
        ctx.findings.note(ReportKind.UNSPECIFIED_MULTIPLICITY, element, f"read as {UNSPECIFIED}")
        return parse_bounds(UNSPECIFIED)
    text = f"{attribute.lower_bound or 0}..{attribute.upper_bound or MANY}"
    return check_bounds(ctx, element, text)


def check_bounds(ctx: Context, element: str, text: str) -> SlotDefinition | None:
    bounds = parse_bounds(text)
    if bounds is None:
        ctx.findings.no_rule(element, f"multiplicity {text}")
    return bounds
