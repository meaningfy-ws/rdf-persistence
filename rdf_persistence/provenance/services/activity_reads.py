"""The activities of one kind that used an aggregate, read from the graphs of records (PD-15, D-3).

One read for every kind of activity that is about an aggregate (a ``Transition``, an ``Assignment``):
the caller checks who may read the aggregate and that it is stored; this module finds, decodes,
narrows and orders the activities. It names the mapper and the session by what it asks of them, so
it stays below the persistence theme (split-the-themes D-8).
"""

import math
from datetime import UTC, datetime
from typing import Any, Protocol

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_ids import new_activity
from rdf_persistence.provenance.services.provenance import ClassFinder, activity_class_of
from rdf_persistence.schema.services import vocabulary as v


class GraphDecoder(Protocol):
    """What reads a model from triples: ``Mapper``."""

    def from_graph[M: BaseModel](
        self, cls: type[M], iri: str, graph: Graph, graph_iri: URIRef | None
    ) -> M: ...


class ActivitySource(Protocol):
    """What finds the stored activities of a kind that used a thing: ``Session.outbox``."""

    async def activities(
        self, type_iri: URIRef, predicate: URIRef, obj: URIRef, *, entity: URIRef | None = None
    ) -> dict[str, Graph]: ...


def moment_of(when: datetime | None) -> float:
    """A time as a number to sort by: one without a zone is read as UTC, none comes first."""
    return when.replace(tzinfo=when.tzinfo or UTC).timestamp() if when else -math.inf


async def activities_about[A: Activity](
    outbox: ActivitySource,
    mapper: GraphDecoder,
    activity_class: type[A],
    type_iri: URIRef,
    iri: str,
) -> list[A]:
    """The activities of class ``activity_class`` (typed ``type_iri``) that used ``iri``, oldest
    first, ties by IRI, each narrowed to the generations and invalidations of ``iri``.

    No access is checked: the caller has done it.

    Raises:
        DatabaseGone: The tenant database does not exist.
    """
    found = await outbox.activities(type_iri, v.USED, URIRef(iri), entity=URIRef(iri))
    decoded = [
        _decode(mapper, activity_class, type_iri, root, graph) for root, graph in found.items()
    ]
    return sorted(
        (about(r, iri) for r in decoded if r is not None),
        key=lambda r: (moment_of(r.started_at_time), r.id),
    )


def _decode[A: Activity](
    mapper: GraphDecoder, activity_class: type[A], type_iri: URIRef, iri: str, graph: Graph
) -> A | None:
    """The activity at ``iri``, or None for a root that is not one (not typed so, or one the class refuses)."""
    if (URIRef(iri), RDF.type, type_iri) not in graph:
        return None
    try:
        return mapper.from_graph(activity_class, iri, graph, None)
    except (ValueError, StoredDataInvalid):  # pydantic's refusal of the triples, or the mapper's
        return None


def about[A: Activity](move: A, iri: str) -> A:
    """``move`` with only the generations and invalidations of the entity ``iri``: what else the
    commit changed is no business of a reader of ``iri`` (D-6 b)."""
    return move.replaced(
        generations=_of(move.generations, iri), invalidations=_of(move.invalidations, iri)
    )


def activity_record[A: Activity](activity_class: type[A], command: A | None, **slots: Any) -> A:
    """The activity to store: ``command`` with the computed ``slots`` over any it carries, or a new
    ``activity_class`` with them when there is none (D-3)."""
    if command is None:
        return new_activity(activity_class, **slots)
    return command.replaced(**slots)


class _OfAnEntity(Protocol):
    entity: str


def _of[P: _OfAnEntity](parts: list[P] | None, iri: str) -> list[P] | None:
    """The ``parts`` about the entity ``iri``, or None when there is none."""
    return [p for p in parts or [] if p.entity == iri] or None


def decode_activity(
    view: SchemaView, models: ClassFinder, mapper: GraphDecoder, iri: str, graph: Graph
) -> Activity:
    """The activity at ``iri`` in ``graph``, in the most specific class among its types.

    Raises:
        LookupError: No class of the schema is one of its types.
        ValueError: The class refuses the triples.
        StoredDataInvalid: The mapper refuses a stored term: an IRI or a language-tagged literal in
            a slot that holds none (PD-14, #656).
    """
    cls = activity_class_of(view, models, graph.objects(URIRef(iri), RDF.type))
    return mapper.from_graph(cls, iri, graph, None)
