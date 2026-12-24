"""What a collection is: the pure reads of its shape (PD-7, PD-8, PD-28).

A collection is a root typed with a class that has ``ReferenceCollection`` among its ancestors, with
a member class and a rule. The write guard (``write_guards``) and the reads (``reference_collections``)
share these helpers; none reads a store.
"""

from collections.abc import Collection, Mapping, Sequence
from typing import cast

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef

from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    ReferenceCollection,
)
from rdf_persistence.schema.services.schema_families import family
from rdf_persistence.schema.services.specificity import most_specific

COLLECTION_MIXIN = "ReferenceCollection"


def collection_classes(view: SchemaView) -> dict[URIRef, str]:
    """The schema name of each class with ``ReferenceCollection`` among its ancestors, by class IRI.

    Empty for a schema that does not import the collection module.
    """
    return {
        URIRef(view.get_uri(name, expand=True)): name
        for name in view.all_classes()
        if COLLECTION_MIXIN in view.class_ancestors(name)
    }


def collection_class(
    view: SchemaView, classes: dict[URIRef, str], iri: str, graph: Graph
) -> str | None:
    """The schema name of the most specific collection class ``iri`` is typed with in ``graph``, if any.

    A collection stored as a class and its parent is the class (D-16).
    """
    return most_specific(
        view,
        {
            classes[t]
            for t in graph.objects(URIRef(iri), RDF.type)
            if isinstance(t, URIRef) and t in classes
        },
    )


def member_class_iris(view: SchemaView, member_class: str) -> set[str]:
    """The IRIs of the classes whose aggregates are members of a collection of ``member_class``: it and its descendants."""
    return {view.get_uri(kind, expand=True) for kind in family(view, member_class)}


def accepted_members(
    view: SchemaView, collection_class_name: str, collection: ReferenceCollection
) -> set[str]:
    """The IRIs of the classes whose aggregates ``collection`` may name (PD-2).

    The member class and its descendants, and the collection's own class, exactly, when it nests.
    A nested member must also have the member class of ``collection``; that is checked on its graph.
    """
    accepted = member_class_iris(view, collection.member_class)
    if collection.nests:
        accepted.add(view.get_uri(collection_class_name, expand=True))
    return accepted


def outside_member_class(
    accepted: set[str], members: Sequence[str], heads: Sequence[AggregateHead]
) -> list[str]:
    """The ``members`` that are not stored aggregates of one of the ``accepted`` classes."""
    return members_outside_types(accepted, members, {str(h.head_iri): h.head_types for h in heads})


def members_outside_types(
    accepted: set[str], members: Sequence[str], types: Mapping[str, Collection[str]]
) -> list[str]:
    """The ``members`` that are not in ``types`` (IRI -> classes) or have none of the ``accepted`` classes."""
    return [m for m in members if m not in types or not accepted.intersection(types[m])]


def decode_collection(
    mapper: Mapper, models: GeneratedModels, name: str, iri: str, graph: Graph
) -> ReferenceCollection:
    """The collection of class ``name`` stored at ``iri`` in ``graph``, whose tracking is about ``graph_iri(iri)``."""
    model = models.named(name)
    return cast(ReferenceCollection, mapper.from_graph(model, iri, graph, graph_iri(iri)))


# The members of a collection: those it names, and those that only meet its rule.
Held = tuple[set[str], set[str]]
