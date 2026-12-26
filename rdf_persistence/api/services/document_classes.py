"""The classes of a schema as the documents read them, and the helpers every part of ``Documents`` calls.

``DocumentClasses`` answers which class an IRI, a type list or a body names, and holds the frames
of the types the service serves; the module functions check a value a body wrote on a
language-string term and bound a body's size (split-the-api-kit D-1).
"""

import json
from collections.abc import Iterable
from functools import cached_property
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.formatutils import camelcase
from rdflib import URIRef
from rdflib.term import Node

from rdf_persistence.api.services.document_scope import (
    LANGUAGE_KEY,
    TYPE_KEYS,
    VALUE_KEY,
    DocumentScope,
    class_iri,
    part_predicates,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidBody,
    NotFound,
    PayloadTooLarge,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.core.domain.lang_string import LANGUAGE_TAG
from rdf_persistence.core.services.artifacts import FRAME_SUFFIX, TYPE_KEY
from rdf_persistence.persistence.services import jsonld
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_roots import served_roots
from rdf_persistence.schema.services.served_structure import tenant_root_class
from rdf_persistence.schema.services.specificity import most_specific


class DocumentClasses:
    """Which class an IRI, a list of types or a body names, and the frames of the served types."""

    def __init__(self, scope: DocumentScope) -> None:
        self._scope = scope

    @cached_property
    def tenant_root(self) -> ClassDefinition:
        """The class of the tenant's root object.

        Raises:
            LookupError: The schema has none or several.
        """
        return tenant_root_class(self._scope.view)

    def family(self, cls: ClassDefinition) -> set[URIRef]:
        """The IRIs of ``cls`` and of the classes derived from it."""
        return self._scope.family[cls.name]

    def serves(self, cls: ClassDefinition, types: Iterable[str]) -> bool:
        """Whether ``cls``, or a class derived from it, is among the class IRIs ``types``."""
        return bool(self.family(cls) & {URIRef(t) for t in types})

    @cached_property
    def aggregates(self) -> dict[str, ClassDefinition]:
        """The aggregate types the generic router serves, by the path they are served at."""
        return {
            str(annotation_text(cls, RpAnnotation.RP_PATH)): cls
            for cls in served_roots(self._scope.view)
        }

    def served_class(self, types: Iterable[str]) -> ClassDefinition:
        """The served class a stored member is of, from the IRIs of its ``types`` (PD-5).

        Of the served classes whose family meets the types (a member typed only as a subclass with
        no path of its own answers its served root, never the subclass), the most specific one
        (none of the others descends from it); of two unrelated ones, the first by schema name, so
        every read answers the same.

        Raises:
            StoredDataInvalid: None of the types is a class the service serves.
        """
        named = {str(t) for t in types}
        found = [cls for cls in self.aggregates.values() if self.serves(cls, named)]
        chosen = self._most_specific(found)
        if chosen is None:
            raise StoredDataInvalid(
                f"the member is of no class the service serves: {sorted(named)}"
            )
        return chosen

    def stored_class(self, cls: ClassDefinition, types: Iterable[str]) -> ClassDefinition:
        """The class a stored node is of: the most specific of ``cls``'s family among ``types``.

        A descendant beats its ancestor; of two unrelated classes, the first by schema name, so
        every read answers the same.

        Raises:
            NotFound: None of the types is ``cls`` or a class derived from it.
        """
        view = self._scope.view
        named = {URIRef(str(t)) for t in types} & self.family(cls)
        found = [
            c
            for c in map(view.get_class, view.class_descendants(cls.name))
            if self._iri_of(c) in named
        ]
        chosen = self._most_specific(found)
        if chosen is None:
            raise NotFound(f"the node is of no class of the family of {cls.name}")
        return chosen

    def rendered_class(
        self, types: Iterable[str], cls: ClassDefinition | None = None
    ) -> ClassDefinition:
        """The class a stored member of the route of ``cls`` is rendered as, from its class IRIs ``types``.

        ``cls`` is the route's class; none for a member of a collection, whose route is the served
        class its types name (``served_class``).

        Raises:
            NotFound: None of the types is ``cls`` or a class derived from it.
            StoredDataInvalid: ``cls`` is none and no type is a class the service serves.
        """
        named = [str(t) for t in types]
        return self.stored_class(cls or self.served_class(named), named)

    def _most_specific(self, found: list[ClassDefinition]) -> ClassDefinition | None:
        """Of ``found``, a class none of the others descends from; the first by name; or None."""
        chosen = most_specific(
            self._scope.view,
            [cls.name for cls in found],
            family_iris=self._scope.family.__getitem__,
        )
        return None if chosen is None else self._scope.view.get_class(chosen)

    def _frame_of(self, class_name: str) -> dict[str, Any]:
        frames = self._scope.frames
        if class_name not in frames:
            text = (self._scope.folder / f"{class_name}{FRAME_SUFFIX}").read_text(encoding="utf-8")
            frames[class_name] = json.loads(text)
        return frames[class_name]

    def require_frames(self) -> None:
        """Read the frame of every type the service serves, so a folder without one stops start-up.

        Raises:
            OSError: A frame is missing.
            LookupError: The schema has no tenant root class.
        """
        for cls in (*self.aggregates.values(), self.tenant_root):
            self._frame_of(cls.name)

    def _part_predicates(self) -> dict[Node, set[URIRef]]:
        """The predicates of the owned-part slots, by the classes they take."""
        return part_predicates(self._scope.view, self._scope.slots, self._scope.family)

    def _iri_of(self, cls: ClassDefinition) -> URIRef:
        return class_iri(self._scope.view, cls)

    def _named_class(self, node: dict[str, Any], class_name: str, everywhere: bool = False) -> str:
        """The class a node says it is, when it names ``class_name`` or a subclass of it (any class, if ``everywhere``); else ``class_name``."""
        view = self._scope.view
        named = next((node[key] for key in TYPE_KEYS if key in node), None)
        if isinstance(named, str):
            candidates = view.all_classes() if everywhere else view.class_descendants(class_name)
            for name in candidates:
                if named in (camelcase(name), str(self._iri_of(view.get_class(name)))):
                    return str(name)
        return class_name

    def expand_iri(self, text: str) -> str:
        """``text`` as the generated context expands an IRI value: ``prefix:local`` becomes the full IRI.

        It is the inverse of the compaction ``frame`` does and of the expansion a write does
        (``"@type": "@id"`` terms), so a filter value reads as a body value does. Anything the
        context does not expand (a full IRI, an undeclared prefix, a bare word) returns ``text``
        unchanged; the caller's checks then decide. It reads the term map built at construction:
        no pyld call, so nothing waits on the lock.
        """
        return jsonld.expand_id(self._scope.terms, text)


def _tagged(value: Any, term: str) -> Any:
    """What a body wrote on the language-string term ``term``, its value objects checked (PD-15).

    Raises:
        InvalidBody: A value object whose ``@language`` or ``@value`` is no string, or whose tag is
            not well formed (``LANGUAGE_TAG``); rdflib would take ``"en\\n"``.
    """
    if isinstance(value, list):
        return [_tagged(item, term) for item in value]
    if isinstance(value, dict) and LANGUAGE_KEY in value:
        tag = value[LANGUAGE_KEY]
        if not isinstance(tag, str) or not LANGUAGE_TAG.fullmatch(tag):
            raise InvalidBody(f"{term}: {str(tag)[:40]!r} is not a well-formed language tag")
    return value


def _bound(body: dict[str, Any], limit: int) -> None:
    """Raise unless the body holds at most ``limit`` objects and list values; counted without recursion.

    A value object counts as the scalar it holds.
    """
    pending: list[Any] = [body]
    count = 0
    while pending:
        value = _held(pending.pop())
        if isinstance(value, dict):
            count += 1
            if count > limit:
                raise PayloadTooLarge(f"a body holds at most {limit} objects")
            pending.extend(value.values())
        elif isinstance(value, list):
            count += sum(
                not isinstance(_held(item), dict | list) for item in value
            )  # a list of strings costs as much as one of objects
            if count > limit:
                raise PayloadTooLarge(f"a body holds at most {limit} objects and values in lists")
            pending.extend(value)


def _held(value: Any) -> Any:
    """The scalar a value object holds; any other ``value`` as it is."""
    if (
        isinstance(value, dict)
        and VALUE_KEY in value
        and value.keys() <= {VALUE_KEY, TYPE_KEY, LANGUAGE_KEY}
        and not any(isinstance(item, dict | list) for item in value.values())
    ):
        return value[VALUE_KEY]
    return value
