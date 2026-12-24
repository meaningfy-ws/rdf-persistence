"""The triples a session stores about a graph: registry entries, load and commit markers, the version
and tracking statements, and the payload a caller's triples become (PD-7, PD-8a)."""

import uuid
from collections.abc import Iterable, Sequence
from datetime import datetime

from rdflib import RDF, BNode, Literal, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.generated.rp_core import (
    CommitMarker,
    PendingLoad,
    RegistryEntry,
    RegistryKind,
)
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import URN_UUID, skolem_iri
from rdf_persistence.schema.services import vocabulary as v


def registry_triples(entry: RegistryEntry) -> list[Triple]:
    """The statements of a registry entry, about the graph it names."""
    graph = URIRef(entry.graph)
    return [
        (graph, v.REGISTRY_GRAPH, graph),
        (graph, v.REGISTRY_KIND, v.REGISTRY_KIND_IRIS[RegistryKind(entry.kind)]),
        (graph, v.REGISTRY_OWNED_BY, URIRef(entry.owned_by)),
    ]


def marker_triples(marker: PendingLoad) -> list[Triple]:
    """The one statement of a load marker, about the graph it names."""
    return [(URIRef(marker.id), v.LOADED_AT, Literal(marker.loaded_at))]


def _tracking_triples(graph: URIRef, version: str, tracking: Tracked) -> list[Triple]:
    stamps = [(v.CREATED, tracking.created), (v.MODIFIED, tracking.modified)]
    people = [(v.CREATOR, [tracking.creator]), (v.CONTRIBUTOR, tracking.contributor)]
    return [
        (graph, v.VERSION, Literal(version)),
        *((graph, p, Literal(at)) for p, at in stamps if at is not None),
        *((graph, p, URIRef(who)) for p, whom in people for who in whom or [] if who is not None),
    ]


def skolemised(graph: URIRef, triples: Iterable[Triple]) -> list[Triple]:
    """The triples with each blank node replaced by a fresh skolem IRI under ``graph`` (PD-8a)."""
    minted: dict[BNode, URIRef] = {}

    def named[T: URIRef | Literal](node: T | BNode) -> T | URIRef:
        if isinstance(node, BNode):
            minted.setdefault(node, skolem_iri(graph))
            return minted[node]
        return node

    return [(named(s), p, named(o)) for s, p, o in triples]


def without_bookkeeping(graph: URIRef, triples: Iterable[Triple]) -> list[Triple]:
    """``triples`` without the statements about ``graph`` that only the session writes."""
    return [t for t in triples if not (t[0] == graph and t[1] in v.BOOKKEEPING_PREDICATES)]


def payload_triples(
    graph: URIRef, version: str, tracking: Tracked, triples: Iterable[Triple]
) -> list[Triple]:
    """The caller's triples plus the version and tracking statements about ``graph`` (PD-7).

    Bookkeeping statements the caller sent about the graph IRI are dropped: only the session
    writes them, so a graph read from the store can be written back as it is. Blank nodes become
    skolem IRIs, since the replace update inserts its template once per matched row and would
    copy each blank node (PD-8a).
    """
    kept = without_bookkeeping(graph, triples)
    return [*skolemised(graph, kept), *_tracking_triples(graph, version, tracking)]


def tracking_of(rows: Sequence[ResultRow]) -> Tracked:
    """The tracking the rows of ``READ_STORED`` state: the first creation time and creator, every contributor."""
    created = next((Literal(r.created).toPython() for r in rows if r.created is not None), None)
    creator = next((str(r.creator) for r in rows if r.creator is not None), None)
    contributors = sorted({str(r.contributor) for r in rows if r.contributor is not None})
    return Tracked(created=created, creator=creator, contributor=contributors)


def new_marker(at: datetime) -> CommitMarker:
    """The marker of one transaction: a fresh IRI, so no two transactions share one (PD-1)."""
    return CommitMarker(id=f"{URN_UUID}{uuid.uuid4()}", started_at=at)


def commit_marker_triples(marker: CommitMarker) -> list[Triple]:
    """The statements of a commit marker: its type and when its transaction started."""
    subject = URIRef(marker.id)
    return [
        (subject, RDF.type, v.COMMIT_MARKER),
        (subject, v.STARTED_AT, Literal(marker.started_at)),
    ]
