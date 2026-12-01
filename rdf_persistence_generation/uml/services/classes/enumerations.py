"""The LinkML enum of a UML enumeration: its literals and their meanings (R-9, R-10; D-10)."""

from linkml_runtime.linkml_model import EnumDefinition, PermissibleValue

from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    ReportKind,
    UmlElement,
    UmlRule,
)
from rdf_persistence_generation.uml.models.definitions import description_of
from rdf_persistence_generation.uml.models.naming import (
    CURIE_SEPARATOR,
    check_local_name,
    check_slot_name,
    local_of,
    permissible_value_key,
    title_for,
)
from rdf_persistence_generation.uml.services.classes.class_definitions import note_tags
from rdf_persistence_generation.uml.services.context import Context

EMPTY_LIST_NOTE = "no literals; its list is kept outside the model, so slots range over a URI"


def _literal_meaning(ctx: Context, enum: UmlElement, literal: str) -> str | None:
    if CURIE_SEPARATOR not in literal:
        meaning = f"{ctx.settings.default_prefix}:{literal}"
        ctx.findings.note(
            ReportKind.IMPLICIT_MEANING,
            f"{enum.label}.{literal}",
            f"written without a prefix; meaning {meaning}",
        )
        return meaning
    name = ctx.resolve(literal, f"{enum.label}.{local_of(literal)}")
    return name.curie if name is not None else None


def _permissible_value(
    ctx: Context, enum: UmlElement, literal: str, note: str | None
) -> PermissibleValue | None:
    element = f"{enum.label}.{local_of(literal)}"
    invalid = check_local_name(local_of(literal), element, UmlRule.CLASS_IRI)
    if invalid is not None:
        ctx.findings.add(invalid)
        return None
    description = description_of(note)
    meaning = _literal_meaning(ctx, enum, literal)
    key = permissible_value_key(literal)
    problem: CheckProblem | None = check_slot_name(key, element)
    if problem is not None or meaning is None:
        if problem is not None:
            ctx.findings.add(problem)
        return None
    return PermissibleValue(
        text=key,
        title=title_for(local_of(literal)),
        description=description,
        meaning=meaning,
    )


def build_enum(ctx: Context, element: UmlElement) -> EnumDefinition | None:
    """The enum of a UML enumeration, its literals in position order; none for an empty one (D-10)."""
    literals = sorted(
        element.uml_class.uml_attributes or [], key=lambda each: (each.position or 0, each.name)
    )
    if not literals:
        ctx.findings.note(ReportKind.EXTERNAL_LIST, element.label, EMPTY_LIST_NOTE)
        return None
    values: dict[str, PermissibleValue] = {}
    for literal in literals:
        value = _permissible_value(ctx, element, literal.name, literal.note)
        if value is None:
            continue
        if value.text in values:
            ctx.findings.problem(
                UmlRule.ENUMERATION, element.label, f"two literals have the key {value.text}"
            )
        values[value.text] = value
    note_tags(ctx, element, ())
    return EnumDefinition(
        name=element.label,
        title=title_for(element.label, element.uml_class.uml_alias),
        description=description_of(element.uml_class.note),
        permissible_values=values,
    )
