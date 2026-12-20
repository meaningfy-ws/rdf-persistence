"""What the mapper's writer and reader ask of the schema, in one place.

``SchemaLookup`` answers from ``SchemaView`` as it goes, remembering only the induced slots of a
class and their predicates (PD-24): the generated class of a schema class, its identifier, its
slots with their predicates, the meaning IRI of an enum value, and whether a slot's value is a
node written and read with its owner. ``GraphWriter`` and ``GraphReader`` share it.
"""

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.formatutils import camelcase
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.persistence.services.generated_models import GeneratedModels
from rdf_persistence.schema.services.schema_annotations import slot_field
from rdf_persistence.schema.services.schema_slots import holds_owned_part


class SchemaLookup:
    """The classes, slots and enums of one schema, as the mapper's writer and reader need them."""

    def __init__(self, view: SchemaView, models: GeneratedModels) -> None:
        self.view = view
        self._models = models
        self.names = {camelcase(name): name for name in view.all_classes()}
        self._slots: dict[str, list[tuple[SlotDefinition, URIRef]]] = {}

    def model(self, schema_name: str) -> type[RpModel]:
        """The generated class of the schema class ``schema_name``."""
        return self._models.named(schema_name)

    def identifier(self, name: str) -> str | None:
        """The field that holds the identifier of the class ``name``, or None."""
        slot = self.view.get_identifier_slot(name, use_key=False)
        return slot_field(slot) if slot else None

    def slots_of(self, name: str) -> list[tuple[SlotDefinition, URIRef]]:
        """The induced slots of a class other than its identifier, each with its predicate."""
        if name not in self._slots:
            self._slots[name] = [
                (slot, URIRef(self.view.get_uri(slot, expand=True)))
                for slot in self.view.class_induced_slots(name)
                if not slot.identifier
            ]
        return self._slots[name]

    def is_enum(self, slot: SlotDefinition) -> bool:
        """True when the slot's range is an enum."""
        return slot.range in self.view.all_enums()

    def meaning(self, enum: str, text: str) -> URIRef | None:
        """The meaning IRI of the permissible value ``text`` of ``enum``, if it has one."""
        meaning = self.view.get_enum(enum).permissible_values[text].meaning
        return URIRef(self.view.expand_curie(meaning)) if meaning else None

    def enum_text(self, enum: str, term: Node) -> str:
        """The permissible value of ``enum`` whose meaning is ``term``; the term's text when none is."""
        for text in self.view.get_enum(enum).permissible_values:
            if self.meaning(enum, text) == term:
                return str(text)
        return str(term)

    def nests(self, slot: SlotDefinition, values: bool) -> bool:
        """True when the slot's value is a node written and read with its owner: an owned part, or
        on the value path a class with no identifier."""
        return holds_owned_part(self.view, slot) or bool(
            values and slot.range in self.view.all_classes() and self.identifier(slot.range) is None
        )

    def check_value(self, cls: type[BaseModel], root: object, advice: str) -> None:
        """Refuse a class that is no value of the schema, or a ``root`` that is no ``URIRef``.

        Raises:
            ValueError: the class is not in the schema, or has an identifier (``advice`` says what to use).
            TypeError: ``root`` is not a ``URIRef``.
        """
        name = self.names.get(cls.__name__)
        if name is None:
            raise ValueError(f"{cls.__name__} is not a class of the schema")
        if self.identifier(name):
            raise ValueError(f"{cls.__name__} has an identifier: {advice}")
        if type(root) is not URIRef:  # a BNode is a str too, and so is a URIRef's parent
            raise TypeError("root must be an IRI (URIRef)")
