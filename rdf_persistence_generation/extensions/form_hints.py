"""The form hints of the shapes (DEC-9, D-10): group, read-only, editor and viewer of each property shape.

The hints are non-validating: pyshacl ignores them. A UI reads them to lay out a form. ``sh:group``,
``sh:PropertyGroup`` and ``sh:order`` are SHACL core; the other terms are those of SHACL 1.2 UI
(Working Draft of 1 December 2026, DD-18), fixed in the one table ``FORM_TERMS`` of ``form_terms``.
"""

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, SH, XSD

from rdf_persistence.schema.services.schema_structure import annotation_text, derived_slots
from rdf_persistence_generation.checks.toolkit_filled import toolkit_filled_slots
from rdf_persistence_generation.extensions.shacl_constraints import property_shapes
from rdf_persistence_generation.form_terms import FORM_TERMS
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


def add_form_hints(g: Graph, sv: SchemaView) -> None:
    """Add the hints to the property shape of each induced slot of each class (``property_shapes``).

    It runs after ``_require_iri_nodes`` dropped the identifier slot's shape, which has none to hint.
    """
    filled = set(toolkit_filled_slots(sv))
    for cls in sv.all_classes().values():
        read_only = {*derived_slots(sv, cls.name), *filled}
        for slot, prop in property_shapes(g, sv, cls, identifier_dropped=True):
            group = _add_group(g, sv, cls, slot)
            if group is not None:
                g.add((prop, SH.group, group))
            if slot.name in read_only:
                g.add((prop, FORM_TERMS.read_only, Literal(True)))
            editor = annotation_text(slot, GenerationAnnotation.RP_EDITOR)
            if editor in FORM_TERMS.editors:
                g.add((prop, FORM_TERMS.editor, FORM_TERMS.editors[editor]))
            viewer = annotation_text(slot, GenerationAnnotation.RP_VIEWER)
            if viewer in FORM_TERMS.viewers:
                g.add((prop, FORM_TERMS.viewer, FORM_TERMS.viewers[viewer]))
