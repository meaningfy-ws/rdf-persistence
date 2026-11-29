"""The session: guarded, tracked commits of whole graphs to one tenant database (PD-5, PD-7, PD-8).

The graph level (PD-7a) works on an aggregate's root IRI and its triples. An aggregate lives in
the one graph ``graph_iri(root)``; the tenant's root object lives in the tenant's meta graph, which
has no registry entry, while the graphs loaded for the root are registered like any aggregate's.
Every commit writes a fresh version token and is confirmed by an ``ASK`` for it. Several commits
can be made in one ``Transaction`` (``Session.transaction()``): one update request, all or nothing,
and ``request_text`` builds that request from the guards and operations of its changes (PD-2, PD-5).
A session opened with ``keys`` (unique keys across aggregates, see ``services.unique_keys``) adds one
guard per key a change claims, so the check and the write are one request; a clash is a ``KeyConflict``.
"""

import logging
import uuid
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
    Mapping,
    MutableMapping,
    Sequence,
)
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum
from types import MappingProxyType
from typing import Protocol, cast

from pydantic import BaseModel
from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.exceptions import (
    CommitTooLarge,
    Conflict,
    Forbidden,
    InUse,
    InvalidIri,
    NotFound,
)
from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    CommitMarker,
    DependenceLink,
    KeyDuplicate,
    PendingLoad,
    Principal,
    RegistryEntry,
    RegistryKind,
)
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    Triple,
    count,
    fill,
    fill_terms,
    fragment,
    join,
    match_patterns,
    term,
    term_list,
    triples_block,
)
from rdf_persistence.core.services.generated.rp_core_services import LogContext
from rdf_persistence.core.services.telemetry import log_extra, traced
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.domain.layout import graph_iri, skolem_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.dependence import (
    discovered,
    discovery_query,
    link_of,
    no_late_part_ask,
    no_late_part_guard,
    pointer_of,
    whole_ask,
    whole_guard,
)
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    Condition,
    Contains,
    Filter,
    ListPlan,
    ListRequest,
)
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.listing import (
    PAGE,
    Listings,
    condition_patterns,
    items_of,
    listing_query,
    total_of,
)
from rdf_persistence.persistence.services.loading import parse_graph
from rdf_persistence.persistence.services.referrers import (
    READ_REFERRERS,
    Dependents,
    Readable,
    RemovalRefusal,
    dependent_targets,
    pair_values,
    referrer_guards,
    referrer_links,
    referrers_pattern,
    row_key,
    row_of,
)
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.persistence.services.unique_keys import (
    KeyClaim,
    claims_of,
    diagnosis,
    duplicates,
    duplicates_query,
    guard,
    held,
    key_conflict,
    same_value,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import (
    Change,
    Served,
    activity_triples,
    class_in,
    completed,
    first_class,
    is_activity_id,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.generated.templates.rp_schema_templates import OwnerTerms

log = logging.getLogger(__name__)

Clock = Callable[[], datetime]
# What a session hands every commit's completed activity to, after the commit (PD-10).
OnCommit = Callable[[Activity, "Session"], Awaitable[None]]
# What a read of an aggregate answers: its triples with the bookkeeping, the graph that holds them
# (where the tracking statements are made, PD-7) and its version token.
Stored = tuple[Graph, URIRef, str]

READ_STORED = """
SELECT ?version ?created ?creator ?contributor ?type WHERE {
  GRAPH $graph {
    $graph $p_version ?version .
    OPTIONAL { $graph $p_created ?created }
    OPTIONAL { $graph $p_creator ?creator }
    OPTIONAL { $graph $p_contributor ?contributor }
    OPTIONAL { $root a ?type }
  }
}
"""
READ_GRAPH = "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $graph { ?s ?p ?o } }"
READ_ROOT_VALUES = "SELECT ?p ?o WHERE { GRAPH $graph { $iri ?p ?o FILTER (?p IN ($predicates)) } }"
READ_NAMED_KEYS = (
    "SELECT DISTINCT ?key WHERE { GRAPH ?g { ?s $p_file_key ?key } FILTER (?key IN ($keys)) }"
)
# The marker of a load (PD-2): when the graph was put, so a sweep can tell it from work in flight.
MARK_LOAD = "INSERT DATA { GRAPH $registry { $marker } }"
# Does any aggregate other than $root own one of the loaded graphs $graphs (PD-7)?
OWNED_ELSEWHERE = """
ASK { GRAPH $registry { ?g $p_owned_by ?owner ; $p_kind $loaded . FILTER (?g IN ($graphs) && ?owner != $root) } }
"""
READ_LOADED = "SELECT ?lg WHERE { GRAPH $registry { ?lg $p_owned_by $root ; $p_kind $loaded } }"
# A transaction is one update request of several operations, so a store applies them as one
# transaction (PD-2). Its first operation inserts a marker if every guard holds; every later
# operation matches only while the marker is there; the last one drops it. An operation that
# repeated its own guard could not work across roots: an add's own insert turns its guard false.
# The guards of a replace and a remove are the version it was read at; of an add, that no triple is
# there. Variables of an add's guard carry its number so the guards never join.
START = "INSERT { GRAPH $registry { $marker_triples } } WHERE { $guards }"
RELEASE = "DELETE { GRAPH $registry { $marker ?p ?o } } WHERE { GRAPH $registry { $marker ?p ?o } }"
_AT_VERSION = "GRAPH $graph { $graph $p_version $old }"
_ABSENT = "FILTER NOT EXISTS { GRAPH $graph { ?s$n ?p$n ?o$n } }"
_MARKED = "GRAPH $registry { $marker a $commit_marker }"
# The commit's activity (message-bus PD-6, PD-8, D-5 a): one more marked operation of the request,
# the guard that no statement is made of its IRI yet, what confirms it is stored, and the question
# about an IRI that is taken.
_RECORD = (
    "INSERT { GRAPH $provenance { $triples $id $pending_since ?now } } "
    "WHERE { $marked BIND (NOW() AS ?now) }"
)
_ID_FREE = "FILTER NOT EXISTS { GRAPH $provenance { $id ?taken_p ?taken_o } }"
_RECORDED = "GRAPH $provenance { $id a $activity_class }"
# no stored aggregate graph outside ``$written`` holds a root of ``$cls`` stating ``$statements``;
# the variables end in ``$n``, the guard's index, so two guards of one request do not join (PD-12)
_NO_HOLDER = """
FILTER NOT EXISTS {
  GRAPH ?g$n { ?holder$n a $cls . $statements }
  GRAPH $registry { ?g$n $p_kind $aggregate ; $p_owned_by ?holder$n }
  FILTER (?g$n NOT IN ($written))
}
"""
ID_TAKEN = "ASK { GRAPH $provenance { $id ?p ?o } }"
_LOADED_ENTRY = "GRAPH $registry { ?lg $p_owned_by $root ; $p_kind $loaded }"
_DROP_LOADED = """
DELETE {{ GRAPH ?lg {{ ?ls ?lp ?lo }} }}
WHERE {{ {marked} {entry} {unless} GRAPH ?lg {{ ?ls ?lp ?lo }} }}
"""
_DROP_ENTRIES = (
    f"DELETE {{ GRAPH $registry {{ ?e ?ep ?eo }} }} "
    f"WHERE {{ {_MARKED} GRAPH $registry {{ ?e $p_owned_by $root ; ?ep ?eo }} }}"
)
_DROP_GRAPH = (
    f"DELETE {{ GRAPH $graph {{ ?s ?p ?o }} }} WHERE {{ {_MARKED} GRAPH $graph {{ ?s ?p ?o }} }}"
)
# The old version triple stays until the last operation, as it did when each operation was guarded.
_DROP_GRAPH_BUT_VERSION = (
    "DELETE { GRAPH $graph { ?s ?p ?o } } "
    f"WHERE {{ {_MARKED} GRAPH $graph {{ ?s ?p ?o }} FILTER (!(?s = $graph && ?p = $p_version)) }}"
)
_WRITE_NEW = (
    f"INSERT {{ GRAPH $graph {{ $triples }} GRAPH $registry {{ $entries }} }} WHERE {{ {_MARKED} }}"
)
_DROP_OLD_VERSION = f"DELETE {{ GRAPH $graph {{ $graph $p_version $old }} }} WHERE {{ {_MARKED} }}"
_DROP_UNLISTED = _DROP_LOADED.format(
    marked=_MARKED, entry=_LOADED_ENTRY, unless="FILTER (?lg NOT IN ($kept))"
)
_DROP_ALL_LOADED = _DROP_LOADED.format(marked=_MARKED, entry=_LOADED_ENTRY, unless="")
REPLACE = ";\n".join(
    (_DROP_UNLISTED, _DROP_ENTRIES, _DROP_GRAPH_BUT_VERSION, _WRITE_NEW, _DROP_OLD_VERSION)
)
# Also empties the loaded graphs the root owns: they are part of the aggregate.
REMOVE = ";\n".join((_DROP_ALL_LOADED, _DROP_ENTRIES, _DROP_GRAPH))
# The records that depend on the removed root (a comment's target, PD-15): the graph and the registry
# entry of each registered aggregate whose root has one of the types $pairs with that link to $root.
# One operation whatever their number, and no version guard of theirs: they are never edited. It
# starts from the link to $root, so a tenant with no comment costs next to nothing (PD-30 item 6).
_DROP_DEPENDENTS = f"""
DELETE {{ GRAPH ?d {{ ?s ?p ?o }} GRAPH $registry {{ ?d ?ep ?eo }} }}
WHERE {{ {_MARKED}
  VALUES (?type ?link) {{ $pairs }}
  GRAPH ?d {{ ?c ?link $root ; a ?type }}
  GRAPH $registry {{ ?d $p_kind $aggregate ; $p_owned_by ?c }}
  {{ GRAPH ?d {{ ?s ?p ?o }} }} UNION {{ GRAPH $registry {{ ?d ?ep ?eo }} }} }}
"""
# What the transaction wrote, in one ASK (PD-3), and which graph holds what, for the diagnosis (PD-4).
CONFIRM = "ASK { $patterns }"
_HOLDS_TOKEN = "GRAPH $graph { $graph $p_version $new }"
# The registered aggregates among $members: each one's types and version (PD-6).
READ_HEADS = """
SELECT ?m ?type ?version WHERE {
  VALUES ?m { $members }
  GRAPH $registry { ?g $p_kind $aggregate ; $p_owned_by ?m }
  GRAPH ?g { ?m a ?type . ?g $p_version ?version }
}
"""
# The whole graph of every registered aggregate whose root has $predicate (with the object $object,
# or any), one row per triple and root (PD-28). The predicate pattern comes first, so the store
# starts from the triples that hold it and not from every aggregate.
READ_GRAPHS_WITH = """
SELECT DISTINCT ?root ?s ?p ?o WHERE {
  GRAPH ?g { ?root $predicate $object }
  GRAPH $registry { ?g $p_kind $aggregate ; $p_owned_by ?root }
  GRAPH ?g { ?s ?p ?o }
}
"""
# Every activity of the provenance graph typed $type that has the statement ($predicate $object): its own
# statements and those of its generations and invalidations, one row per triple and activity (PD-11).
# The selective statement ($predicate $object) comes first, then the type, so the store starts from the
# few activities that hold the statement; the parts are read through $generation and $invalidation.
# $of_entity is empty, or requires a generation of one entity (D-6 b).
READ_ACTIVITIES = """
SELECT DISTINCT ?activity ?s ?p ?o WHERE {
  GRAPH $provenance {
    ?activity $predicate $object ; a $type .
    $of_entity
    { ?activity ?p ?o . BIND (?activity AS ?s) }
    UNION { VALUES ?link { $generation $invalidation } ?activity ?link ?s . ?s ?p ?o }
    FILTER (?p NOT IN ($plumbing))
  }
}
"""
# Every activity with a pending mark, of any type: its own statements, its parts' and the mark's value.
READ_PENDING = """
SELECT DISTINCT ?activity ?since ?s ?p ?o WHERE {
  GRAPH $provenance {
    ?activity $pending_since ?since .
    { ?activity ?p ?o . BIND (?activity AS ?s) }
    UNION { VALUES ?link { $generation $invalidation } ?activity ?link ?s . ?s ?p ?o }
    FILTER (?p NOT IN ($plumbing))
  }
}
"""
# When the activity $id was relayed.
READ_RELAYED_AT = "SELECT ?at WHERE { GRAPH $provenance { $id $relayed_at ?at } }"
# Every activity relayed at or after $since (a mark that is no timestamp does not compare, so it drops
# out), except $id: its own statements, its parts' and the mark's value, as READ_PENDING (PD-12).
READ_RELAYED = """
SELECT DISTINCT ?activity ?at ?s ?p ?o WHERE {
  GRAPH $provenance {
    ?activity $relayed_at ?at .
    FILTER (?at >= $since && ?activity != $id)
    { ?activity ?p ?o . BIND (?activity AS ?s) }
    UNION { VALUES ?link { $generation $invalidation } ?activity ?link ?s . ?s ?p ?o }
    FILTER (?p NOT IN ($plumbing))
  }
}
"""
# Replace the pending mark of $id by $mark at the store's clock; nothing happens when it is not pending.
MARK_ACTIVITY = (
    "DELETE { GRAPH $provenance { $id $pending_since ?since } } "
    "INSERT { GRAPH $provenance { $id $mark ?now } } "
    "WHERE { GRAPH $provenance { $id $pending_since ?since } BIND (NOW() AS ?now) }"
)
_OF_ENTITY = "?activity $generation ?of_part . ?of_part $p_entity $entity ."
# Is $iri an aggregate of class $type whose graph holds every statement of $patterns (PD-7)?
MATCHES = "ASK { GRAPH $graph { ?root a $type . $patterns FILTER (?root = $iri) } }"
# The same as a guard of a transaction: its variables carry $n, the guard's index in the transaction,
# so the guards never join.
_PRESENT = "GRAPH $graph { $graph $p_version ?held$n }"
_MATCH_GUARD = "GRAPH $graph { ?root$n a $type . $patterns FILTER (?root$n = $iri) }"
READ_VERSIONS = (
    "SELECT ?g ?version WHERE { VALUES ?g { $graphs } "
    "OPTIONAL { GRAPH ?g { ?g $p_version ?version } } }"
)


def _mark_key(mark: object, iri: str) -> tuple[int, datetime, str]:
    """Total sort key of a pending mark: a zoned time by its value, any other mark (a string, a
    naive time) after every valid one, so one bad mark never stalls the relay of a database."""
    if isinstance(mark, datetime) and mark.tzinfo is not None:
        return (0, mark, iri)
    return (1, datetime.min.replace(tzinfo=UTC), iri)


def utc_now() -> datetime:
    return datetime.now(UTC)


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


def _skolemised(graph: URIRef, triples: Iterable[Triple]) -> list[Triple]:
    """The triples with each blank node replaced by a fresh skolem IRI under ``graph`` (PD-8a)."""
    minted: dict[BNode, URIRef] = {}

    def named(node):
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
    return [*_skolemised(graph, kept), *_tracking_triples(graph, version, tracking)]


def _tracking_of(rows: Sequence[ResultRow]) -> Tracked:
    """The tracking the rows of ``READ_STORED`` state: the first creation time and creator, every contributor."""
    created = next((Literal(r.created).toPython() for r in rows if r.created is not None), None)
    creator = next((str(r.creator) for r in rows if r.creator is not None), None)
    contributors = sorted({str(r.contributor) for r in rows if r.contributor is not None})
    return Tracked(created=created, creator=creator, contributor=contributors)


def _entries_block(entries: Iterable[RegistryEntry]):
    return triples_block(t for entry in entries for t in registry_triples(entry))


def new_marker(at: datetime) -> CommitMarker:
    """The marker of one transaction: a fresh IRI, so no two transactions share one (PD-1)."""
    return CommitMarker(id=f"urn:uuid:{uuid.uuid4()}", started_at=at)


def commit_marker_triples(marker: CommitMarker) -> list[Triple]:
    """The statements of a commit marker: its type and when its transaction started."""
    subject = URIRef(marker.id)
    return [
        (subject, RDF.type, v.COMMIT_MARKER),
        (subject, v.STARTED_AT, Literal(marker.started_at)),
    ]


def request_text(
    registry: URIRef,
    marker: CommitMarker,
    guards: Iterable[SparqlTerm],
    operations: Iterable[str],
) -> str:
    """One update request: the guard operation, the marked ``operations``, the release (PD-2)."""
    start = fill(
        START,
        registry=term(registry),
        marker_triples=triples_block(commit_marker_triples(marker)),
        guards=join(guards),
    )
    release = fill(RELEASE, registry=term(registry), marker=term(URIRef(marker.id)))
    return ";\n".join([start, *operations, release])


def _fill_marked(
    template: str,
    graph: URIRef,
    registry: URIRef,
    marker: URIRef,
    owner: OwnerTerms | None = None,
    **more: SparqlTerm,
) -> str:
    """``template`` with the terms every marked operation shares, the ``owner`` terms when it drops
    what a root owns, and ``more``: the terms of this operation alone."""
    if owner is None:
        return fill(
            template,
            graph=term(graph),
            registry=term(registry),
            marker=term(marker),
            commit_marker=term(v.COMMIT_MARKER),
            **more,
        )
    return fill_terms(
        template,
        owner,
        graph=term(graph),
        registry=term(registry),
        marker=term(marker),
        commit_marker=term(v.COMMIT_MARKER),
        **more,
    )


def add_parts(
    graph: URIRef,
    registry: URIRef,
    marker: URIRef,
    number: int,
    triples: Iterable[Triple],
    entries: Iterable[RegistryEntry],
) -> tuple[SparqlTerm, str]:
    """The guard (nothing is in ``graph``) and the marked operation that stores a new graph."""
    guard = _absent(graph, number)
    operations = _fill_marked(
        _WRITE_NEW,
        graph,
        registry,
        marker,
        triples=triples_block(triples),
        entries=_entries_block(entries),
    )
    return guard, operations


def _absent(graph: URIRef, number: int) -> SparqlTerm:
    """The pattern that holds while ``graph`` has no triple; ``number`` suffixes its variables, so
    the patterns of several changes never join."""
    return fragment(_ABSENT, graph=term(graph), n=count(number))


def _at_version(graph: URIRef, version: str) -> SparqlTerm:
    return fragment(
        _AT_VERSION, graph=term(graph), p_version=term(v.VERSION), old=term(Literal(version))
    )


def replace_parts(
    graph: URIRef,
    registry: URIRef,
    root: URIRef,
    marker: URIRef,
    old_version: str,
    triples: Iterable[Triple],
    entries: Iterable[RegistryEntry],
) -> tuple[SparqlTerm, str]:
    """The guard (``graph`` is at ``old_version``) and the marked operations that replace a graph,
    its root's registry entries and the loaded graphs not kept."""
    entries = list(entries)
    kept = [URIRef(e.graph) for e in entries if e.kind == RegistryKind.LOADED_GRAPH]
    operations = _fill_marked(
        REPLACE,
        graph,
        registry,
        marker,
        v.owner_terms(root),
        p_version=term(v.VERSION),
        old=term(Literal(old_version)),
        kept=term_list(kept),
        triples=triples_block(triples),
        entries=_entries_block(entries),
    )
    return _at_version(graph, old_version), operations


def remove_parts(
    graph: URIRef,
    registry: URIRef,
    root: URIRef,
    marker: URIRef,
    old_version: str,
    dependents: Dependents = (),
) -> tuple[SparqlTerm, str]:
    """The guard (``graph`` is at ``old_version``) and the marked operations that delete a graph and
    every registry entry the root owns, and the ``dependents`` that point at the root (none, none)."""
    operations = _fill_marked(REMOVE, graph, registry, marker, v.owner_terms(root))
    if dependents:
        operations += ";\n" + fill_terms(
            _DROP_DEPENDENTS,
            v.registry_terms(registry),
            marker=term(marker),
            commit_marker=term(v.COMMIT_MARKER),
            root=term(root),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            pairs=pair_values(dependents),
        )
    return _at_version(graph, old_version), operations


Node = (
    URIRef | Literal
)  # a statement of an absence guard names an IRI or a literal, never a blank node


def _no_absence_guard(class_iri: str, statements: Sequence[tuple[URIRef, Node]]) -> None:
    """The absence guard of a context built by hand: it guards nothing (PD-12)."""


@dataclass(frozen=True)
class GuardContext:
    """What a write guard may use of the transaction collecting the change.

    ``collected`` holds the triples of the adds and replaces collected before this change, by root
    IRI (a remove adds nothing). ``rely_on(iri, version)`` makes the commit fail, naming ``iri``, if
    the graph of ``iri`` no longer has ``version`` when the request starts. ``removed`` holds the roots
    the transaction has collected as removals so far. ``read_cache`` holds the models a reader has
    handed over in this transaction, by root IRI; the transaction drops an entry when it collects a
    change of that root. ``rely_on_absent(class IRI, statements)`` makes the commit fail, naming no
    root, if when the request starts a graph the transaction does not write holds a root of that
    class stating every ``(predicate, object)`` of ``statements``.
    """

    collected: Mapping[str, tuple[Triple, ...]]  # root IRI -> triples collected before this change
    rely_on: Callable[[str, str], None]  # (root IRI, version read) -> None
    removed: frozenset[str] = frozenset()  # root IRIs removed earlier in the transaction
    read_cache: MutableMapping[str, BaseModel] = field(
        default_factory=dict
    )  # root IRI -> model read
    # (class IRI, statements) -> None; last, with a default, so a context built by hand still works
    rely_on_absent: Callable[[str, Sequence[tuple[URIRef, Node]]], None] = _no_absence_guard


class WriteGuard(Protocol):
    """What a transaction asks before it collects an add or a replace (PD-6): the triples to write.

    ``stored`` is ``None`` for an add, the stored tracking for a replace. ``allowed_state`` is the one
    state the transaction allows this root to take (PD-19), or ``None``; ``allowed_assignees`` is the
    exact set of assignees it allows this root to hold (workflow-assignees D-2), or ``None``. ``context`` is what the
    transaction offers the guard. It raises to refuse.
    """

    async def prepare(
        self,
        session: "Session",
        iri: str,
        triples: list[Triple],
        stored: Tracked | None,
        allowed_state: str | None,
        *,
        allowed_assignees: frozenset[str] | None = None,
        context: GuardContext,
    ) -> list[Triple]: ...

    async def prepare_remove(
        self, session: "Session", iri: str, if_version: str, *, context: GuardContext
    ) -> None:
        """Called before a transaction collects the removal of the root ``iri`` (aggregate-guards D-5).

        It raises to refuse, and collects nothing. ``if_version`` is the version the caller read: a
        refusal for a stale one is the version conflict, not the guard's.
        """
        ...


class Session:
    """Reads and commits whole graphs of one tenant database on behalf of one principal."""

    def __init__(
        self,
        store: Store,
        *,
        database: str,
        tenant_iri: str,
        principal: Principal,
        clock: Clock,
        iris: Iris = DEFAULT_IRIS,
        listings: Listings | None = None,
        keys: Sequence[AggregateKey] = (),
        guards: WriteGuard | None = None,
        dependents: Dependents = (),
        refused_types: frozenset[URIRef] = frozenset(),
        allowed_types: frozenset[URIRef] | None = None,
        record_activities: bool = True,
        on_commit: OnCommit | None = None,
        removals: RemovalRefusal | None = None,
        may_read: Callable[[str], bool] | None = None,
        dependence: Sequence[DependenceLink] = (),
        limits: LimitSettings | None = None,
    ) -> None:
        """``dependence`` are the schema's links of dependence and ``limits`` the central limits, whose
        ``max_roots`` bounds the roots of one commit, cascades included (dependent-aggregates PD-2,
        PD-6, D-9); both are kept here. Without ``limits`` a fresh ``LimitSettings`` gives the
        default, so a cascade is always bounded (A-8)."""
        self._dependence = tuple(dependence)
        self._max_roots = (limits or LimitSettings()).max_roots
        self._may_read = may_read  # kept for the reader; the session checks nothing with it (PD-4)
        self._removals = removals  # none: no removal is refused for being referenced (PD-7)
        self._record_activities = record_activities  # one activity per commit (message-bus PD-9)
        self._on_commit = on_commit  # awaited with the completed activity after a commit (PD-10)
        self._provenance = iris.provenance(tenant_iri)
        self._dependents = tuple(dependents)  # (class, link) pairs a remove also drops (PD-15)
        self._keys = tuple(keys)
        self._write_guards = guards
        self._refused_types = refused_types
        self._allowed_types = allowed_types
        self._listings = listings
        self._iris = iris
        self._store = store
        self._database = database
        self._tenant = str(tenant_iri)  # a URIRef never equals a str (PD-12)
        self._principal = principal
        self._clock = clock
        self._registry = iris.registry(tenant_iri)

    @property
    def principal(self) -> Principal:
        """The principal this session writes for."""
        return self._principal

    @property
    def dependence(self) -> tuple[DependenceLink, ...]:
        """The links of dependence of the schema this session was opened with (none: no part depends)."""
        return self._dependence

    @property
    def max_roots(self) -> int:
        """The most roots one commit may hold, cascades included."""
        return self._max_roots

    @property
    def may_read(self) -> Callable[[str], bool] | None:
        """Whether the principal may read an aggregate IRI, as the caller gave it; ``None`` if none was given."""
        return self._may_read

    def now(self) -> datetime:
        """The time by this session's clock, the one its writes are stamped with."""
        return self._clock()

    def _graph(self, iri: str) -> URIRef:
        """The graph of the aggregate ``iri``, or the meta graph for the tenant root."""
        if not self._iris.is_aggregate(self._tenant, iri):
            raise InvalidIri(f"{iri!r} is not an aggregate IRI of the tenant {self._tenant!r}")
        if str(iri) == self._tenant:
            return self._iris.meta(self._tenant)
        return graph_iri(iri)

    def _refuse_foreign(self, iri: str, triples: Iterable[Triple]) -> list[Triple]:
        """``triples`` as a list, once the root's classes pass the session's type sets (PD-6)."""
        kept = list(triples)
        types = {t[2] for t in kept if t[0] == URIRef(iri) and t[1] == RDF.type}
        if self._allowed_types is None:
            if types & self._refused_types:
                raise InvalidIri(
                    f"{iri!r} is an application aggregate and does not belong in a tenant database"
                )
        elif not types & self._allowed_types or types & self._refused_types:
            raise InvalidIri(
                f"{iri!r} is not an application aggregate"
            )  # D-6 c: no other root class
        return kept

    def _entries(
        self, iri: str, graph: URIRef, loaded_graphs: Sequence[URIRef]
    ) -> list[RegistryEntry]:
        loaded = [
            RegistryEntry(graph=str(g), kind=RegistryKind.LOADED_GRAPH, owned_by=iri)
            for g in loaded_graphs
        ]
        if str(iri) == self._tenant:  # as in _graph: the root's graph is meta, never listed (DEC-2)
            return loaded
        return [RegistryEntry(graph=str(graph), kind=RegistryKind.AGGREGATE, owned_by=iri), *loaded]

    async def _check_commit(self, iri: str, loaded_graphs: Sequence[URIRef]) -> None:
        """Refuse what could alias another graph: an IRI the policy does not mint for an aggregate, a
        loaded graph it does not mint for this aggregate, or one another aggregate owns (PD-7)."""
        outside = [
            str(g)
            for g in loaded_graphs
            if not self._iris.is_loaded_graph(self._tenant, str(g), root=iri)
        ]
        if outside:
            raise InvalidIri(f"not loaded graphs the policy mints for {iri!r}: {outside}")
        if loaded_graphs and await self._ask(
            OWNED_ELSEWHERE,
            registry=term(self._registry),
            p_owned_by=term(v.REGISTRY_OWNED_BY),
            p_kind=term(v.REGISTRY_KIND),
            loaded=term(v.REGISTRY_KIND_IRIS[RegistryKind.LOADED_GRAPH]),
            root=term(URIRef(iri)),
            graphs=term_list(loaded_graphs),
        ):
            raise InvalidIri(
                f"a loaded graph in {list(map(str, loaded_graphs))} is owned by another aggregate"
            )

    async def _registered_loaded(self, iri: str) -> list[URIRef]:
        """The loaded graphs the aggregate ``iri`` has registered."""
        text = fill(
            READ_LOADED,
            registry=term(self._registry),
            p_owned_by=term(v.REGISTRY_OWNED_BY),
            p_kind=term(v.REGISTRY_KIND),
            loaded=term(v.REGISTRY_KIND_IRIS[RegistryKind.LOADED_GRAPH]),
            root=term(URIRef(iri)),
        )
        rows = [
            r for r in await self._store.query(self._database, text) if isinstance(r, ResultRow)
        ]
        return sorted(URIRef(r.lg) for r in rows)

    async def _ask(self, template: str, **terms) -> bool:
        return await self._asked(fill(template, **terms))

    async def _asked(self, text: str) -> bool:
        """The answer of the filled ``ASK`` query ``text``."""
        result = await self._store.query(self._database, text)
        return bool(result.askAnswer)

    async def _stored(self, graph: URIRef, root: str) -> tuple[str, Tracked, str | None]:
        """The version and tracking stored for ``graph``, and the class IRI of its ``root`` (the first
        in sorted order, none if it has no type); raises NotFound if it holds none."""
        text = fill(
            READ_STORED,
            graph=term(graph),
            root=term(URIRef(root)),
            p_version=term(v.VERSION),
            p_created=term(v.CREATED),
            p_creator=term(v.CREATOR),
            p_contributor=term(v.CONTRIBUTOR),
        )
        rows = [
            r for r in await self._store.query(self._database, text) if isinstance(r, ResultRow)
        ]
        if not rows:
            raise NotFound(f"no graph {graph}")
        return (
            str(rows[0].version),
            _tracking_of(rows),
            first_class(r.type for r in rows if r.type is not None),
        )

    async def get_graph(self, iri: str) -> Stored:
        """``(graph, graph_iri, version)`` of the aggregate: its stored triples with the bookkeeping,
        the IRI of the named graph that holds them, and its version token.

        The graph IRI is where the tracking statements are made (PD-7); hand it to
        ``Mapper.from_graph``.

        Raises:
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        graph = self._graph(iri)
        result = await self._store.query(self._database, fill(READ_GRAPH, graph=term(graph)))
        stored = result.graph or Graph()
        version = stored.value(graph, v.VERSION)
        if version is None:
            raise NotFound(f"no graph {graph}")
        return stored, graph, str(version)

    async def page(self, plan: ListPlan) -> Graph:
        """The triples of the aggregates of one page of a listing, and the size of the whole listing.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        result = await self._store.query(self._database, listing_query(self._registry, plan))
        return result.graph or Graph()

    async def referrer_rows(self, iri: str) -> list[ReferrerRow]:
        """What the tenant's aggregate graphs say that refers to ``iri``, one row per referrer, type and link.

        A link whose predicate and referrer class equal a ``dependents`` pair of this session (the
        pairs a remove drops with its target) is left out. No access is checked, and nothing is
        narrowed: the caller decides what to show.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        text = fill(
            READ_REFERRERS,
            pattern=referrers_pattern(
                URIRef(iri), self._registry, self._dependents, SparqlTerm("")
            ),
        )
        results = await self._store.query(self._database, text)
        return [row_of(r) for r in results if isinstance(r, ResultRow)]

    async def root_values(
        self, iri: str, predicates: Sequence[URIRef]
    ) -> dict[URIRef, set[URIRef | Literal | BNode]]:
        """What the aggregate ``iri`` states of its root with each of ``predicates``, in one query.

        Every predicate is a key, with no values when the aggregate does not state it or is not stored.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        text = fill(
            READ_ROOT_VALUES,
            graph=term(self._graph(iri)),
            iri=term(URIRef(iri)),
            predicates=term_list(list(predicates)),
        )
        found: dict[URIRef, set[URIRef | Literal | BNode]] = {p: set() for p in predicates}
        for row in await self._store.query(self._database, text):
            if isinstance(row, ResultRow):
                found[cast(URIRef, row.p)].add(cast(URIRef | Literal | BNode, row.o))
        return found

    def not_aggregates(self, iris: Iterable[str]) -> list[str]:
        """The ``iris`` the policy does not mint for an aggregate of this tenant."""
        return [i for i in iris if not self._iris.is_aggregate(self._tenant, i)]

    async def heads(self, iris: Sequence[str]) -> list[AggregateHead]:
        """The IRI, types and version of each of ``iris`` that is a registered aggregate, in IRI order.

        An IRI with no stored aggregate has no head; no IRIs send no query. No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        if not iris:
            return []
        text = fill(
            READ_HEADS,
            registry=term(self._registry),
            p_kind=term(v.REGISTRY_KIND),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            p_owned_by=term(v.REGISTRY_OWNED_BY),
            p_version=term(v.VERSION),
            members=join(term(URIRef(i)) for i in iris),
        )
        rows = [
            r for r in await self._store.query(self._database, text) if isinstance(r, ResultRow)
        ]
        found: dict[str, tuple[set[str], str]] = {}
        for r in rows:
            types, _ = found.setdefault(str(r.m), (set(), str(r.version)))
            types.add(str(r.type))
        return [
            AggregateHead(head_iri=iri, head_types=sorted(types), head_version=version)
            for iri, (types, version) in sorted(found.items())
        ]

    async def graphs_with(
        self, predicate: URIRef, obj: URIRef | Literal | None = None
    ) -> dict[str, Graph]:
        """The stored triples of each registered aggregate whose root has ``predicate`` (with
        ``obj`` as its object, when given), one ``Graph`` per root, keyed by the root's IRI.

        Triples about another subject inside an aggregate's graph stay in that aggregate's graph.
        No access is checked and no schema name is known: the caller decodes each graph.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        text = fill(
            READ_GRAPHS_WITH,
            registry=term(self._registry),
            p_kind=term(v.REGISTRY_KIND),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            p_owned_by=term(v.REGISTRY_OWNED_BY),
            predicate=term(predicate),
            object=SparqlTerm("?any") if obj is None else term(obj),
        )
        graphs: dict[str, Graph] = {}
        for row in await self._store.query(self._database, text):
            if isinstance(row, ResultRow):
                graphs.setdefault(str(row.root), Graph()).add((row.s, row.p, row.o))
        return graphs

    async def activities(
        self, type_iri: URIRef, predicate: URIRef, obj: URIRef, *, entity: URIRef | None = None
    ) -> dict[str, Graph]:
        """The activities of the provenance graph typed ``type_iri`` that have the statement
        ``(activity, predicate, obj)``, each with all its own statements and those of its
        generations and invalidations, one ``Graph`` per activity, keyed by its IRI. With
        ``entity``, only those with a generation of that entity.

        No access is checked and no schema name is known: the caller decodes each graph.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        of_entity = (
            SparqlTerm("")
            if entity is None
            else fragment(
                _OF_ENTITY,
                generation=term(v.HAS_GENERATION),
                p_entity=term(v.ENTITY),
                entity=term(entity),
            )
        )
        text = fill(
            READ_ACTIVITIES,
            provenance=term(self._provenance),
            type=term(type_iri),
            predicate=term(predicate),
            object=term(obj),
            of_entity=of_entity,
            generation=term(v.HAS_GENERATION),
            invalidation=term(v.HAS_INVALIDATION),
            plumbing=term_list(v.RELAY_PLUMBING),
        )
        graphs: dict[str, Graph] = {}
        for row in await self._store.query(self._database, text):
            if isinstance(row, ResultRow):
                graphs.setdefault(str(row.activity), Graph()).add((row.s, row.p, row.o))
        return graphs

    async def pending_activities(self) -> list[tuple[str, Graph]]:
        """The activities of the provenance graph that wait to be relayed, each with its own
        statements and those of its parts (the relay plumbing left out), by ``pendingSince`` and
        then by IRI. No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        text = fill(
            READ_PENDING,
            provenance=term(self._provenance),
            pending_since=term(v.PENDING_SINCE),
            generation=term(v.HAS_GENERATION),
            invalidation=term(v.HAS_INVALIDATION),
            plumbing=term_list(v.RELAY_PLUMBING),
        )
        graphs: dict[str, Graph] = {}
        since: dict[str, object] = {}
        for row in await self._store.query(self._database, text):
            if isinstance(row, ResultRow):
                graphs.setdefault(str(row.activity), Graph()).add((row.s, row.p, row.o))
                since[str(row.activity)] = Literal(row.since).toPython()
        return [(iri, graphs[iri]) for iri in sorted(graphs, key=lambda i: _mark_key(since[i], i))]

    async def relayed_since(
        self, iri: str, window: timedelta, now: datetime
    ) -> list[tuple[str, Graph]] | None:
        """The activities relayed no earlier than the activity ``iri`` and no earlier than ``now - window``,
        ``iri`` itself left out, each with its own statements and those of its parts (the relay plumbing
        left out), by ``relayedAt`` and then by IRI; ``None`` when ``iri`` is unknown, was never relayed
        (or its mark is no timestamp), or was relayed before the window. No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        named = URIRef(iri)
        marks = [
            Literal(row.at).toPython()
            for row in await self._store.query(
                self._database,
                fill(
                    READ_RELAYED_AT,
                    provenance=term(self._provenance),
                    id=term(named),
                    relayed_at=term(v.RELAYED_AT),
                ),
            )
            if isinstance(row, ResultRow)
        ]
        at = marks[0] if marks else None
        if not isinstance(at, datetime) or at.tzinfo is None or at < now - window:
            return None
        text = fill(
            READ_RELAYED,
            provenance=term(self._provenance),
            id=term(named),
            relayed_at=term(v.RELAYED_AT),
            since=term(Literal(at)),
            generation=term(v.HAS_GENERATION),
            invalidation=term(v.HAS_INVALIDATION),
            plumbing=term_list(v.RELAY_PLUMBING),
        )
        graphs: dict[str, Graph] = {}
        relayed: dict[str, object] = {}
        for row in await self._store.query(self._database, text):
            if isinstance(row, ResultRow):
                graphs.setdefault(str(row.activity), Graph()).add((row.s, row.p, row.o))
                relayed[str(row.activity)] = Literal(row.at).toPython()
        return [(i, graphs[i]) for i in sorted(graphs, key=lambda i: _mark_key(relayed[i], i))]

    async def mark_relayed(self, iri: str) -> None:
        """Replace the pending mark of the activity ``iri`` by ``rp:relayedAt`` at the store's
        clock; nothing happens if it is not pending, so a second call changes nothing.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        await self._mark(iri, v.RELAYED_AT)

    async def mark_failed(self, iri: str) -> None:
        """As ``mark_relayed``, with ``rp:publicationFailed``: the activity is given up."""
        await self._mark(iri, v.PUBLICATION_FAILED)

    async def _mark(self, iri: str, mark: URIRef) -> None:
        text = fill(
            MARK_ACTIVITY,
            provenance=term(self._provenance),
            id=term(URIRef(iri)),
            pending_since=term(v.PENDING_SINCE),
            mark=term(mark),
        )
        await self._store.update(self._database, text)

    def activity_iri(self, command_id: str) -> str:
        """The IRI the commit serving the command ``command_id`` records as its activity under the
        IRI policy (activity-iri-policy PD-6): the activity template filled with the command's UUID.

        Args:
            command_id: A command's ``urn:uuid:`` id, or an activity IRI this tenant's policy minted.

        Raises:
            ValueError: ``command_id`` is neither, for example a foreign activity IRI or another
                tenant's.
        """
        if not (is_activity_id(command_id) or self._iris.is_activity(self._tenant, command_id)):
            raise ValueError(f"{command_id!r} is no activity id of the tenant {self._tenant!r}")
        return str(self._iris.activity(self._tenant, self._iris.activity_uuid(command_id)))

    async def is_recorded(self, activity_iri: str) -> bool:
        """Whether the provenance graph holds a statement about ``activity_iri``: one cheap ``ASK``
        that also shows the tenant database is there and the store answers. No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        return await self._ask(
            ID_TAKEN, provenance=term(self._provenance), id=term(URIRef(activity_iri))
        )

    async def matches(self, iri: str, class_iri: str, conditions: Sequence[Condition]) -> bool:
        """Whether the aggregate ``iri`` is of exactly the class ``class_iri`` and holds every condition.

        The conditions are those of a ``ListPlan``, equality or contains, rendered as the listing
        renders them (``condition_patterns``), so this agrees with what ``find`` lists. No access
        is checked.

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._ask(
            MATCHES,
            graph=term(self._graph(iri)),
            type=term(URIRef(class_iri)),
            patterns=condition_patterns("root", conditions),
            iri=term(URIRef(iri)),
        )

    async def find(self, cls: type[BaseModel], **equals: object) -> list[str]:
        """The IRIs of the tenant's aggregates of ``cls`` whose slots equal ``equals``, in IRI order.

        A list or tuple value asks for all its items. A ``Contains`` value, alone or as an item,
        asks for a case-insensitive substring of a string slot instead of its value:
        ``find(Book, label=Contains(text="dune"))``. A ``None`` asks for the aggregates with no
        value for the slot (``find(Book, published=None)``); it stands alone, not in a list, and a
        slot with a default is never absent. A dotted keyword goes through up to ``MAX_HOPS``
        (``listing.py``) references to other aggregates, passed as ``**{"written_by.label": "Frank Herbert"}``: the last segment
        is a slot of the referenced class, and the value is an equality, a ``Contains`` or a
        list as for any slot (``None`` is refused: absence takes a slot of the class, not a path).
        Each dotted keyword is its own condition (DEC-4): two of them need not hold of the same
        referenced aggregate. Prohibitions are ignored (PD-6): a hidden
        duplicate is still a duplicate; check each IRI with ``require_aggregate`` before showing it.

        Not a snapshot: the pages are separate queries, so a concurrent write can slip past a
        uniqueness check made with it; declare a unique key across aggregates instead, which the
        commit enforces (``keys``, ``open_session``). With no filters it reads every aggregate of the class, so
        never pass caller input unfiltered.

        Raises:
            RuntimeError: The session was opened without listings.
            ValueError: ``cls`` is not an aggregate root with a path in the tenant databases, or a
                list value is empty.
            BadQuery: A name is not a slot a listing may filter on, a value whose text is not a
                value of its slot (each value is taken as its RDF text: ``5`` for a string slot is
                ``"5"``; a rule's reader checks the Python type strictly), or a ``Contains`` is on
                a slot that is not text or has an empty text.
            DatabaseGone: The tenant database does not exist.
        """
        if self._listings is None:
            raise RuntimeError("find needs a session opened with listings, e.g. by the service kit")
        definition = self._listings.served_root(cls.__name__)
        filters = _filters(equals)
        found: list[str] = []
        while True:
            request = ListRequest(filters=filters or None, limit=PAGE, offset=len(found))
            plan = self._listings.plan(definition, request)
            answer = await self.page(plan)
            items = items_of(answer, plan)
            found += [str(root) for root, _ in items]
            if not items or len(found) >= total_of(answer, plan):
                return found

    async def add_graph(
        self,
        iri: str,
        triples: Iterable[Triple],
        loaded_graphs: Sequence[URIRef] = (),
        served: Served | None = None,
    ) -> str:
        """Store a new aggregate and register its ``loaded_graphs``; returns its first version.

        ``served`` is the command this commit carries out, recorded as its activity (see ``transaction``).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant, or a loaded
                graph is not one it mints for ``iri`` or is owned by another aggregate; nothing is
                written.
            Conflict: The aggregate already has a graph.
            KeyConflict: Another aggregate of the tenant holds a value of a key the aggregate claims.
            InvalidBody: A key slot has two values or more; nothing is written.
        """
        async with self.transaction(served) as transaction:
            return await transaction.add_graph(iri, triples, loaded_graphs)

    async def replace_graph(
        self,
        iri: str,
        triples: Iterable[Triple],
        if_version: str,
        loaded_graphs: Sequence[URIRef] | None = None,
        served: Served | None = None,
    ) -> str:
        """Replace the aggregate if it still has ``if_version``; returns the new version token.

        ``loaded_graphs`` is the aggregate's loaded graphs afterwards: ``None`` keeps those already
        registered, a list replaces them (an empty one drops them all).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant, or a loaded
                graph is not one it mints for ``iri`` or is owned by another aggregate; nothing is
                written.
            NotFound: The aggregate has no graph.
            Conflict: Its version is not ``if_version``; nothing changed. This also answers a write
                the guards would refuse for its state when the version is not ``if_version``.
            Forbidden: The write guards refuse the state or the class of an aggregate under a workflow.
            KeyConflict: Another aggregate of the tenant holds a value of a key the aggregate claims.
            InvalidBody: A key slot has two values or more; nothing is written.
        """
        async with self.transaction(served) as transaction:
            return await transaction.replace_graph(iri, triples, if_version, loaded_graphs)

    async def load_graph(self, iri: str, data: bytes, *, rdf_format: RdfFormat) -> URIRef:
        """Parse ``data`` into a new named graph of the aggregate ``iri``; returns its IRI.

        The graph belongs to the aggregate once a commit passes the IRI as ``loaded_graphs``. A marker
        with the load time goes to the registry first, for the live-tenant sweep.

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            InvalidGraph: The data does not parse as ``rdf_format``, or a JSON-LD file declares a
                graph of its own, holds a relative or invalid IRI, gives a ``@context`` that is not
                in the document, or is not an object or array (the message is the reason; the adopt
                how-to lists each); nothing is written.
            DatabaseGone: The tenant database does not exist.
        """
        self._graph(iri)
        parsed = await parse_graph(data, rdf_format)
        loaded = self._iris.mint_loaded_graph(self._tenant, iri)
        marker = PendingLoad(id=str(loaded), loaded_at=self._clock())
        # first: a crash between the two leaves a marker with no graph, never a graph without one
        await self._store.update(
            self._database,
            fill(
                MARK_LOAD,
                registry=term(self._registry),
                marker=triples_block(marker_triples(marker)),
            ),
        )
        await self._store.put_graph(self._database, loaded, parsed)
        return loaded

    async def loaded_graph(self, iri: str, graph_iri: str) -> Graph:
        """The triples of ``graph_iri``, a graph loaded for the aggregate ``iri``.

        The session checks no access; the caller gates the read like ``get_graph`` (PD-7).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: ``graph_iri`` is not a graph loaded for the aggregate.
            DatabaseGone: The tenant database does not exist.
        """
        self._graph(iri)
        loaded = URIRef(graph_iri)
        if loaded not in await self._registered_loaded(iri):
            raise NotFound(f"{graph_iri} is not a graph loaded for {iri}")
        result = await self._store.query(self._database, fill(READ_GRAPH, graph=term(loaded)))
        return result.graph or Graph()

    async def loaded_graphs(self, iri: str) -> list[URIRef]:
        """The IRIs of the graphs loaded for the aggregate ``iri``, sorted by IRI (not load order).

        The session checks no access; the caller gates the read like ``get_graph`` (PD-7).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        await self._stored(self._graph(iri), iri)
        return await self._registered_loaded(iri)

    async def named_file_keys(self, keys: Iterable[str]) -> set[str]:
        """The members of ``keys`` that some graph of the tenant database still names in ``rp:fileKey``."""
        wanted = [Literal(k) for k in keys]
        if not wanted:
            return set()
        text = fill(READ_NAMED_KEYS, p_file_key=term(v.FILE_KEY), keys=term_list(wanted))
        rows = [
            r for r in await self._store.query(self._database, text) if isinstance(r, ResultRow)
        ]
        return {str(r.key) for r in rows}

    async def key_duplicates(self) -> list[KeyDuplicate]:
        """The key values two aggregates of the tenant or more hold now, for the keys of the session.

        Read-only (PD-11): an operator runs it after declaring a key and before deploying it. Ordered
        by key name, then values, then roots; a session without keys reports nothing and asks nothing.

        The session checks no access: every aggregate counts, whatever the principal may see; it is
        an operator's tool.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        found: list[KeyDuplicate] = []
        for key in self._keys:
            result = await self._store.query(self._database, duplicates_query(key, self._registry))
            found.extend(duplicates(key, result))
        return sorted(found, key=lambda d: (d.key_name, d.key_values, d.key_roots))

    async def remove(
        self,
        iri: str,
        if_version: str,
        served: Served | None = None,
        *,
        readable: Readable | None = None,
    ) -> None:
        """Delete the aggregate's graph, loaded graphs and registry entries if it still has ``if_version``.

        ``readable`` is what ``transaction`` takes.

        Raises:
            NotFound: The aggregate has no graph.
            Conflict: Its version is not ``if_version``; nothing changed.
            InUse: (a ``Conflict``) The session has ``removals``, the aggregate is of a refusing class
                and another aggregate refers to it when the request is applied; nothing changed.
        """
        async with self.transaction(served, readable=readable) as transaction:
            await transaction.remove(iri, if_version)

    @asynccontextmanager
    async def transaction(
        self, served: Served | None = None, *, readable: Readable | None = None
    ) -> AsyncIterator["Transaction"]:
        """Collect aggregate writes and commit them as one update request, all or nothing (PD-5).

        ``add_graph``, ``replace_graph`` and ``remove`` on the yielded ``Transaction`` take the
        arguments of the session's own, check what those check and send nothing; leaving the block
        cleanly sends one request. An exception inside the block, or a block with no change, sends
        nothing. The request also stores the commit's activity (message-bus PD-6): the standard one,
        or ``served``, a command's ``Served`` (``Mapper.served``), which serves this one commit. A
        ``Served`` is trusted: its toolkit-filled slots other than the session's are stored as the
        caller set them.

        Raises:
            ValueError: ``served`` is given to a session that neither records activities nor has
                a hook, which would drop its statements.
            RuntimeError: (at the commit) ``served`` has served a commit already; nothing is sent.
                A ``Served`` is spent as the request is sent, so an empty block spends nothing.
            ValueError: (from a change) The aggregate already has a change in this transaction.
            RuntimeError: (from a change) The block has ended, so the change would be dropped.
            Conflict: A guard failed, so nothing changed; ``iris`` names the roots found conflicting.
            KeyConflict: (a ``Conflict``) A value of a key is claimed twice, or held by another
                aggregate; ``iris`` and ``keys`` name the roots and keys. The store's side of it is
                a diagnosis, like ``Conflict.iris``.
            InUse: (a ``Conflict``) The session has ``removals`` and the commit removes a root of a
                refusing class that another aggregate refers to, or that an add or replace of the
                same commit names; nothing changed. ``readable`` is the callable ``removals`` asks
                which referrers the caller may see (none: the session's full reach).
        """
        transaction = Transaction(self, served, readable)
        try:
            yield transaction
            await transaction.commit()
        finally:
            transaction._end()


class Transaction:
    """Aggregate writes of one session, collected and sent as one update request (PD-2 to PD-6).

    The filled SPARQL fragments of the changes made so far are private; no public method takes
    SPARQL, so later pieces (key guards, outbox inserts) are added from inside ``services`` only
    (PD-6).

    Two limits of the diagnosis after a failed confirmation (PD-4), documented and not changed:

    * A transaction of removes only whose commit applied, and whose removed root another writer
      added again before the confirming ``ASK``, raises a ``Conflict`` though the commit applied
      (a false conflict, as for an overwritten write).
    * An add whose graph holds triples but no version triple raises a ``Conflict`` with empty
      ``iris`` and the message "lost a race with another writer", since the diagnosis finds no version to blame.
    """

    def __init__(
        self, session: Session, served: Served | None = None, readable: Readable | None = None
    ) -> None:
        if served is not None and not (session._record_activities or session._on_commit):
            raise ValueError(
                "a served command needs a session that records activities or has a hook"
            )
        self._served = served
        self._activity_iri: str | None = None  # placed on first use (activity-iri-policy PD-5)
        self._readable = readable
        # (target, row) of each link an add or replace makes to another aggregate, kept only while
        # the session refuses some removals (PD-5)
        self._links: list[tuple[str, ReferrerRow]] = []
        # the classes whose roots the session refuses to remove while referenced; none for a
        # session without ``removals`` (G-3)
        removals = session._removals
        self._refusing = frozenset() if removals is None else frozenset(removals.refusing)
        self._changes: list[Change] = []  # what each change's event needs (PD-3)
        self._session = session
        self._marker = new_marker(session._clock())
        self._ended = False  # set when the block ends, committed or raised
        self._guards: list[SparqlTerm] = []
        self._operations: list[str] = []
        self._confirm: list[SparqlTerm] = []  # what holds when every change took effect (PD-3)
        # per graph, in the order of the changes: its root, the version the caller read (None for an
        # add), and the token the commit writes (none for a remove); read for the diagnosis (PD-4)
        self._roots: dict[URIRef, str] = {}
        self._read_at: dict[URIRef, str | None] = {}
        self._wrote: dict[URIRef, str] = {}
        self._required: dict[URIRef, str] = {}  # graph -> root of each ``_require_present`` (PD-25)
        # graph -> (root, version) of each ``_rely_on``; the graphs a guard read (nested-collections PD-5)
        self._relied: dict[URIRef, tuple[str, str]] = {}
        # root -> the triples collected for it by an add or a replace, offered to the write guards
        self._collected: dict[str, tuple[Triple, ...]] = {}
        self._removed: set[str] = set()  # the roots this transaction removes, for the readers
        self._read_cache: dict[str, BaseModel] = {}  # root -> the model a reader handed over
        # (class IRI, statements) of each ``_rely_on_absent``, rendered at commit (PD-12)
        self._absences: list[tuple[str, tuple[tuple[URIRef, Node], ...]]] = []
        self._key_claims: list[KeyClaim] = []  # what the changes claim of the session's keys (PD-6)
        self._allowed: dict[str, str] = {}  # root -> the one state this transaction may set (PD-19)
        # root -> the exact assignees this transaction may leave on it (workflow-assignees D-2)
        self._allowed_assignees: dict[str, frozenset[str]] = {}
        # part -> (its whole, its link), read from the collected triples (PD-3)
        self._parts: dict[str, tuple[str, DependenceLink]] = {}
        # graph of each whole a store guard covers -> (the part, the whole), for the diagnosis (PD-11)
        self._wholes: dict[URIRef, tuple[str, str]] = {}
        self._unlated: dict[
            str, str
        ] = {}  # root with a no-late-part guard -> the root it names (PD-7)
        # part the cascade reached -> the explicitly removed root it came from (PD-10)
        self._cascaded: dict[str, str] = {}

    def _end(self) -> None:
        """Refuse every later change: the block is over, so a change would be dropped."""
        self._ended = True

    def _collect(
        self,
        iri: str,
        graph: URIRef,
        read_at: str | None,
        wrote: str | None,
        parts: tuple[SparqlTerm, str],
        confirm: SparqlTerm,
        change: Change,
    ) -> None:
        """Keep one change: its root, the version read, the token it writes (None for a remove),
        its guard and operations, the pattern the commit confirms and what its event records."""
        self._changes.append(change)
        self._roots[graph] = str(iri)  # Conflict.iris holds str, whatever the caller passed (PD-7)
        self._read_at[graph] = read_at
        if wrote is not None:
            self._wrote[graph] = wrote
        self._guards.append(parts[0])
        self._operations.append(parts[1])
        self._confirm.append(confirm)

    def _note_links(self, iri: str, triples: Sequence[Triple]) -> None:
        """Keep the links the new ``triples`` of the root ``iri`` make to other IRIs, as the rows
        ``referrer_rows`` would read, for the check against the removals of this commit (PD-5); the
        link of a ``dependents`` pair is no referrer here either, as in the store guard (PD-3)."""
        if self._refusing:
            self._links += referrer_links(iri, triples, self._session._dependents)

    def _removed_graphs(self) -> dict[URIRef, str]:
        """Graph -> root of each aggregate this transaction removes."""
        return {g: root for g, root in self._roots.items() if g not in self._wrote}

    def _require_open(self) -> None:
        if self._ended:
            raise RuntimeError("the transaction has ended; a change now would be dropped")

    def _context(self) -> GuardContext:
        """What the write guards may use while this transaction collects a change (PD-5)."""
        return GuardContext(
            collected=MappingProxyType(self._collected),
            rely_on=self._rely_on,
            removed=frozenset(self._removed),
            read_cache=self._read_cache,
            rely_on_absent=self._rely_on_absent,
        )

    def _rely_on_absent(self, class_iri: str, statements: Sequence[tuple[URIRef, Node]]) -> None:
        """Make the commit fail, naming no root, if a graph this transaction does not write holds a
        root of ``class_iri`` stating every ``(predicate, object)`` of ``statements`` (PD-12)."""
        self._require_open()
        self._absences.append((class_iri, tuple(statements)))

    def _absence_guards(self) -> list[SparqlTerm]:
        """One guard per ``_rely_on_absent``, each with its own index in its variables, none of
        them matching a graph of ``_roots`` (adds, replaces and removes)."""
        session = self._session
        written = term_list(sorted(self._roots))
        return [
            fragment(
                _NO_HOLDER,
                n=count(n),
                cls=term(URIRef(class_iri)),
                statements=match_patterns(f"holder{n}", statements),
                registry=term(session._registry),
                p_kind=term(v.REGISTRY_KIND),
                aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
                p_owned_by=term(v.REGISTRY_OWNED_BY),
                written=written,
            )
            for n, (class_iri, statements) in enumerate(self._absences)
        ]

    def _rely_on(self, iri: str, version: str) -> None:
        """Make the commit fail, naming ``iri``, if its graph no longer has ``version`` (PD-5).

        A second call for the same graph and version changes nothing.

        Raises:
            RuntimeError: The block has ended.
            Conflict: The graph is relied on already at another version: it changed between two
                reads of this transaction, so the commit would fail anyway.
        """
        self._require_open()
        graph = self._session._graph(iri)
        if (relied := self._relied.get(graph)) is not None:
            if relied[1] != version:
                raise Conflict(changed_text(str(iri), version), iris=(str(iri),))
            return
        self._guards.append(_at_version(graph, version))
        self._relied[graph] = (str(iri), version)

    def _claim(self, iri: str) -> URIRef:
        """The graph of ``iri``; a second change on the same graph, whatever string type, is refused."""
        self._require_open()
        graph = self._session._graph(iri)
        if graph in self._roots:
            raise ValueError(f"{iri} already has a change in this transaction")
        return graph

    @property
    def _marker_iri(self) -> URIRef:
        return URIRef(self._marker.id)

    @staticmethod
    def _holds(graph: URIRef, version: str) -> SparqlTerm:
        """The pattern that holds once ``graph`` carries the new ``version``."""
        return fragment(
            _HOLDS_TOKEN,
            graph=term(graph),
            p_version=term(v.VERSION),
            new=term(Literal(version)),
        )

    async def add_graph(
        self, iri: str, triples: Iterable[Triple], loaded_graphs: Sequence[URIRef] = ()
    ) -> str:
        """Collect a new aggregate and its ``loaded_graphs``; returns its first version.

        Raises what ``Session.add_graph`` raises before the request, and ``ValueError`` if the
        aggregate has a change in this transaction already.
        """
        session = self._session
        triples = session._refuse_foreign(iri, triples)
        graph = self._claim(iri)
        await session._check_commit(iri, loaded_graphs)
        if session._write_guards is not None:
            triples = await session._write_guards.prepare(
                session,
                iri,
                triples,
                None,
                self._allowed.get(str(iri)),
                allowed_assignees=self._allowed_assignees.get(str(iri)),
                context=self._context(),
            )
        self._note_part(iri, triples)
        key_claims = claims_of(session._keys, iri, triples)
        version = str(uuid.uuid4())
        tracking = Tracked(created=session._clock(), creator=session._principal.id)
        parts = add_parts(
            graph,
            session._registry,
            self._marker_iri,
            len(self._roots),
            payload_triples(graph, version, tracking, triples),
            session._entries(iri, graph, loaded_graphs),
        )
        change: Change = ((str(iri), class_in(iri, triples), version), None)
        self._collect(iri, graph, None, version, parts, self._holds(graph, version), change)
        self._collected[str(iri)] = tuple(triples)
        self._read_cache.pop(str(iri), None)
        self._key_claims += key_claims
        self._note_links(iri, triples)
        return version

    async def replace_graph(
        self,
        iri: str,
        triples: Iterable[Triple],
        if_version: str,
        loaded_graphs: Sequence[URIRef] | None = None,
    ) -> str:
        """Collect the replacement of the aggregate if it still has ``if_version``; returns the new
        version. ``loaded_graphs`` is as in ``Session.replace_graph``."""
        session = self._session
        triples = session._refuse_foreign(iri, triples)
        graph = self._claim(iri)
        await session._check_commit(iri, loaded_graphs or [])
        found, stored, was = await session._stored(graph, iri)
        if session._write_guards is not None:
            try:
                triples = await session._write_guards.prepare(
                    session,
                    iri,
                    triples,
                    stored,
                    self._allowed.get(str(iri)),
                    allowed_assignees=self._allowed_assignees.get(str(iri)),
                    context=self._context(),
                )
            except Forbidden as refusal:
                if (
                    found != if_version
                ):  # the client read an older state: a conflict, not a refusal (PD-32)
                    raise Conflict(changed_text(str(iri), found), iris=(str(iri),)) from refusal
                raise
        if (link := self._note_part(iri, triples)) is not None:
            await self._keep_pointer(iri, link)
        key_claims = claims_of(session._keys, iri, triples)
        if loaded_graphs is None:
            loaded_graphs = await session._registered_loaded(iri)
        tracking = Tracked(
            created=stored.created,
            creator=stored.creator,
            modified=session._clock(),
            contributor=sorted({*(stored.contributor or []), session._principal.id}),
        )
        version = str(uuid.uuid4())
        parts = replace_parts(
            graph,
            session._registry,
            URIRef(iri),
            self._marker_iri,
            if_version,
            payload_triples(graph, version, tracking, triples),
            session._entries(iri, graph, loaded_graphs),
        )
        change: Change = (
            (str(iri), class_in(iri, triples), version),
            (str(iri), was, if_version),
        )
        self._collect(iri, graph, if_version, version, parts, self._holds(graph, version), change)
        self._collected[str(iri)] = tuple(triples)
        self._read_cache.pop(str(iri), None)
        self._key_claims += key_claims
        self._note_links(iri, triples)
        return version

    def _note_part(self, iri: str, triples: Sequence[Triple]) -> DependenceLink | None:
        """Keep the whole a part points to (PD-3); its link, or ``None`` when ``iri`` is no part.

        Raises:
            InvalidBody: No pointer value, several, or the part's own IRI (A-7).
        """
        types = (o for s, p, o in triples if s == URIRef(iri) and p == RDF.type)
        if (link := link_of(types, self._session._dependence)) is not None:
            self._parts[str(iri)] = (str(pointer_of(iri, triples, link)), link)
        return link

    async def _keep_pointer(self, iri: str, link: DependenceLink) -> None:
        """Refuse a replace whose pointer differs from the stored one (PD-4).

        Raises:
            Conflict: Naming the part; the message names the slot.
        """
        slot, whole = URIRef(link.pointer), self._parts[str(iri)][0]
        stored = (await self._session.root_values(iri, [slot]))[slot]
        if stored and stored != {URIRef(whole)}:
            raise Conflict(
                f"{slot} of {iri} cannot change: a part keeps its whole", iris=(str(iri),)
            )

    async def remove(self, iri: str, if_version: str) -> None:
        """Collect the removal of the aggregate, its loaded graphs and entries, if it still has
        ``if_version``.

        The session's write guards may refuse it first (``WriteGuard.prepare_remove``).

        Raises:
            NotFound: The aggregate has no graph.
        """
        graph = self._claim(iri)
        _, _, was = await self._session._stored(graph, iri)
        await self._collect_removal(iri, graph, if_version, was)

    async def _remove_read(self, iri: str, version: str, class_iri: str | None) -> None:
        """Collect the removal of a part the cascade found, with the version and class discovery
        read instead of a ``_stored`` read per part (PD-6, A-15); otherwise ``remove``."""
        await self._collect_removal(iri, self._claim(iri), version, class_iri)

    async def _collect_removal(
        self, iri: str, graph: URIRef, if_version: str, was: str | None
    ) -> None:
        """The body of ``remove`` once the aggregate's graph is claimed and its class known."""
        session = self._session
        if session._write_guards is not None:
            await session._write_guards.prepare_remove(
                session, iri, if_version, context=self._context()
            )
        parts = remove_parts(
            graph,
            session._registry,
            URIRef(iri),
            self._marker_iri,
            if_version,
            session._dependents,
        )
        change: Change = (None, (str(iri), was, if_version))
        self._collect(iri, graph, if_version, None, parts, _absent(graph, len(self._roots)), change)
        self._removed.add(str(iri))
        self._read_cache.pop(str(iri), None)

    def _require_present(self, iri: str) -> None:
        """Guard the commit on the aggregate ``iri`` still having a version when the request is
        applied; a commit refused for it names ``iri`` (PD-15). It collects no change.

        Do not use it on a graph the same transaction removes: the guards are checked when the
        request starts, before any of its operations, so the guard holds and tells nothing."""
        self._require_open()
        graph = self._session._graph(iri)
        number = count(len(self._guards))
        self._guards.append(
            fragment(_PRESENT, graph=term(graph), p_version=term(v.VERSION), n=number)
        )
        self._required[graph] = str(iri)

    def _allow_state(self, iri: str, state_iri: str) -> None:
        """Let this transaction set the state of the aggregate ``iri`` to ``state_iri``: the one
        thing a plain write may not do, which only a transition does (PD-15, PD-19). It collects
        no change."""
        self._require_open()
        self._allowed[str(iri)] = str(state_iri)

    def _allow_assignees(self, iri: str, principals: Iterable[str]) -> None:
        """Let this transaction leave exactly the set ``principals`` as the assignees of the
        aggregate ``iri`` (empty included): the one thing a plain write may not do, which only an
        assignment or a clearing transition does (workflow-assignees D-2). It collects no change."""
        self._require_open()
        self._allowed_assignees[str(iri)] = frozenset(str(p) for p in principals)

    def _require_match(self, iri: str, class_iri: str, conditions: Sequence[Condition]) -> None:
        """Guard the commit on ``iri`` being of exactly ``class_iri`` and holding every condition
        when the request is applied (the test of ``Session.matches``). It collects no change and
        names no one if it fails (PD-15)."""
        self._require_open()
        number = count(len(self._guards))
        patterns = condition_patterns(f"root{number}", conditions)
        self._guards.append(
            fragment(
                _MATCH_GUARD,
                graph=term(self._session._graph(iri)),
                type=term(URIRef(class_iri)),
                patterns=patterns,
                iri=term(URIRef(iri)),
                n=number,
            )
        )

    async def commit(self) -> None:
        """Send the request and confirm it (PD-2, PD-3); nothing is sent if there is no change.

        Raises:
            KeyConflict: Two changes claim one value of a key (nothing is sent), or another
                aggregate holds a value a change claims; nothing changed. The second kind is a
                diagnosis read after the refusal (PD-15).
            Conflict: A guard failed; nothing changed, and ``iris`` names the roots found conflicting.
                Or a change adds a dependent record of a root the same commit removes; nothing is
                sent, and ``iris`` names both (#226).
        """
        if not self._roots:
            return
        context = LogContext(step="commit", db_namespace=self._session._database)
        with traced("rp.session.commit", context):
            await self._send_and_confirm()

    async def _send_and_confirm(self) -> None:
        """The body of ``commit``, inside its span."""
        session = self._session
        with traced(
            "rp.session.cascade", LogContext(step="cascade", db_namespace=session._database)
        ):
            await self._cascade()  # a span of the discovery; no part's IRI in it (PD-10, PD-15)
        await self._check_wholes()
        if clash := same_value(self._key_claims):
            raise key_conflict(clash, within_commit=True)
        await self._refuse_links_to_removed()
        self._refuse_dependents_of_removed()
        self._note_unlated()
        excluded = self._excluded()
        key_guards = [guard(c, session._registry, excluded) for c in self._key_claims]
        referrer_guarded = referrer_guards(
            self._removed_graphs(), self._refusing, session._registry, session._dependents
        )
        guards = [
            *self._guards,
            *key_guards,
            *referrer_guarded,
            *self._late_part_guards(),
            *self._absence_guards(),
        ]
        operations = list(self._operations)
        done = self._completed()
        confirm = list(self._confirm)
        if done is not None and session._record_activities:
            operations.append(self._record(*done))
            id_term = term(URIRef(done[0].id))
            provenance = term(session._provenance)
            confirm.append(
                fragment(
                    _RECORDED,
                    provenance=provenance,
                    id=id_term,
                    activity_class=term(v.ACTIVITY),
                )
            )
            if self._served is not None:
                guards.append(fragment(_ID_FREE, provenance=provenance, id=id_term))
        self._spend_served()
        await session._store.update(
            session._database, request_text(session._registry, self._marker, guards, operations)
        )
        activity = None if done is None else done[0]
        if await self._confirmed(confirm, activity) and activity is not None:
            await self._publish(activity)

    async def _cascade(self) -> None:
        """The first step of the commit (PD-5): every part of a removed root is removed with it, and
        a part this commit writes under a removed root is refused. A part the transaction holds a
        change for is not collected again, but it is still discovered from; a session with no
        links discovers nothing.

        Raises:
            CommitTooLarge: The roots removed and found are more than ``max_roots`` (PD-6).
            Conflict: A part is added or replaced under a removed root, explicit or cascaded; naming
                both, nothing is sent (A-2, G-1).
        """
        session = self._session
        roots = set(self._removed_graphs().values())
        if session._dependence and roots:
            for part, (whole, class_iri, version) in (await self._discover(roots)).items():
                if session._graph(part) in self._roots:
                    continue
                self._cascaded[part] = self._cascaded.get(whole, whole)
                try:
                    await self._remove_read(part, version, class_iri)
                except (Conflict, NotFound, Forbidden, RuntimeError) as error:
                    if self._named(part) == part:
                        raise
                    raise self._veiled(error, self._cascaded[part]) from error
        self._refuse_parts_of_removed()

    @staticmethod
    def _veiled(
        error: Conflict | NotFound | Forbidden | RuntimeError, whole: str
    ) -> Conflict | NotFound | Forbidden | RuntimeError:
        """``error``, raised for a cascaded part the caller may not read, as the same kind of error
        naming ``whole`` and "a dependent part" only; the original stays its cause, for logs (PD-10,
        A-6). The type is kept, so the answer's status is the same."""
        text = f"{whole} cannot be removed: a dependent part of it refuses or changed"
        if isinstance(error, Conflict):
            return type(error)(text, iris=(whole,))
        return type(error)(text)

    def _veil_in_use(self, error: InUse) -> InUse:
        """``error`` with every cascaded part the caller may not read replaced by the removed root it
        came from, in ``iris`` and in the message (PD-10); the referrers are the caller's own."""
        hidden = {iri for iri in error.iris if self._named(iri) != iri}
        if not hidden:
            return error
        iris = tuple(sorted({self._named(iri) for iri in error.iris}))
        which = "it" if len(iris) == 1 else "each"
        text = (
            f"{', '.join(iris)} cannot be removed: a dependent part of {which} is still referred to"
        )
        veiled = InUse(
            text,
            iris=iris,
            referrers=error.referrers,
            more_count=error.more_count,
            hidden_count=error.hidden_count,
            filtered=error.filtered,
        )
        veiled.__cause__ = error
        return veiled

    async def _discover(self, roots: set[str]) -> dict[str, tuple[str, str, str]]:
        """Part -> ``(its whole, class, version)`` of every part under ``roots``, in the order of the
        levels, one query per level, each root read once (PD-6, A-7)."""
        session = self._session
        limit = session._max_roots
        seen, found, level = set(roots), {}, sorted(roots)
        while level:
            text = discovery_query(
                [URIRef(w) for w in level], session._dependence, session._registry, limit
            )
            result = await session._store.query(session._database, text)
            level = []
            for whole, part, class_iri, version in (
                discovered(r) for r in result if isinstance(r, ResultRow)
            ):
                if part not in seen:
                    seen.add(part)
                    level.append(part)
                    found[part] = (whole, class_iri, version)
            if len(seen) > limit:
                raise CommitTooLarge(
                    f"the removal and its dependent parts are more than the {limit} roots "
                    "one commit holds"
                )
        return found

    def _refuse_parts_of_removed(self) -> None:
        """An add or replace of a part whose whole this commit removes, by cascade or not, is refused
        before anything is sent (PD-5, step 2)."""
        removed = set(self._removed_graphs().values())
        for part, (whole, _) in sorted(self._parts.items()):
            if whole in removed:
                named = self._named(whole)
                raise Conflict(
                    f"{part} depends on {named}, which the same commit removes",
                    iris=tuple(sorted((part, named))),
                )

    def _named(self, root: str) -> str:
        """The root to name for ``root`` in a refusal: a cascaded part the caller may not read gives
        the removed root it came from (PD-10)."""
        may = self._session._may_read
        if root in self._cascaded and may is not None and not may(root):
            return self._cascaded[root]
        return root

    async def _check_wholes(self) -> None:
        """Every part of this commit has its whole (PD-3, G-2): a whole this commit adds or replaces
        is judged by its collected triples, any other by an ``ASK`` and a guard of the request. A
        whole this commit removes is not judged here.

        Raises:
            NotFound: Naming the whole: it is no aggregate of the tenant, is absent, or is of no
                whole class.
        """
        removed = set(self._removed_graphs().values())
        for part, (whole, link) in sorted(self._parts.items()):
            if whole in removed:
                continue
            if whole in self._collected:
                self._judge_collected(whole, link)
            else:
                await self._guard_whole(part, whole, link)

    def _judge_collected(self, whole: str, link: DependenceLink) -> None:
        types = {
            str(o) for s, p, o in self._collected[whole] if s == URIRef(whole) and p == RDF.type
        }
        if not types & set(link.whole_classes):
            raise NotFound(f"{whole} is not of a class a part may depend on")

    async def _guard_whole(self, part: str, whole: str, link: DependenceLink) -> None:
        session = self._session
        try:
            graph = session._graph(whole)
        except InvalidIri as error:
            raise NotFound(f"{whole} does not exist in this tenant") from error
        if not await session._asked(whole_ask(graph, URIRef(whole), link)):
            raise NotFound(f"{whole} does not exist or is not of a class a part may depend on")
        self._guards.append(whole_guard(graph, URIRef(whole), link, len(self._guards)))
        self._wholes[graph] = (part, whole)

    def _late_part_guards(self) -> list[SparqlTerm]:
        """The one no-late-part guard over the roots of ``_unlated`` (PD-7, D-11); none when there
        is no root to guard."""
        session = self._session
        if not self._unlated:
            return []
        guard = no_late_part_guard(
            map(URIRef, self._unlated),
            sorted(self._removed_graphs()),
            session._dependence,
            session._registry,
            0,
        )
        return [guard]

    def _note_unlated(self) -> None:
        """Keep each removed root with the root to name for it, for the diagnosis (PD-10, PD-11);
        none for a session with no links."""
        if self._session._dependence:
            self._unlated = {
                root: self._cascaded.get(root, root) for root in self._removed_graphs().values()
            }

    def _spend_served(self) -> None:
        """One command, one commit: the served command is spent as the request is sent (PD-8)."""
        if self._served is not None:
            self._served.claim()

    async def _confirmed(self, confirm: list[SparqlTerm], activity: Activity | None) -> bool:
        """Whether the commit took effect and its ``activity`` is to be published; else it is
        diagnosed (PD-4)."""
        session = self._session
        if await session._ask(CONFIRM, patterns=join(confirm)):
            return True
        # Only the activity is missing: a guard failed over removes only, nothing written (D-5 a).
        if len(confirm) > len(self._confirm) and await session._ask(
            CONFIRM, patterns=join(self._confirm)
        ):
            return False
        await self._diagnose()  # raises unless the commit applied and a later writer overtook it
        return await self._overtaken_is_stored(activity)

    async def _overtaken_is_stored(self, activity: Activity | None) -> bool:
        """An overtaken commit is published exactly when its activity is stored (D-6 a)."""
        session = self._session
        if activity is None:
            return False
        if session._record_activities:
            return await session._ask(
                ID_TAKEN, provenance=term(session._provenance), id=term(URIRef(activity.id))
            )
        log.warning(
            "an activity was applied but overtaken; not handed to on_commit",
            extra=log_extra(LogContext(step="commit-overtaken", activity_id=activity.id)),
        )
        return False

    def _completed(self) -> tuple[Activity, list[URIRef]] | None:
        """The activity of this commit, built when it is recorded or a hook takes it (PD-7, PD-10)."""
        session = self._session
        if not (session._record_activities or session._on_commit):
            return None
        return completed(
            self._changes,
            served=self._served,
            principal=session._principal,
            started=self._marker.started_at,
            ended=session._clock(),
            activity_id=self._placed_activity(),
        )

    def _placed_activity(self) -> str:
        """The IRI this commit's activity has under the IRI policy: computed on first use, kept for
        the transaction, one UUID (activity-iri-policy PD-5). A served command gives its UUID, else
        a fresh one."""
        if self._activity_iri is None:
            session = self._session
            found = (
                session._iris.activity_uuid(self._served.activity.id)
                if self._served is not None
                else str(uuid.uuid4())
            )
            self._activity_iri = str(session._iris.activity(session._tenant, found))
        return self._activity_iri

    def _own_triples(self) -> list[Triple]:
        """The served command's own statements, about the placed IRI instead of the command's id."""
        if self._served is None:
            return []
        provisional, placed = URIRef(self._served.activity.id), URIRef(self._placed_activity())
        return [
            (placed if s == provisional else s, p, placed if o == provisional else o)
            for s, p, o in self._served.triples
        ]

    def _record(self, activity: Activity, types: list[URIRef]) -> str:
        """The marked operation that stores ``activity``, its parts skolemised under the provenance graph (PD-6)."""
        session = self._session
        own = self._own_triples()
        marked = fragment(
            _MARKED,
            registry=term(session._registry),
            marker=term(self._marker_iri),
            commit_marker=term(v.COMMIT_MARKER),
        )
        triples = _skolemised(session._provenance, [*activity_triples(activity, types), *own])
        return fill(
            _RECORD,
            provenance=term(session._provenance),
            triples=triples_block(triples),
            id=term(URIRef(activity.id)),
            pending_since=term(v.PENDING_SINCE),
            marked=marked,
        )

    async def _publish(self, activity: Activity) -> None:
        """Hand the completed ``activity`` to the session's hook; its failure never undoes the commit (PD-10)."""
        hook = self._session._on_commit
        if hook is None:
            return
        try:
            await hook(activity, self._session)
        except Exception:
            log.exception(
                "on_commit failed",
                extra=log_extra(LogContext(step="commit-hook-failed", activity_id=activity.id)),
            )

    def _excluded(self) -> list[URIRef]:
        """The roots the transaction replaces or removes: their stored state is going away (PD-6)."""
        return [
            URIRef(root) for graph, root in self._roots.items() if self._read_at[graph] is not None
        ]

    async def _refuse_links_to_removed(self) -> None:
        """An add or replace of this commit that names a removed root of a refusing class is refused
        before anything is sent (PD-5); the types are read only when there is such a link."""
        removals = self._session._removals
        removed = set(self._removed_graphs().values())
        named = sorted({target for target, _ in self._links if target in removed})
        if not named or removals is None:  # links are kept only with removals
            return
        if refused := await self._refusing_among(named):
            root = refused[0]
            rows = {row_key(row): row for target, row in self._links if target == root}
            ordered = [rows[key] for key in sorted(rows)]
            refusal = await removals.in_use(tuple(refused), root, ordered, self._readable)
            raise self._veil_in_use(refusal)

    def _refuse_dependents_of_removed(self) -> None:
        """An add or replace of this commit whose root is a dependent record (a ``dependents`` pair)
        of a root the commit removes is refused before anything is sent (#226): the removal's
        cascade would drop the record in the same request, or it would dangle.

        Raises:
            Conflict: Naming the record and the removed root.
        """
        removed = set(self._removed_graphs().values())
        pairs = self._session._dependents
        if not removed or not pairs:
            return
        for record, triples in sorted(self._collected.items()):
            if target := min(dependent_targets(record, triples, pairs) & removed, default=None):
                raise Conflict(
                    f"{record} depends on {target}, which the same commit removes",
                    iris=tuple(sorted((record, target))),
                )

    async def _refusing_among(self, roots: list[str]) -> list[str]:
        """The ``roots`` (sorted) that are stored with a refusing class."""
        refusing = {str(c) for c in self._refusing}
        heads = await self._session.heads(roots)
        return [h.head_iri for h in heads if refusing & set(h.head_types)]

    async def _still_referenced(self) -> InUse | None:
        """The refusal for the removed roots of a refusing class that another aggregate refers to now,
        or ``None``: the rows of the first such root go to ``removals``, those of a referrer this
        transaction removes left out (PD-4)."""
        session = self._session
        removals = session._removals
        if removals is None or not removals.refusing:
            return None
        removed = set(self._removed_graphs().values())
        referenced: dict[str, list[ReferrerRow]] = {}
        for root in await self._refusing_among(sorted(removed)):
            rows = [r for r in await session.referrer_rows(root) if r.referrer not in removed]
            if rows:
                referenced[root] = rows
        if not referenced:
            return None
        roots = tuple(referenced)  # in IRI order
        refusal = await removals.in_use(roots, roots[0], referenced[roots[0]], self._readable)
        return self._veil_in_use(refusal)

    async def _claims_held(self) -> list[KeyClaim]:
        """The claims of the transaction that another aggregate holds now (PD-9)."""
        session = self._session
        text = diagnosis(self._key_claims, session._registry, self._excluded())
        return held(self._key_claims, await session._store.query(session._database, text))

    async def _versions_found(self) -> dict[URIRef, str | None]:
        """The version each graph of the transaction holds now, ``None`` for a graph with none."""
        session = self._session
        text = fill(
            READ_VERSIONS,
            graphs=join(
                term(graph)
                for graph in {**self._roots, **self._required, **self._relied, **self._wholes}
            ),
            p_version=term(v.VERSION),
        )
        rows = [
            r
            for r in await session._store.query(session._database, text)
            if isinstance(r, ResultRow)
        ]
        return {URIRef(r.g): None if r.version is None else str(r.version) for r in rows}

    def _refused(self, graph: URIRef, found: str | None) -> str | None:
        """Why the graph, found at ``found``, refuses the change as it was read, in words about its
        root (PD-20a); None if it does not."""
        root, read_at = self._roots[graph], self._read_at[graph]
        if read_at is None:
            return None if found is None else f"{root} already exists"
        return None if found == read_at else changed_text(root, found)

    def _reasons(self, found: dict[URIRef, str | None]) -> dict[str, str]:
        """Root -> why the commit was refused for it, in the order of the sorted roots: the changes
        that no longer fit, and the required graphs that have no version now."""
        reasons = {}
        for graph in sorted(self._roots, key=self._roots.__getitem__):
            if (reason := self._refused(graph, found.get(graph))) is not None:
                root = self._roots[graph]
                if whole := self._cascaded.get(root):  # never name the part (PD-10)
                    root, reason = whole, f"a part of {whole} changed since the delete read it"
                reasons[root] = reason
        for graph, root in self._required.items():
            if found.get(graph) is None:
                reasons[root] = f"{root} was removed by someone else since it was read"
        for graph, (root, version) in self._relied.items():
            if (now := found.get(graph)) != version:
                reasons[root] = changed_text(root, now)
        return dict(sorted(reasons.items()))

    async def _taken_activity(self) -> str | None:
        """The IRI of this commit's served activity if the provenance graph holds it already (PD-8)."""
        session, served = self._session, self._served
        if served is None or not session._record_activities:
            return None
        placed = self._placed_activity()
        taken = await session._ask(
            ID_TAKEN, provenance=term(session._provenance), id=term(URIRef(placed))
        )
        return placed if taken else None

    async def _refused_by_store(self) -> Conflict | None:
        """The refusal no version explains, in the order of PD-4: a key another aggregate holds, a
        removed root still referenced, an activity IRI already taken; none if there is no such cause."""
        if self._key_claims and (held := await self._claims_held()):
            return key_conflict(held, within_commit=False)
        if (refusal := await self._still_referenced()) is not None:
            return refusal
        if taken := await self._taken_activity():
            return Conflict(f"the activity {taken} already exists")
        return None

    async def _refuse_gone_wholes(self, found: dict[URIRef, str | None]) -> None:
        """A whole a part relies on that has no version now, or is of no whole class, is
        ``NotFound``: a retry cannot succeed (PD-11)."""
        session = self._session
        for graph, (part, whole) in sorted(self._wholes.items(), key=lambda item: item[1][1]):
            link = self._parts[part][1]
            if found.get(graph) is None or not await session._asked(
                whole_ask(graph, URIRef(whole), link)
            ):
                raise NotFound(f"{whole} does not exist or is not of a class a part may depend on")

    async def _refuse_late_parts(self) -> None:
        """A part written since discovery under a removed root: ``Conflict`` naming the root (PD-11)."""
        session = self._session
        removed = sorted(self._removed_graphs())
        for root, named in sorted(self._unlated.items()):
            ask = no_late_part_ask(URIRef(root), removed, session._dependence, session._registry)
            if not await session._asked(ask):
                raise Conflict(
                    f"a part of {named} was added since its parts were read; retry", iris=(named,)
                )

    async def _diagnose(self) -> None:
        """The confirmation failed: either nothing was written, or the commit applied and another
        writer changed a graph before the ``ASK``. Returns in the second case, else raises (PD-4)."""
        found = await self._versions_found()
        if any(found.get(graph) == token for graph, token in self._wrote.items()):
            return  # all or nothing: the commit applied, and a later writer changed some graph
        await self._refuse_gone_wholes(found)
        await self._refuse_late_parts()
        reasons = self._reasons(found)
        if not reasons and (refusal := await self._refused_by_store()) is not None:
            raise refusal
        raise Conflict(
            "; ".join(reasons.values())
            or "the commit lost a race with another writer; read again and retry",
            iris=tuple(reasons),
        )


def changed_text(root: str, found: str | None) -> str:
    """Why a write read at an older version is refused for ``root``, which now has version ``found`` (none: removed)."""
    who = "changed" if found is not None else "removed"
    return f"{root} was {who} by someone else since it was read"


def _items(name: str, value: object) -> list[object]:
    """The values a filter asks for: a list or tuple gives its items; a ``None`` asks for absence and stands alone."""
    items = list(value) if isinstance(value, list | tuple) else [value]
    if not items:
        raise ValueError(f"{name} is an empty list; give at least one value or leave it out")
    if isinstance(value, list | tuple) and None in items:
        raise ValueError(f"None cannot be combined with values for {name}")
    return items


def _filters(equals: dict[str, object]) -> list[Filter]:
    """One filter per value; a list or tuple gives one per item.

    A ``Contains`` item gives a filter that matches a substring, ignoring case; any other item
    gives one that matches the value.
    """
    return [_filter(name, item) for name, value in equals.items() for item in _items(name, value)]


def _filter(name: str, item: object) -> Filter:
    if item is None:
        return Filter(slot=name, value="", absent=True)
    if isinstance(item, Contains):
        return Filter(slot=name, value=item.text, contains=True)
    return Filter(slot=name, value=_text(item))


def _text(value: object) -> str:
    """The RDF lexical form of a value (the mapper's); an enum gives its value."""
    return value.value if isinstance(value, Enum) else str(Literal(value))


@asynccontextmanager
async def open_session(
    store: Store,
    *,
    database: str,
    tenant_iri: str,
    principal: Principal,
    clock: Clock = utc_now,
    iris: Iris = DEFAULT_IRIS,
    listings: Listings | None = None,
    keys: Sequence[AggregateKey] = (),
    guards: WriteGuard | None = None,
    dependents: Dependents = (),
    refused_types: frozenset[URIRef] = frozenset(),
    allowed_types: frozenset[URIRef] | None = None,
    record_activities: bool = True,
    on_commit: OnCommit | None = None,
    removals: RemovalRefusal | None = None,
    may_read: Callable[[str], bool] | None = None,
    dependence: Sequence[DependenceLink] = (),
    limits: LimitSettings | None = None,
) -> AsyncIterator[Session]:
    """Open a session on the tenant database ``database`` for ``principal``; ``iris`` is the IRI policy
    (default: the default policy); ``listings`` lets the session ``find`` aggregates.

    ``keys`` are the keys across aggregates the commits enforce (``schema_structure.aggregate_keys``
    of the schema). With none, no key is enforced: a consumer opening sessions itself passes them.
    ``guards`` vet each add and replace (none: nothing is checked). ``dependents`` are the
    ``(class IRI, predicate)`` pairs whose records a remove drops with the aggregate they point at
    (none: a remove drops only the aggregate). A root typed with one of ``refused_types``, or with
    none of ``allowed_types`` when that is set, is refused (app-level-data PD-6).
    ``record_activities`` stores one activity per commit in the provenance graph; ``on_commit`` is
    awaited with the completed activity and the session after each commit, and its failure is logged
    (message-bus PD-9, PD-10). A hook that commits on the session it was given is called again for
    that commit. ``removals`` names the classes whose roots a removal refuses while another aggregate
    refers to them and builds the ``InUse`` (none: no removal is refused for it, as for ``keys``).
    ``may_read`` tells whether the principal may read an aggregate IRI; the session keeps it, exposes
    it as ``Session.may_read`` and checks nothing with it (aggregate-validators PD-4).
    ``dependence`` are the links of dependence (``schema_structure.dependence_links``) and
    ``limits`` the central limits, whose ``max_roots`` bounds the roots of one commit (default: a
    fresh ``LimitSettings``).
    """
    yield Session(
        store,
        database=database,
        tenant_iri=tenant_iri,
        principal=principal,
        clock=clock,
        iris=iris,
        listings=listings,
        keys=keys,
        guards=guards,
        dependents=dependents,
        refused_types=refused_types,
        allowed_types=allowed_types,
        record_activities=record_activities,
        on_commit=on_commit,
        removals=removals,
        may_read=may_read,
        dependence=dependence,
        limits=limits,
    )
