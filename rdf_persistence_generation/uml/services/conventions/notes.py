"""The ``no-note`` convention line, the one home of the kind (PD-20).

A convention line is no problem: a normal run writes with it and ``--check`` fails on it. The pass
here takes records (and ``Usage``) and returns report lines; it reads or fills no ``Context``
(pinned by ``test_uml_pass_signatures``).
"""

from typing import Final

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    ReportLine,
    UmlElement,
    UmlRule,
)
from rdf_persistence_generation.uml.models.definitions import has_note
from rdf_persistence_generation.uml.models.naming import check_local_name, local_of
from rdf_persistence_generation.uml.services.shapes import FROM_ATTRIBUTE, Usage

NO_NOTE: Final = (
    ReportKind.NO_NOTE
)  # named once, so this module is the one home of the kind (PD-20)
NO_NOTE_TEXT: Final = "no note, so no description"


def _noteless_literals(element: UmlElement) -> list[str]:
    """The literals of an enumeration that have a valid local name and no note."""
    found: list[str] = []
    for literal in element.uml_class.uml_attributes or []:
        name = f"{element.label}.{local_of(literal.name)}"
        valid = check_local_name(local_of(literal.name), name, UmlRule.CLASS_IRI) is None
        if valid and not has_note(literal.note):
            found.append(name)
    return found


def _noteless_elements(elements: list[UmlElement]) -> list[str]:
    """The classes and enumerations with no note, then the literals of the enumerations with none."""
    names = [element.label for element in elements if not has_note(element.uml_class.note)]
    names += [
        name for element in elements if element.is_enum for name in _noteless_literals(element)
    ]
    return names


def _usage_element(usage: Usage) -> str:
    """How a slot is named in a line: an attribute by its written local name, a role by its slot name."""
    if usage.order[0] == FROM_ATTRIBUTE:
        return f"{usage.holder.label}.{usage.written.name}"
    return f"{usage.holder.label}.{usage.name}"


def missing_notes(
    elements: list[UmlElement], usages: list[Usage], toolkit_usages: list[Usage]
) -> list[ReportLine]:
    """One ``no-note`` line for each class, enumeration, literal, attribute and role with no note (PD-20).

    Args:
        elements: The classes and enumerations the conversion generates.
        usages: The slots that stay domain slots; a slot with no description has no note.
        toolkit_usages: The slots the toolkit takes over (PD-18); they were noted before, so they still are.

    Returns:
        The lines, each naming its element as the report always did; a role object, a state and a
        transition are no element here and are never named.
    """
    names = _noteless_elements(elements)
    names += [
        _usage_element(usage)
        for usage in [*usages, *toolkit_usages]
        if usage.shape.description is None
    ]
    return [
        ReportLine(report_kind=NO_NOTE, element=name, message=NO_NOTE_TEXT)
        for name in dict.fromkeys(names)
    ]
