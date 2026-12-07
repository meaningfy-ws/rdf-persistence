"""The value of a filter, typed by the range of its slot (PD-16, D-15): never pasted into a query as text."""

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.sparql import is_absolute_iri
from rdf_persistence.schema.services.schema_structure import holds_iri, holds_lang_string
from rdf_persistence.schema.services.served_structure import rdf_term


def _refuse_lang_string(view: SchemaView, slot: SlotDefinition) -> None:
    """Refuse a filter on a slot of language strings, naming it (PD-16, D-15).

    Raises:
        BadQuery: The slot holds language strings.
    """
    if holds_lang_string(view, slot):
        raise BadQuery(
            f"slot {underscore(slot.name)!r} holds language strings; "
            "a language string cannot be filtered on"
        )


def _stored_term(view: SchemaView, slot: SlotDefinition, text: str) -> URIRef | Literal:
    """``rdf_term`` of ``text``, its refusal a ``BadQuery`` (taken out of ``typed_value`` for the module's complexity)."""
    try:
        return rdf_term(view, slot, text)
    except ValueError as error:
        raise BadQuery(str(error)) from error


def typed_value(view: SchemaView, slot: SlotDefinition, text: str) -> URIRef | Literal:
    """``text`` as a value of the slot, the way the store holds it (``rdf_term``).

    Raises:
        BadQuery: The text is not a value of the slot's range, or the slot holds language strings.
    """
    _refuse_lang_string(view, slot)
    range_ = slot.range or str(view.schema.default_range)
    is_enum = range_ in view.all_enums()
    if not is_enum and holds_iri(view, slot) and not is_absolute_iri(text):
        raise BadQuery(f"{text!r} is not an IRI")
    term = _stored_term(view, slot, text)
    if isinstance(term, Literal) and term.ill_typed and not is_enum:
        raise BadQuery(f"{text!r} is not a {range_}")
    return term
