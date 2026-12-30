"""The double and large integer values and the class of a part, below the plain bodies (split-the-api-kit D-1's fallback).

``DoubleValues`` types the double and large integer values of a JSON-LD body, and names the class
a node or a part of a body is. ``_type_of`` and ``_part_class`` live here, not in ``plain_bodies``,
because walking the parts of a JSON-LD body needs them and the chain of ``document-parts`` runs one
way (D-4).
"""

from typing import Any

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.formatutils import camelcase
from rdflib import XSD, URIRef

from rdf_persistence.api.services.document_classes import DocumentClasses, _tagged
from rdf_persistence.api.services.document_scope import (
    GRAPH_KEY,
    TYPE_KEYS,
    VALUE_KEY,
    DocumentScope,
)
from rdf_persistence.api.services.part_types import named_part_class
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.services.artifacts import TYPE_KEY
from rdf_persistence.schema.services.schema_slots import holds_lang_string, holds_owned_part

_JSON_LD_DOUBLE_FROM = 10**21  # JSON-LD 1.1 reads a whole number of this size or more as a double


class DoubleValues:
    """The double values of a body typed, and the class of each node and part of it."""

    def __init__(self, scope: DocumentScope, classes: DocumentClasses) -> None:
        self._scope = scope
        self._classes = classes

    def _type_of(self, value: Any, class_name: str) -> str:
        """The IRI of the class a body names for a node: the class itself or one of its subclasses."""
        family = {
            camelcase(c): str(self._classes._iri_of(self._scope.view.get_class(c)))
            for c in self._scope.view.class_descendants(class_name)
        }
        named = family.get(value) if isinstance(value, str) else None
        if named is None and value in family.values():
            named = value
        if named is None:
            raise InvalidBody(f"a {class_name} cannot be typed {value!r}")
        return named

    def _is_double(self, slot: SlotDefinition) -> bool:
        """Whether ``slot`` takes ``xsd:double``: the context leaves it untagged, so a write is typed here (PD-9).

        The range is a type whose nearest URI, up its ancestors, is ``xsd:double``: a type derived
        from double is one too.
        """
        return self._nearest_uri(slot) == XSD.double

    def _is_integer(self, slot: SlotDefinition) -> bool:
        """Whether ``slot`` takes ``xsd:integer``, or a type derived from it without a URI of its own."""
        return self._nearest_uri(slot) == XSD.integer

    def _nearest_uri(self, slot: SlotDefinition) -> URIRef | None:
        """The expanded ``uri`` of the type ``slot`` ranges over, or the nearest of its ancestors that has one."""
        range_name = str(slot.range) if slot.range else None
        if range_name is None or range_name not in self._scope.view.all_types():
            return None
        for ancestor in self._scope.view.type_ancestors(range_name):
            curie = self._scope.view.get_type(ancestor).uri
            if curie:
                return URIRef(self._scope.view.expand_curie(str(curie)))
        return None

    def _double_values(self, node: Any, class_name: str) -> Any:
        """``node``, a JSON-LD body of class ``class_name``, with its double and large integer values typed (PD-9).

        Per class, as a plain JSON body is: a key is looked up in the slots of the node's class, and an
        owned part is walked as its own class. ``@context`` and any key that is no slot stay as written.
        Known limit, for both: a slot is found by its name, whatever the body's own ``@context`` says.
        """
        if isinstance(node, list):
            return [self._double_values(item, class_name) for item in node]
        if not isinstance(node, dict):
            return node
        class_name = self._classes._named_class(node, class_name)
        slots = self._scope.slots[class_name]
        return {
            key: self._double_value(slots.get(key), key, value, class_name)
            for key, value in node.items()
        }

    def _double_value(
        self, slot: SlotDefinition | None, key: str, value: Any, class_name: str
    ) -> Any:
        """One entry of a JSON-LD node: typed if ``slot`` is a double or an integer, walked if it holds a part or is ``@graph``."""
        if key == GRAPH_KEY and isinstance(value, list):  # each node of the graph is its own class
            return [
                self._double_values(
                    item, self._classes._named_class(item, class_name, everywhere=True)
                )
                if isinstance(item, dict)
                else item
                for item in value
            ]
        if slot is None:
            return value
        if holds_owned_part(self._scope.view, slot):
            return self._double_parts(value, str(slot.range))
        if self._is_double(slot):
            return _typed_doubles(value, key)
        if self._is_integer(slot):
            return _typed_integers(value)
        return _tagged(value, key) if holds_lang_string(self._scope.view, slot) else value

    def _double_parts(self, value: Any, range_name: str) -> Any:
        """The owned parts ``value`` of a slot ranging over ``range_name``, each walked as the class it names (D-5)."""
        if isinstance(value, list):
            return [self._double_parts(item, range_name) for item in value]
        if not isinstance(value, dict):
            return value
        part = self._part_class(value, range_name, linked=True)
        # the type is decided: the node keeps that class alone, as a plain JSON part does (DD-8)
        key = next((key for key in TYPE_KEYS if key in value), None)
        typed = {k: (camelcase(part) if k == key else v) for k, v in value.items()}
        return self._double_values(typed, part)

    def _part_class(self, node: dict[str, Any], range_name: str, linked: bool = False) -> str:
        """The class the part ``node`` of a slot ranging over ``range_name`` is (D-5); ``linked``: a JSON-LD body, whose names may be compact IRIs."""
        named = next((node[key] for key in TYPE_KEYS if key in node), None)

        def class_named(value: Any) -> str:
            text = self._classes.expand_iri(value) if linked and isinstance(value, str) else value
            return str(self._scope.class_of[URIRef(self._type_of(text, range_name))].name)

        return named_part_class(self._scope.view, named, range_name, class_named)


def _typed_doubles(value: Any, term: str) -> Any:
    """What a body wrote on the double term ``term``, as typed value objects (PD-9).

    The context leaves a double untagged, so JSON-LD would read ``3`` as an integer and ``"3"`` as a
    string. A number or a string becomes ``{"@value": v, "@type": xsd:double}``; a list is typed item
    by item; anything else (a value object, say) is left to JSON-LD.

    Raises:
        InvalidBody: A boolean, which JSON-LD would read as ``xsd:boolean``.
    """
    if isinstance(value, list):
        return [_typed_doubles(item, term) for item in value]
    if isinstance(value, bool):
        raise InvalidBody(f"{term} must be a number, not a boolean")
    if isinstance(value, int | float | str):
        return {VALUE_KEY: value, TYPE_KEY: str(XSD.double)}
    return value


def _typed_integers(value: Any) -> Any:
    """``value`` of an integer slot, each whole number JSON-LD would read as a double as typed text."""
    if isinstance(value, list):
        return [_typed_integers(item) for item in value]
    if isinstance(value, int) and abs(value) >= _JSON_LD_DOUBLE_FROM:
        return {VALUE_KEY: str(value), TYPE_KEY: str(XSD.integer)}
    return value
