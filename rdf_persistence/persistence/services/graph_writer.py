"""Writing an object as triples: the writing half of the mapper.

What a value becomes: an owned part, a node; a class-ranged slot that is not owned, or a ``uri``
slot, the IRI; an enum value, its meaning IRI when it has one; anything else, a literal. Internal
slots are written (the toolkit persists them). The tracking slots (``bookkeeping``) are never
written: the session writes them as statements about the graph IRI.
"""

from collections.abc import Iterable
from typing import Any

from linkml_runtime.linkml_model.meta import SlotDefinition
from pydantic import BaseModel
from rdflib import RDF, BNode, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.persistence.services.schema_lookup import SchemaLookup
from rdf_persistence.schema.services.schema_annotations import is_bookkeeping, slot_field
from rdf_persistence.schema.services.served_structure import rdf_term


class GraphWriter:
    """Writes an object, and its owned parts, into a graph, as ``SchemaLookup`` describes its class."""

    def __init__(self, schema: SchemaLookup) -> None:
        self._schema = schema

    def write(self, obj: BaseModel, subject: Node, graph: Graph, *, values: bool = False) -> None:
        """Add the triples of ``obj`` at ``subject`` to ``graph``; ``values`` is the value path."""
        name = self._schema.names[type(obj).__name__]
        graph.add((subject, RDF.type, URIRef(self._schema.view.get_uri(name, expand=True))))
        for slot, predicate in self._schema.slots_of(name):
            if is_bookkeeping(slot):
                continue
            for value in _listed(getattr(obj, slot_field(slot))):
                graph.add((subject, predicate, self._term(slot, value, graph, values=values)))

    def _term(
        self, slot: SlotDefinition, value: Any, graph: Graph, *, values: bool = False
    ) -> Node:
        if self._schema.nests(slot, values):
            return self._write_part(value, graph, values=values)
        if isinstance(value, BaseModel):
            raise ValueError(f"slot {slot.name} holds an object but is not owned: give its IRI")
        return rdf_term(self._schema.view, slot, value)

    def _write_part(self, part: BaseModel, graph: Graph, *, values: bool = False) -> Node:
        identifier = self._schema.identifier(self._schema.names[type(part).__name__])
        node = URIRef(getattr(part, identifier)) if identifier else BNode()
        self.write(part, node, graph, values=values)
        return node


def _listed(value: Any) -> Iterable[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]
