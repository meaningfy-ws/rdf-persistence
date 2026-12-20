"""What a slot's range says, and which modules and slots a schema declares itself (PD-22).

The reads of a slot's values (owned parts, IRIs, language strings, text, labels) and of the
schema's own modules and declared slots. Needs only ``linkml-runtime``.
"""

from pathlib import Path

from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, RDFS, SKOS, XSD, URIRef

from rdf_persistence.schema.services.schema import PACKAGE_DIR
from rdf_persistence.schema.services.schema_annotations import is_owned

URI_TYPES = frozenset({"uri", "uriorcurie"})
LABEL_PREDICATES = frozenset({SKOS.prefLabel, RDFS.label})  # the properties of a label slot


def holds_owned_part(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are objects the aggregate owns, written as nodes of its graph."""
    return slot.range in view.all_classes() and is_owned(slot)


def holds_iri(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are IRIs: a reference to another aggregate, or a ``uri`` slot."""
    if slot.range in view.all_classes():
        return not is_owned(slot)
    return bool(URI_TYPES & set(view.type_ancestors(slot.range)))


def datatype_of(view: SchemaView, range_: str) -> URIRef:
    """The datatype IRI of the type ``range_``: its URI, expanded."""
    return URIRef(view.expand_curie(str(view.get_type(range_).uri)))


def is_lang_range(view: SchemaView, range_name: str | None) -> bool:
    """True when the range is a type that is, or derives from, ``rdf:langString`` (PD-14).

    The test is on the expanded IRI of the type and of its ancestors, never on a CURIE (D-9).
    """
    return (
        range_name is not None
        and range_name in view.all_types()
        and any(
            datatype_of(view, ancestor) == RDF.langString
            for ancestor in view.type_ancestors(range_name)
        )
    )


def holds_lang_string(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are language strings: its range is ``lang_string`` or derives from it (PD-14)."""
    return is_lang_range(view, slot.range or str(view.schema.default_range))


def holds_text(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are plain text: ``rdf_term`` writes them as plain literals.

    Not an enum, not an IRI, and a type whose URI is ``xsd:string``: a type derived from string with a
    URI of its own is not text.
    """
    range_ = slot.range or str(view.schema.default_range)
    if range_ in view.all_enums() or range_ in view.all_classes() or holds_iri(view, slot):
        return False
    return datatype_of(view, range_) == XSD.string


def is_toolkit_schema(folder: Path, *, roots: tuple[Path, ...] = (PACKAGE_DIR,)) -> bool:
    """True for the toolkit's own schemas, which PD-23 exempts from the class-level rules.

    ``roots`` are the folders that count as the toolkit's; the library knows only its own. The
    generator passes its folder too, so the library never names it (PD-5).
    """
    return any(folder.resolve().is_relative_to(root) for root in roots)


def own_schemas(view: SchemaView, folder: Path) -> list[SchemaDefinition]:
    """The modules of the closure kept in ``folder``, beside the root schema (not the metamodel's)."""
    view.imports_closure()
    return [
        schema
        for schema in view.schema_map.values()
        if schema.source_file and Path(schema.source_file).resolve().parent == folder.resolve()
    ]


def own_classes(schemas: list[SchemaDefinition]) -> list[ClassDefinition]:
    return [cls for schema in schemas for cls in schema.classes.values()]


def declared_slot_names(cls: ClassDefinition) -> list[str]:
    """The slots a class declares or narrows itself, in declaration order, as opposed to inherited ones."""
    return list(dict.fromkeys([*cls.slots, *cls.attributes, *cls.slot_usage]))


def declared_slots(cls: ClassDefinition) -> set[str]:
    """The slots a class declares or narrows itself, as opposed to the ones it inherits."""
    return set(declared_slot_names(cls))


def label_slots(view: SchemaView, cls: ClassDefinition) -> list[SlotDefinition]:
    """The slots of ``cls`` whose ``slot_uri`` expands to ``skos:prefLabel`` or ``rdfs:label`` (D-5).

    A language-string slot comes first, then the others by name (D-36): the first is the one shown.
    """
    found = [
        slot
        for slot in view.class_induced_slots(cls.name)
        if URIRef(view.get_uri(slot, expand=True)) in LABEL_PREDICATES
    ]
    return sorted(found, key=lambda slot: (not holds_lang_string(view, slot), str(slot.name)))
