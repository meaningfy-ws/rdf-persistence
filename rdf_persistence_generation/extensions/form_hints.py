"""The form hints of the shapes (DEC-9, D-10): group, read-only, editor and viewer of each property shape.

The hints are non-validating: pyshacl ignores them. A UI reads them to lay out a form. ``sh:group``,
``sh:PropertyGroup`` and ``sh:order`` are SHACL core; the other terms are those of SHACL 1.2 UI
(Working Draft of 1 December 2026, DD-18), fixed in the one table ``FORM_TERMS``.
"""

from typing import NamedTuple

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, SH, XSD

from rdf_persistence.schema.services.schema_structure import annotation_text, derived_slots
from rdf_persistence_generation.checks.toolkit_filled import toolkit_filled_slots
from rdf_persistence_generation.extensions.shacl_constraints import shape_uri
from rdf_persistence_generation.generated.rp_generation import GenerationAnnotation

SHUI = "http://www.w3.org/ns/shacl-ui/"
GROUPS_SEGMENT = "groups/"


class FormTerms(NamedTuple):
    """The three predicates and the editor and viewer names an annotation may use, each with its term."""

    read_only: URIRef
    editor: URIRef
    viewer: URIRef
    editors: dict[str, URIRef]
    viewers: dict[str, URIRef]


def _terms(names: dict[str, str], suffix: str) -> dict[str, URIRef]:
    """Each name with the term of the draft: ``name`` in upper camel case, else the irregular spelling given."""
    return {
        name: URIRef(f"{SHUI}{spelling or name[0].upper() + name[1:] + suffix}")
        for name, spelling in names.items()
    }


FORM_TERMS = FormTerms(
    read_only=URIRef(f"{SHUI}readOnly"),
    editor=URIRef(f"{SHUI}editor"),
    viewer=URIRef(f"{SHUI}viewer"),
    editors=_terms(
        {
            "autoComplete": "",
            "blankNode": "",
            "boolean": "",
            "datePicker": "",
            "dateTimePicker": "",
            "details": "",
            "enumSelect": "",
            "instancesSelect": "",
            "iri": "IRIEditor",
            "numberField": "",
            "richText": "",
            "subClass": "",
            "textArea": "",
            "textAreaWithLang": "",
            "textField": "",
            "textFieldWithLang": "",
        },
        "Editor",
    ),
    viewers=_terms(
        {
            "blankNode": "",
            "details": "",
            "html": "HTMLViewer",
            "hyperlink": "",
            "image": "",
            "iri": "IRIViewer",
            "label": "",
            "langString": "",
            "literal": "",
            "valueTable": "",
        },
        "Viewer",
    ),
)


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
    """Add the hints to each property shape of ``g``, found by the ``sh:order`` the stock generator gave it."""
    filled = set(toolkit_filled_slots(sv))
    for cls in sv.all_classes().values():
        shape = shape_uri(sv, cls)
        props = {
            int(str(o)): p for p in g.objects(shape, SH.property) for o in g.objects(p, SH.order)
        }
        read_only = {*derived_slots(sv, cls.name), *filled}
        for index, slot in enumerate(sv.class_induced_slots(cls.name)):
            prop = props.get(index)
            if prop is None:
                continue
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
