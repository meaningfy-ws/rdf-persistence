"""The form hints of the shapes (DEC-9, D-10): group, read-only, editor, viewer and reference of each property shape.

A reference slot also gets ``rp:references``, the IRI of the class it points at (react-layer DEC-13), and the
read-only hint covers the state and assignee slots of a class under a workflow as well as the derived, internal and bookkeeping slots.

The hints are non-validating: pyshacl ignores them. A UI reads them to lay out a form. ``sh:group``,
``sh:PropertyGroup`` and ``sh:order`` are SHACL core; the other terms are those of SHACL 1.2 UI
(Working Draft of 1 December 2026, DD-18), fixed in the enums ``FormEditor`` and ``FormViewer`` of the generator's model.
"""

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, SH, XSD
from rdflib.term import Node

from rdf_persistence.schema.services.schema_annotations import (
    annotation_text,
    is_bookkeeping,
    is_internal,
    workflow_name_of,
)
from rdf_persistence.schema.services.schema_families import derived_slots, is_held
from rdf_persistence.schema.services.vocabulary import WORKFLOW_ASSIGNEES, WORKFLOW_STATUS
from rdf_persistence_generation.checks.toolkit_filled import toolkit_filled_slots
from rdf_persistence_generation.extensions.shacl_constraints import property_shapes
from rdf_persistence_generation.form_terms import (
    EDITOR,
    EDITORS,
    READ_ONLY,
    REFERENCES,
    VIEWER,
    VIEWERS,
)
from rdf_persistence_generation.generated.rp_generation import GenerationAnnotation

GROUPS_SEGMENT = "groups/"


def _group_node(sv: SchemaView, cls: ClassDefinition, name: str) -> URIRef:
    """``<default prefix namespace>groups/<name>``, the prefix of the schema that declares the class."""
    schema = sv.schema_map[sv.in_schema(cls.name)]
    return URIRef(f"{sv.namespaces()[schema.default_prefix]}{GROUPS_SEGMENT}{name}")


def _add_group(
    g: Graph, sv: SchemaView, cls: ClassDefinition, slot: SlotDefinition
) -> URIRef | None:
    """The group node of ``slot`` (written once with its label and order), or None when it is in none."""
    name = slot.slot_group
    group = sv.get_slot(name) if name else None
    if group is None or not group.is_grouping_slot:
        return None
    node = _group_node(sv, cls, name)
    if (node, RDF.type, SH.PropertyGroup) not in g:
        g.add((node, RDF.type, SH.PropertyGroup))
        g.add((node, RDFS.label, Literal(group.title or group.name)))
        if group.rank is not None:
            g.add((node, SH.order, Literal(group.rank, datatype=XSD.integer)))
    return node


def _add_editor_and_viewer(g: Graph, prop: Node, slot: SlotDefinition) -> None:
    """The ``shui:editor`` and ``shui:viewer`` of the property shape, for the names the slot's annotations give."""
    for predicate, tag, terms in (
        (EDITOR, GenerationAnnotation.RP_EDITOR, EDITORS),
        (VIEWER, GenerationAnnotation.RP_VIEWER, VIEWERS),
    ):
        term = terms.get(annotation_text(slot, tag) or "")
        if term is not None:
            g.add((prop, predicate, term))


def _add_reference(g: Graph, sv: SchemaView, prop: Node, slot: SlotDefinition) -> None:
    """``rp:references`` the class IRI, for a slot that points at another aggregate by IRI (DEC-13)."""
    target = sv.get_class(slot.range) if slot.range else None
    if target is not None and not is_held(sv, slot):
        g.add((prop, REFERENCES, URIRef(sv.get_uri(target, expand=True))))


def _state_slots(sv: SchemaView, cls: ClassDefinition) -> set[str]:
    """The state and assignee slots of a class under a workflow (DEC-14); none for any other class."""
    if workflow_name_of(sv, cls.name) is None:
        return set()
    return {
        slot.name
        for slot in sv.class_induced_slots(cls.name)
        if URIRef(sv.get_uri(slot, expand=True)) in (WORKFLOW_STATUS, WORKFLOW_ASSIGNEES)
    }


def add_form_hints(g: Graph, sv: SchemaView) -> None:
    """Add the hints to the property shape of each induced slot of each class (``property_shapes``).

    It runs after ``_require_iri_nodes`` dropped the identifier slot's shape, which has none to hint.
    """
    filled = set(toolkit_filled_slots(sv))
    for cls in sv.all_classes().values():
        read_only = {*derived_slots(sv, cls.name), *filled, *_state_slots(sv, cls)}
        for slot, prop in property_shapes(g, sv, cls, identifier_dropped=True):
            group = _add_group(g, sv, cls, slot)
            if group is not None:
                g.add((prop, SH.group, group))
            if slot.name in read_only or is_internal(slot) or is_bookkeeping(slot):
                g.add((prop, READ_ONLY, Literal(True)))
            _add_reference(g, sv, prop, slot)
            _add_editor_and_viewer(g, prop, slot)
