"""The session's outbox: the activities of the provenance graph and their relay marks (split-the-session D-1).

``Outbox`` is built by ``Session`` with the scope and is its public ``outbox``.
"""

from datetime import UTC, datetime, timedelta

from rdflib import Graph, Literal, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.sparql import SparqlTerm, count, fill, fragment, term, term_list
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.persistence.services.write_request import ID_TAKEN
from rdf_persistence.provenance.services.activity_ids import is_activity_id
from rdf_persistence.schema.services import vocabulary as v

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
# One page of the activities that generated or invalidated a version of $entity, oldest start first (an
# unbound start sorts first), ties by IRI: the inner query pages, the outer takes each selected activity's
# own statements and its parts', as READ_ACTIVITIES does. The outer result is unordered (model-extension D-6).
READ_HISTORY = """
SELECT DISTINCT ?activity ?s ?p ?o WHERE {
  GRAPH $provenance {
    { SELECT DISTINCT ?activity ?start WHERE {
        ?activity ($generation|$invalidation) ?of_part . ?of_part $p_entity $entity .
        OPTIONAL { ?activity $started ?start }
      } ORDER BY ?start ?activity LIMIT $limit OFFSET $offset }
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


def _grouped(
    rows: list[ResultRow], mark: str | None = None
) -> tuple[dict[str, Graph], dict[str, object]]:
    """The rows' triples ``(s, p, o)`` per ``activity``, and the value of each activity's column
    ``mark`` (none when ``mark`` is none)."""
    graphs: dict[str, Graph] = {}
    marks: dict[str, object] = {}
    for row in rows:
        graphs.setdefault(str(row.activity), Graph()).add((row.s, row.p, row.o))
        if mark is not None:
            marks[str(row.activity)] = Literal(row[mark]).toPython()
    return graphs, marks


def _mark_key(mark: object, iri: str) -> tuple[int, datetime, str]:
    """Total sort key of a pending mark: a zoned time by its value, any other mark (a string, a
    naive time) after every valid one, so one bad mark never stalls the relay of a database."""
    if isinstance(mark, datetime) and mark.tzinfo is not None:
        return (0, mark, iri)
    return (1, datetime.min.replace(tzinfo=UTC), iri)


class Outbox:
    """The activities of the provenance graph: read them, mark them relayed or failed."""

    def __init__(self, scope: SessionScope) -> None:
        self._scope = scope

    async def activities(
        self, type_iri: URIRef, predicate: URIRef, obj: URIRef, *, entity: URIRef | None = None
    ) -> dict[str, Graph]:
        """The activities typed ``type_iri`` that have the statement ``(activity, predicate, obj)``.

        With ``entity``, only those with a generation of that entity. Each comes with all its own
        statements and those of its generations and invalidations, one ``Graph`` per activity,
        keyed by its IRI.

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
            provenance=term(self._scope.provenance),
            type=term(type_iri),
            predicate=term(predicate),
            object=term(obj),
            of_entity=of_entity,
            generation=term(v.HAS_GENERATION),
            invalidation=term(v.HAS_INVALIDATION),
            plumbing=term_list(v.RELAY_PLUMBING),
        )
        graphs, _ = _grouped(await self._scope.rows(text))
        return graphs

    async def history(self, iri: str, *, limit: int, offset: int) -> tuple[dict[str, Graph], int]:
        """One page of the activities that generated or invalidated a version of ``iri`` (oldest
        first by start time, then IRI, as selected), and how many the page selected. No access is
        checked.

        The graphs are keyed by activity IRI and unordered (the caller orders them), each with its
        own statements and those of its generations and invalidations, the relay plumbing left out.

        Raises:
            SparqlError: ``iri`` could change the meaning of the query.
            DatabaseGone: The tenant database does not exist.
        """
        text = fill(
            READ_HISTORY,
            provenance=term(self._scope.provenance),
            entity=term(URIRef(iri)),
            p_entity=term(v.ENTITY),
            started=term(v.ACTIVITY_STARTED),
            limit=count(limit),
            offset=count(offset),
            generation=term(v.HAS_GENERATION),
            invalidation=term(v.HAS_INVALIDATION),
            plumbing=term_list(v.RELAY_PLUMBING),
        )
        graphs, _ = _grouped(await self._scope.rows(text))
        return graphs, len(graphs)

    async def pending_activities(self) -> list[tuple[str, Graph]]:
        """The activities that wait to be relayed, by ``pendingSince`` and then by IRI.

        Each comes with its own statements and those of its parts, the relay plumbing left out.
        No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        text = fill(
            READ_PENDING,
            provenance=term(self._scope.provenance),
            pending_since=term(v.PENDING_SINCE),
            generation=term(v.HAS_GENERATION),
            invalidation=term(v.HAS_INVALIDATION),
            plumbing=term_list(v.RELAY_PLUMBING),
        )
        graphs, since = _grouped(await self._scope.rows(text), "since")
        return [(iri, graphs[iri]) for iri in sorted(graphs, key=lambda i: _mark_key(since[i], i))]

    async def relayed_since(
        self, iri: str, window: timedelta, now: datetime
    ) -> list[tuple[str, Graph]] | None:
        """The activities relayed no earlier than ``iri`` and no earlier than ``now - window``.

        ``iri`` itself is left out. Each comes with its own statements and those of its parts (the
        relay plumbing left out), by ``relayedAt`` and then by IRI; ``None`` when ``iri`` is
        unknown, was never relayed (or its mark is no timestamp), or was relayed before the window.
        No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        named = URIRef(iri)
        marks = [
            Literal(row.at).toPython()
            for row in await self._scope.rows(
                fill(
                    READ_RELAYED_AT,
                    provenance=term(self._scope.provenance),
                    id=term(named),
                    relayed_at=term(v.RELAYED_AT),
                ),
            )
        ]
        at = marks[0] if marks else None
        if not isinstance(at, datetime) or at.tzinfo is None or at < now - window:
            return None
        text = fill(
            READ_RELAYED,
            provenance=term(self._scope.provenance),
            id=term(named),
            relayed_at=term(v.RELAYED_AT),
            since=term(Literal(at)),
            generation=term(v.HAS_GENERATION),
            invalidation=term(v.HAS_INVALIDATION),
            plumbing=term_list(v.RELAY_PLUMBING),
        )
        graphs, relayed = _grouped(await self._scope.rows(text), "at")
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
        """Replace the pending mark of ``iri`` by ``mark``."""
        text = fill(
            MARK_ACTIVITY,
            provenance=term(self._scope.provenance),
            id=term(URIRef(iri)),
            pending_since=term(v.PENDING_SINCE),
            mark=term(mark),
        )
        await self._scope.update(text)

    def activity_iri(self, command_id: str) -> str:
        """The IRI the commit serving the command ``command_id`` records as its activity.

        It is the one of the IRI policy (activity-iri-policy PD-6): the activity template filled
        with the command's UUID.

        Args:
            command_id: A command's ``urn:uuid:`` id, or an activity IRI this tenant's policy minted.

        Raises:
            ValueError: ``command_id`` is neither, for example a foreign activity IRI or another
                tenant's.
        """
        if not (
            is_activity_id(command_id)
            or self._scope.iris.is_activity(self._scope.tenant, command_id)
        ):
            raise ValueError(
                f"{command_id!r} is no activity id of the tenant {self._scope.tenant!r}"
            )
        return str(
            self._scope.iris.activity(
                self._scope.tenant, self._scope.iris.activity_uuid(command_id)
            )
        )

    async def is_recorded(self, activity_iri: str) -> bool:
        """Whether the provenance graph holds a statement about ``activity_iri``.

        One cheap ``ASK`` that also shows the tenant database is there and the store answers.
        No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        return await self._scope.ask(
            ID_TAKEN, provenance=term(self._scope.provenance), id=term(URIRef(activity_iri))
        )
