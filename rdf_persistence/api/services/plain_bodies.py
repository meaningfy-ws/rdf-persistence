"""The plain bodies of Documents: JSON read, typed by the schema, and expanded to triples (split-the-api-kit D-1).

``PlainBodies`` turns the bytes of a body into a JSON object within the bound, types a plain JSON
body by the schema so the generated context reads it, and types the double and large integer
values of a JSON-LD body. It sits above ``DocumentClasses`` and ``DocumentScope`` and below ``Documents``.
"""

import json
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from rdflib import Graph, URIRef

from rdf_persistence.api.services.document_classes import DocumentClasses, _bound, _tagged
from rdf_persistence.api.services.document_scope import (
    LANGUAGE_KEY,
    NOT_INLINE,
    ONE_GRAPH,
    TYPE_KEYS,
    VALUE_KEY,
    DocumentScope,
)
from rdf_persistence.api.services.double_values import (
    DoubleValues,
    _typed_doubles,
    _typed_integers,
)
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.core.services.artifacts import (
    CONTEXT_KEY,
    ID_KEY,
    TYPE_KEY,
)
from rdf_persistence.persistence.services import jsonld
from rdf_persistence.persistence.services.jsonld import (
    ABSOLUTE_IRIS,
    INVALID_ID,
    INVALID_IRI,
    OBJECT_OR_ARRAY,
    InvalidIriRefused,
    JsonLdError,
    NamedGraphRefused,
    NotADocumentRefused,
    RelativeIriRefused,
    RemoteContextRefused,
    triples_of,
)
from rdf_persistence.schema.services.schema_annotations import (
    is_client_written,
    is_internal,
    json_name,
)
from rdf_persistence.schema.services.schema_slots import holds_lang_string, holds_owned_part

_ID_NOT_TEXT = "invalid @id value"  # the JSON-LD 1.1 error code


class PlainBodies:
    """A body read as JSON, typed by the schema, and expanded to the triples of one node."""

    def __init__(self, scope: DocumentScope, classes: DocumentClasses) -> None:
        self._scope = scope
        self._classes = classes
        self._doubles = DoubleValues(scope, classes)

    def body_class(self, body: dict[str, Any], cls: ClassDefinition) -> ClassDefinition:
        """The class ``body`` says it is, ``cls`` or a subclass of it; ``cls`` when it names none.

        Raises:
            InvalidBody: The ``type`` names a class that is not ``cls`` or below it.
        """
        named = next((body[key] for key in TYPE_KEYS if key in body), None)
        if named is None:
            return cls
        return self._scope.class_of[URIRef(self._doubles._type_of(named, cls.name))]

    def field_names(self, cls: ClassDefinition) -> frozenset[str]:
        """The JSON names of the slots of ``cls`` a client writes: all but the ``internal`` and ``toolkit_filled`` ones."""
        return frozenset(
            name for name, slot in self._scope.slots[cls.name].items() if is_client_written(slot)
        )

    def plain_body(self, data: bytes) -> dict[str, Any]:
        """The JSON object ``data`` holds, within the bound on objects and values.

        Raises:
            InvalidBody: ``data`` is not valid JSON, or not an object.
            PayloadTooLarge: The body holds more objects and list values than the limit; the
                generated context, which a read carries, is not counted.
        """
        try:
            body = json.loads(data)
        except (ValueError, RecursionError) as error:  # the second: brackets nested past the parser
            raise InvalidBody(f"the body is not valid JSON: {str(error)[:200]}") from error
        if not isinstance(body, dict):
            raise InvalidBody("the body must be a JSON object")
        counted = body
        if body.get(CONTEXT_KEY) == self._scope.context:
            counted = {key: value for key, value in body.items() if key != CONTEXT_KEY}
        _bound(counted, self._scope.max_nodes)
        return body

    def _document(self, data: bytes, media_type: str, cls: ClassDefinition) -> dict[str, Any]:
        body = self.plain_body(data)
        if media_type == JSON_LD:
            return dict(self._doubles._double_values(body, cls.name))
        return self._plain_document(body, cls)

    def typed_document(self, body: dict[str, Any], cls: ClassDefinition) -> dict[str, Any]:
        """A plain JSON ``body``, partial or whole, as the JSON-LD document a JSON request is read as.

        Raises:
            InvalidBody: A key is no slot of the class or names an ``internal`` one, or a value or
                type is one a plain JSON body cannot have.
        """
        return self._plain_document(body, cls)

    def _plain_document(self, body: dict[str, Any], cls: ClassDefinition) -> dict[str, Any]:
        """A plain JSON ``body`` as a JSON-LD document: typed by the schema, read with the generated context."""
        body = {
            key: value for key, value in body.items() if key != CONTEXT_KEY
        }  # ours is the only one
        try:
            # the root's keys are the slots of the class it names, the route's class or a subclass
            root = self._classes._named_class(body, cls.name)
            return {**self._typed(body, root), CONTEXT_KEY: self._scope.context}
        except RecursionError as error:
            raise InvalidBody("the body is nested too deeply") from error

    def expand(self, body: dict[str, Any], cls: ClassDefinition) -> Graph:
        """The triples of a plain JSON ``body`` of class ``cls``, as the router reads a JSON request.

        The keys are the JSON names of the class's slots; the types of the body and its owned parts
        come from the schema, and the generated context alone decides how the values read.

        Raises:
            InvalidBody: A key is no slot of the class, or names an ``internal`` one, or the body is
                not valid JSON-LD once typed.
        """
        return self._triples(self._plain_document(body, cls))

    def _typed(self, node: dict[str, Any], class_name: str) -> dict[str, Any]:
        """``node`` with an ``@type`` on it and on every owned part below, as the schema says.

        A key is a slot of the class (by its JSON name), ``@id`` or the type; anything else, a compact
        or full IRI included, is refused.
        """
        slots = self._scope.slots[class_name]
        typed: dict[str, Any] = {
            TYPE_KEY: str(self._classes._iri_of(self._scope.view.get_class(class_name)))
        }
        for key, value in node.items():
            if key in TYPE_KEYS:
                typed[TYPE_KEY] = self._doubles._type_of(value, class_name)
            elif key == ID_KEY:
                typed[key] = value
            elif key in slots and is_internal(slots[key]):
                raise InvalidBody(f"{key} is set by the service")
            elif key in slots:
                typed[key] = self._valued(slots[key], value)
            else:
                raise self._unknown(key, class_name)
        return typed

    def _valued(self, slot: SlotDefinition, value: Any) -> Any:
        if holds_owned_part(self._scope.view, slot):
            return self._typed_parts(value, str(slot.range))
        if self._doubles._is_double(slot):
            return _typed_doubles(self._plain(value), json_name(slot))
        if self._doubles._is_integer(slot):
            return _typed_integers(self._plain(value))
        if holds_lang_string(self._scope.view, slot):
            return _tagged(self._plain_language_strings(value), json_name(slot))
        return self._plain(value)

    def _typed_parts(self, value: Any, class_name: str) -> Any:
        if isinstance(value, list):
            return [self._typed_parts(item, class_name) for item in value]
        if not isinstance(value, dict):
            return value
        part = self._doubles._part_class(value, class_name)
        # the type is decided: ``_typed`` gives the part the IRI of its class
        return self._typed({k: v for k, v in value.items() if k not in TYPE_KEYS}, part)

    def _plain(self, value: Any) -> Any:
        """A value that is no part: a literal, or a reference, an IRI string or an object holding only its ``@id``."""
        if isinstance(value, list):
            return [self._plain(item) for item in value]
        if isinstance(value, dict) and set(value) != {ID_KEY}:
            raise InvalidBody("a reference is an IRI, or an object with only an @id")
        return value

    def _plain_language_strings(self, value: Any) -> Any:
        """The value of a language-string slot: a value object ``{"@value", "@language"}`` instead of a reference."""
        if isinstance(value, list):
            return [self._plain_language_strings(item) for item in value]
        if (
            isinstance(value, dict)
            and value.keys() != {VALUE_KEY, LANGUAGE_KEY}
            and set(value) != {ID_KEY}
        ):
            raise InvalidBody("a language string is a value object with an @value and a @language")
        return value

    def _unknown(self, key: str, class_name: str) -> InvalidBody:
        """The refusal of a key the class has no slot for; it names the internal slot the key stands for."""
        predicate = jsonld.expand_key(self._scope.terms, key)
        if (
            predicate is not None
            and not predicate.startswith("@")
            and URIRef(predicate) in self._scope.internal
        ):
            return InvalidBody(f"{self._scope.internal[URIRef(predicate)]} is set by the service")
        return InvalidBody(f"a {class_name} has no field {key!r}")

    @staticmethod
    def _triples(document: dict[str, Any]) -> Graph:
        try:
            return triples_of(document)
        except RemoteContextRefused as error:
            raise InvalidBody(NOT_INLINE) from error
        except NamedGraphRefused as error:
            raise InvalidBody(ONE_GRAPH) from error
        except RelativeIriRefused as error:
            raise InvalidBody(ABSOLUTE_IRIS) from error
        except InvalidIriRefused as error:
            raise InvalidBody(INVALID_IRI) from error
        except NotADocumentRefused as error:
            raise InvalidBody(OBJECT_OR_ARRAY) from error
        except Exception as error:  # pyld and the N-Quads parser raise their own types
            if isinstance(error, JsonLdError) and error.code == _ID_NOT_TEXT:
                raise InvalidBody(INVALID_ID) from error
            raise InvalidBody(f"the body is not valid JSON-LD: {str(error)[:200]}") from error
