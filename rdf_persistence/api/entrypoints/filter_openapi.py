"""The query parameters of an aggregate listing's filters: the equality one and the contains one (PD-4, PD-8)."""

from fastapi.openapi.models import Parameter, Schema
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.route_doc_constants import CURIE_NOTE
from rdf_persistence.api.entrypoints.route_docs import query, ref
from rdf_persistence.core.services.artifacts import PROPERTIES
from rdf_persistence.schema.services.served_structure import holds_iri_value


def filter_parameter(
    view: SchemaView, cls: ClassDefinition, rp_path: str, name: str, slot: SlotDefinition
) -> Parameter:
    """A query parameter for a slot, typed by the slot's property in the component schema.

    The description of a filter on an IRI says a compact IRI is read as the full one (PD-4).
    """
    pointer = f"{PROPERTIES}{name}" + ("/items" if slot.multivalued else "")
    note = " May be repeated: all the values must be present." if slot.multivalued else ""
    if holds_iri_value(view, slot):
        note += f" {CURIE_NOTE}"
    return query(
        name, ref(cls.name, pointer), f"Only the {rp_path} whose {name} is this value.{note}"
    )


def contains_parameter(rp_path: str, name: str) -> Parameter:
    """The ``<name>~`` query parameter of a text slot: a case-insensitive contains filter (PD-8)."""
    return query(
        f"{name}~",
        Schema(type="string", minLength=1),
        f"Only the {rp_path} whose {name} contains this text, ignoring case. "
        "May be repeated: each must hold.",
    )
