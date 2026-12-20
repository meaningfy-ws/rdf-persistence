"""The activities of one kind that used an aggregate, read from the provenance graph (PD-15, D-3).

One read for every kind of activity that is about an aggregate (a ``Transition``, an ``Assignment``):
the caller checks who may read the aggregate and that it is stored; this module finds, decodes,
narrows and orders the activities.
"""

from typing import Any, Protocol

from rdflib import RDF, Graph, URIRef

from rdf_persistence.collaboration.domain.generated.rp_workflow import Assignment
from rdf_persistence.collaboration.services.comment_visibility import moment_of
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import new_activity_id
from rdf_persistence.schema.services import vocabulary as v


async def activities_about[A: Activity](
    session: Session, mapper: Mapper, activity_class: type[A], type_iri: URIRef, iri: str
) -> list[A]:
    """The activities of class ``activity_class`` (typed ``type_iri``) that used ``iri``, oldest
    first, ties by IRI, each narrowed to the generations and invalidations of ``iri``.

    No access is checked: the caller has done it.

    Raises:
        DatabaseGone: The tenant database does not exist.
    """
    found = await session.activities(type_iri, v.USED, URIRef(iri), entity=URIRef(iri))
    decoded = [
        _decode(mapper, activity_class, type_iri, root, graph) for root, graph in found.items()
    ]
    return sorted(
        (_about(r, iri) for r in decoded if r is not None),
        key=lambda r: (moment_of(r.started_at_time), r.id),
    )


def _decode[A: Activity](
    mapper: Mapper, activity_class: type[A], type_iri: URIRef, iri: str, graph: Graph
) -> A | None:
    """The activity at ``iri``, or None for a root that is not one (not typed so, or one the class refuses)."""
    if (URIRef(iri), RDF.type, type_iri) not in graph:
        return None
    try:
        return mapper.from_graph(activity_class, iri, graph, None)
    except (ValueError, StoredDataInvalid):  # pydantic's refusal of the triples, or the mapper's
        return None


def _about[A: Activity](move: A, iri: str) -> A:
    """``move`` with only the generations and invalidations of the entity ``iri``: what else the
    commit changed is no business of a reader of ``iri`` (D-6 b)."""
    return move.replaced(
        generations=_of(move.generations, iri), invalidations=_of(move.invalidations, iri)
    )


def activity_record[A: Activity](activity_class: type[A], command: A | None, **slots: Any) -> A:
    """The activity to store: ``command`` with the computed ``slots`` over any it carries, or a new
    ``activity_class`` with them when there is none (D-3)."""
    if command is None:
        return activity_class(id=new_activity_id(), **slots)
    return command.replaced(**slots)


def assignment_record(
    iri: str, command: Assignment | None, added: set[str], removed: set[str]
) -> Assignment:
    """The ``Assignment`` of a change of the assignees of ``iri``: the principals added and released."""
    return activity_record(
        Assignment,
        command,
        used_resource=iri,
        assigned_principals=sorted(added) or None,
        released_principals=sorted(removed) or None,
    )


class _OfAnEntity(Protocol):
    entity: str


def _of[P: _OfAnEntity](parts: list[P] | None, iri: str) -> list[P] | None:
    """The ``parts`` about the entity ``iri``, or None when there is none."""
    return [p for p in parts or [] if p.entity == iri] or None
