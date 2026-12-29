"""The JSON-LD context of the GraphQL names, made from the one REST serves (graphql-rest-coverage D-15).

A field name is unique within its class only, so a field's term stands in the context of its type.
REST's ``@vocab`` is left out: with it, an object with no ``__typename`` would give a triple for
each of its fields. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from typing import Any

from graphql import GraphQLObjectType, GraphQLSchema
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.formatutils import camelcase

from rdf_persistence.api.entrypoints.graphql_names import ID, JSON_KEY, MODEL_CLASS
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.services.document_scope import class_iri


def graphql_context(kit: ServiceKit, schema: GraphQLSchema) -> dict[str, Any]:
    """The terms by which an object of an answer that selects ``__typename`` is read as RDF."""
    rest = kit.documents.context
    terms = {term: meaning for term, meaning in rest.items() if _is_prefix(term, meaning)}
    terms |= {"@version": rest["@version"], ID: "@id", "__typename": "@type"}
    for kind in schema.type_map.values():
        if isinstance(kind, GraphQLObjectType) and MODEL_CLASS in kind.extensions:
            cls = kind.extensions[MODEL_CLASS]
            fields = _fields(kit, cls, kind)
            terms[kind.name] = {"@id": str(class_iri(kit.view, cls)), "@context": fields}
    return terms


def _is_prefix(term: str, meaning: Any) -> bool:
    if isinstance(meaning, dict):
        return bool(meaning.get("@prefix"))
    return not term.startswith("@") and not meaning.startswith("@")


def _fields(kit: ServiceKit, cls: ClassDefinition, kind: GraphQLObjectType) -> dict[str, Any]:
    """REST's definition of each field that is a slot, under its GraphQL name and with the slot's own IRI."""
    rest = kit.documents.context
    own = rest.get(camelcase(cls.name), {}).get("@context", {})  # what REST defines for the class
    terms: dict[str, Any] = {}
    for name, field in kind.fields.items():
        key = field.extensions.get(JSON_KEY, "")
        for predicate in kit.documents.slot_predicates(cls, [key]):  # none for a name of no slot
            term = own.get(key) or rest.get(key, {})
            # the identifier's term is "@id" itself
            terms[name] = term if isinstance(term, str) else {**term, "@id": str(predicate)}
    return terms
