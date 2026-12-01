"""The ``unprefixed-name`` convention lines: a class, an attribute or a role written with no prefix."""

from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    ReportLine,
    UmlElement,
    UmlLink,
    UmlLinkKind,
    UmlModel,
)
from rdf_persistence_generation.uml.models.ea_terms import BIDIRECTIONAL
from rdf_persistence_generation.uml.models.naming import CURIE_SEPARATOR


def _unprefixed(written: str) -> bool:
    return CURIE_SEPARATOR not in written


def _role_holders(each: UmlLink) -> list[tuple[int, str | None]]:
    """The holder and written role of each end of an association or dependency that may give a slot."""
    ends: list[tuple[int, str | None]] = [(each.source_id, each.target_role)]
    if each.link_kind == UmlLinkKind.ASSOCIATION and each.direction == BIDIRECTIONAL:
        ends.append((each.target_id, each.source_role))
    return ends


def unprefixed_lines(model: UmlModel, elements: list[UmlElement]) -> list[ReportLine]:
    """A class, an attribute or a role written with no prefix; an enumeration literal has its own line (C-1)."""
    held = {each.uml_class.object_id: each for each in elements if not each.is_enum}
    names = [each.label for each in held.values() if _unprefixed(each.uml_class.name)]
    names += _unprefixed_attributes(list(held.values()))
    names += _unprefixed_roles(model, held)
    return [
        ReportLine(report_kind=ReportKind.UNPREFIXED_NAME, element=name, message="no prefix")
        for name in dict.fromkeys(names)
    ]


def _unprefixed_attributes(held: list[UmlElement]) -> list[str]:
    return [
        f"{each.label}.{attribute.name}"
        for each in held
        for attribute in each.uml_class.uml_attributes or []
        if _unprefixed(attribute.name)
    ]


def _unprefixed_roles(model: UmlModel, held: Mapping[int, UmlElement]) -> list[str]:
    slot_links = [
        each for each in model.uml_links or [] if each.link_kind != UmlLinkKind.GENERALISATION
    ]
    ends = [end for each in slot_links for end in _role_holders(each)]
    return [
        f"{held[holder].label}.{role}"
        for holder, role in ends
        if holder in held and role and _unprefixed(role)
    ]
