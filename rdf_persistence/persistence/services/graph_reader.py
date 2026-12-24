"""Reading an object from a graph: the reading half of the mapper.

An owned part is read as the most specific of its stored types among the members of the slot's
range (the range, when concrete, and its concrete descendants); any other part is refused with
``StoredDataInvalid`` (class-hierarchy-parts D-4, DEC-3). A multivalued slot with no statement is,
on the value path, an empty list, and nested values come back sorted by their JSON, so the order
does not depend on the graph.
"""

from dataclasses import dataclass
from typing import Any

from linkml_runtime.linkml_model.meta import SlotDefinition
from pydantic import BaseModel
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.persistence.services.part_class import PartClasses
from rdf_persistence.persistence.services.schema_lookup import SchemaLookup
from rdf_persistence.schema.services.schema_annotations import is_bookkeeping, slot_field
from rdf_persistence.schema.services.schema_slots import holds_iri, holds_lang_string


@dataclass(frozen=True, slots=True)
class _Walk:
    """What a read carries down the graph: the graph, the nodes on the path (a cycle guard) and
    whether it is the value path (DEC-6)."""

    graph: Graph
    path: frozenset[Node]
    values: bool

    def into(self, node: Node) -> "_Walk":
        """The walk one node deeper."""
        return _Walk(self.graph, self.path | {node}, self.values)


class GraphReader:
    """Builds an object, and its owned parts, from a graph, as ``SchemaLookup`` describes its class."""

    def __init__(self, schema: SchemaLookup) -> None:
        self._schema = schema
        self._parts = PartClasses(schema.view)

    def read_root[M: BaseModel](
        self, cls: type[M], iri: str, graph: Graph, graph_iri: URIRef | None
    ) -> M:
        """The object of class ``cls`` rooted at ``iri``; tracking slots from the statements about ``graph_iri``.

        Raises:
            ValueError: ``graph`` has no statement about ``iri``, or its owned parts form a cycle.
        """
        root = URIRef(iri)
        if (root, None, None) not in graph:
            raise ValueError(f"the graph has no statements about {iri}")
        return self._read(cls, root, graph_iri, _Walk(graph, frozenset(), False))

    def read_value[M: BaseModel](self, cls: type[M], graph: Graph, root: URIRef) -> M:
        """The value of class ``cls`` (no identifier) rooted at the named ``root``.

        Raises:
            ValueError: ``cls`` is not in the schema or has an identifier, or ``graph`` has no
                statement about ``root``.
            TypeError: ``root`` is not a ``URIRef``.
        """
        self._schema.check_value(cls, root, "read it with from_graph")
        if (root, None, None) not in graph:
            raise ValueError(f"the graph has no statements about {root}")
        return self._read(cls, root, None, _Walk(graph, frozenset(), True))

    def _read[M: BaseModel](
        self,
        cls: type[M],
        node: Node,
        tracked_by: URIRef | None,
        walk: _Walk,
    ) -> M:
        walk = self._enter(node, walk)
        name = self._schema.names[cls.__name__]
        data = self._identity(cls, name, node)
        for slot, predicate in self._schema.slots_of(name):
            subject = tracked_by if is_bookkeeping(slot) else node
            if subject is None:
                continue
            found = self._in_order(
                slot,
                [
                    self._value(name, slot, o, walk)
                    for o in sorted(walk.graph.objects(subject, predicate), key=_by_text_and_tag)
                ],
                walk.values,
            )
            self._keep(data, slot, found, walk.values)
        return cls.model_validate(data)

    @staticmethod
    def _enter(node: Node, walk: _Walk) -> _Walk:
        """``walk`` one node further down; a node already on the path is a cycle."""
        if node in walk.path:
            raise ValueError(f"the owned parts of the graph form a cycle at {node}")
        return walk.into(node)

    def _identity(self, cls: type[BaseModel], name: str, node: Node) -> dict[str, Any]:
        """The identifier entry of the model's data: the node's IRI, or nothing for a class with none."""
        data: dict[str, Any] = {}
        if identifier := self._schema.identifier(name):
            if isinstance(node, BNode):
                raise ValueError(f"a {cls.__name__} needs an IRI, found a blank node")
            data[identifier] = str(node)
        return data

    @staticmethod
    def _keep(data: dict[str, Any], slot: SlotDefinition, found: list[Any], values: bool) -> None:
        """Put what was read for ``slot`` in ``data``; on the value path a multivalued slot keeps ``[]`` (DEC-4)."""
        if found:
            data[slot_field(slot)] = found if slot.multivalued else found[0]
        elif values and slot.multivalued:
            data[slot_field(slot)] = []

    def _in_order(self, slot: SlotDefinition, found: list[Any], values: bool) -> list[Any]:
        """On the value path, nested values sorted by their JSON (DEC-5); otherwise as read."""
        if values and self._schema.nests(slot, values):
            return sorted(found, key=lambda part: part.model_dump_json())
        return found

    def _value(
        self,
        owner: str,
        slot: SlotDefinition,
        term: Node,
        walk: _Walk,
    ) -> Any:
        """The Python value of ``term`` in ``slot`` of the class ``owner``; a language string keeps its literal.

        Raises:
            StoredDataInvalid: ``term`` is not a language-tagged literal in a ``lang_string`` slot, or
                it is a language-tagged literal in any other slot (PD-14); the tag is never dropped.
                Or ``term`` is an IRI in a slot that holds no IRI (#656).
        """
        if self._schema.nests(slot, walk.values):
            self._enter(term, walk)  # a cycle is named as one, whatever its nodes are typed
            part = self._parts.of(owner, slot, term, walk.graph)
            return self._read(self._schema.model(part), term, None, walk)
        if self._schema.is_enum(slot):
            return self._schema.enum_text(slot.range, term)
        view = self._schema.view
        tag = term.language if isinstance(term, Literal) else None
        if holds_lang_string(view, slot):
            if not tag:
                raise StoredDataInvalid(
                    f"{owner}.{slot.name} is a lang_string but holds {term.n3()}, which has no "
                    "language tag; give it a tag with a SPARQL migration"
                )
            return term
        if tag:
            raise StoredDataInvalid(
                f"{owner}.{slot.name} holds a language-tagged literal (@{tag}); "
                "range the slot lang_string"
            )
        if holds_iri(view, slot):
            return str(term)
        if isinstance(term, URIRef):
            raise StoredDataInvalid(
                f"{owner}.{slot.name} holds the IRI {term.n3()}; its range {slot.range} holds no "
                "IRI: fix the data with a SPARQL migration"
            )
        return term.toPython() if isinstance(term, Literal) else str(term)


def _by_text_and_tag(term: Node) -> tuple[str, str]:
    """The order of the objects of a slot: by text, then by language tag (an IRI or blank node has none)."""
    return str(term), getattr(term, "language", None) or ""
