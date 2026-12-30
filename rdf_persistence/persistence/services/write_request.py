"""The text of a session's update request: its templates, the guards and operations of an add, a
replace and a remove, and the registry entries a commit writes (PD-2, PD-5)."""

from collections.abc import Iterable, Sequence

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.generated.rp_core import CommitMarker, RegistryEntry, RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    Triple,
    count,
    fill,
    fill_terms,
    fragment,
    join,
    term,
    term_list,
    triples_block,
)
from rdf_persistence.iris.domain.layout import COMMENT_ACTIVITIES_SUFFIX
from rdf_persistence.persistence.services.referrers import DependentRecords, pair_values
from rdf_persistence.persistence.services.stored_triples import (
    commit_marker_triples,
    registry_triples,
)
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.generated.templates.rp_schema_templates import OwnerTerms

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
MARKED = "GRAPH $registry { $marker a $commit_marker }"
# The commit's activity (message-bus PD-6, PD-8, D-5 a): one more marked operation of the request,
# the guard that no statement is made of its IRI yet, what confirms it is stored, and the question
# about an IRI that is taken.
# Each half of the record has a block, empty or a whole GRAPH; the pending mark goes to its home graph
# (comment-activity-graph D-4).
RECORD = (
    "INSERT { $kept_block $apart_block GRAPH $home { $id $pending_since ?now } } "
    "WHERE { $marked BIND (NOW() AS ?now) }"
)
# The two graphs a record may be in: the provenance graph and the comment activity graph beside it
# (comment-activity-graph D-4).
_IN_RECORDS = f'FILTER (?home IN ($provenance, IRI(CONCAT(STR($provenance), "{COMMENT_ACTIVITIES_SUFFIX}"))))'  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant COMMENT_ACTIVITIES_SUFFIX; $provenance is filled by fill() from term()
ID_FREE = f"FILTER NOT EXISTS {{ GRAPH ?home {{ $id ?taken_p ?taken_o }} {_IN_RECORDS} }}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant _IN_RECORDS; $id is filled by fill() from term()
RECORDED = f"GRAPH ?home {{ $id a $activity_class }} {_IN_RECORDS}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant _IN_RECORDS; $names are filled by fill() from term()
# no stored aggregate graph outside ``$written`` holds a root of ``$cls`` stating ``$statements``;
# the variables end in ``$n``, the guard's index, so two guards of one request do not join (PD-12)
NO_HOLDER = """
FILTER NOT EXISTS {
  GRAPH ?g$n { ?holder$n a $cls . $statements }
  GRAPH $registry { ?g$n $p_kind $aggregate ; $p_owned_by ?holder$n }
  FILTER (?g$n NOT IN ($written))
}
"""
ID_TAKEN = f"ASK {{ GRAPH ?home {{ $id ?p ?o }} {_IN_RECORDS} }}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant _IN_RECORDS; $id is filled by fill() from term()
_LOADED_ENTRY = "GRAPH $registry { ?lg $p_owned_by $root ; $p_kind $loaded }"
_DROP_LOADED = """
DELETE {{ GRAPH ?lg {{ ?ls ?lp ?lo }} }}
WHERE {{ {marked} {entry} {unless} GRAPH ?lg {{ ?ls ?lp ?lo }} }}
"""
_DROP_ENTRIES = (
    f"DELETE {{ GRAPH $registry {{ ?e ?ep ?eo }} }} "
    f"WHERE {{ {MARKED} GRAPH $registry {{ ?e $p_owned_by $root ; ?ep ?eo }} }}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant MARKED; $names are filled by fill() from term()
)
_DROP_GRAPH = f"DELETE {{ GRAPH $graph {{ ?s ?p ?o }} }} WHERE {{ {MARKED} GRAPH $graph {{ ?s ?p ?o }} }}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant MARKED; $names are filled by fill() from term()
# The old version triple stays until the last operation, as it did when each operation was guarded.
_DROP_GRAPH_BUT_VERSION = (
    "DELETE { GRAPH $graph { ?s ?p ?o } } "
    f"WHERE {{ {MARKED} GRAPH $graph {{ ?s ?p ?o }} FILTER (!(?s = $graph && ?p = $p_version)) }}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant MARKED; $names are filled by fill() from term()
)
_WRITE_NEW = f"INSERT {{ GRAPH $graph {{ $triples }} GRAPH $registry {{ $entries }} }} WHERE {{ {MARKED} }}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant MARKED; $triples and $entries come from triples_block(), which escapes each term
_DROP_OLD_VERSION = f"DELETE {{ GRAPH $graph {{ $graph $p_version $old }} }} WHERE {{ {MARKED} }}"  # nosemgrep: mfy-sparql-built-from-strings -- interpolates only the constant MARKED; $names are filled by fill() from term()
_DROP_UNLISTED = _DROP_LOADED.format(
    marked=MARKED,
    entry=_LOADED_ENTRY,
    unless="FILTER (?lg NOT IN ($kept))",  # nosemgrep: mfy-sparql-built-from-strings -- constants MARKED, _LOADED_ENTRY and a literal filter; $kept is filled from term_list()
)
_DROP_ALL_LOADED = _DROP_LOADED.format(marked=MARKED, entry=_LOADED_ENTRY, unless="")
REPLACE = ";\n".join(
    (_DROP_UNLISTED, _DROP_ENTRIES, _DROP_GRAPH_BUT_VERSION, _WRITE_NEW, _DROP_OLD_VERSION)
)
# Also empties the loaded graphs the root owns: they are part of the aggregate.
REMOVE = ";\n".join((_DROP_ALL_LOADED, _DROP_ENTRIES, _DROP_GRAPH))
# The records that depend on the removed root (a comment's target, PD-15): the graph and the registry
# entry of each registered aggregate whose root has one of the types $pairs with that link to $root.
# One operation whatever their number, and no version guard of theirs: they are never edited. It
# starts from the link to $root, so a tenant with no comment costs next to nothing (PD-30 item 6).
# Formatted below, as _DROP_LOADED is: a comment inside an f-string's lines would be query text. The
# one Python interpolation is the constant MARKED; each $name is filled by fill_terms() from term().
_DEPENDENT_RECORDS = """
DELETE {{ GRAPH ?d {{ ?s ?p ?o }} GRAPH $registry {{ ?d ?ep ?eo }} }}
WHERE {{ {marked}
  VALUES (?type ?link) {{ $pairs }}
  GRAPH ?d {{ ?c ?link $root ; a ?type }}
  GRAPH $registry {{ ?d $p_kind $aggregate ; $p_owned_by ?c }}
  {{ GRAPH ?d {{ ?s ?p ?o }} }} UNION {{ GRAPH $registry {{ ?d ?ep ?eo }} }} }}
"""
_DROP_DEPENDENT_RECORDS = _DEPENDENT_RECORDS.format(marked=MARKED)
# What the transaction wrote, in one ASK (PD-3), and which graph holds what, for the diagnosis (PD-4).
CONFIRM = "ASK { $patterns }"
# The same as a guard of a transaction: its variables carry $n, the guard's index in the transaction,
# so the guards never join.
PRESENT = "GRAPH $graph { $graph $p_version ?held$n }"
MATCH_GUARD = "GRAPH $graph { ?root$n a $type . $patterns FILTER (?root$n = $iri) }"
READ_VERSIONS = (
    "SELECT ?g ?version WHERE { VALUES ?g { $graphs } "
    "OPTIONAL { GRAPH ?g { ?g $p_version ?version } } }"
)


def _entries_block(entries: Iterable[RegistryEntry]) -> SparqlTerm:
    return triples_block(t for entry in entries for t in registry_triples(entry))


def graph_block(graph: URIRef, triples: Sequence[Triple]) -> SparqlTerm:
    """The ``GRAPH`` block of ``triples`` in an insert template; empty for no triple."""
    if not triples:
        return join(())
    return fragment("GRAPH $graph { $triples }", graph=term(graph), triples=triples_block(triples))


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
    guard = absent(graph, number)
    operations = _fill_marked(
        _WRITE_NEW,
        graph,
        registry,
        marker,
        triples=triples_block(triples),
        entries=_entries_block(entries),
    )
    return guard, operations


def absent(graph: URIRef, number: int) -> SparqlTerm:
    """The pattern that holds while ``graph`` has no triple; ``number`` suffixes its variables, so
    the patterns of several changes never join."""
    return fragment(_ABSENT, graph=term(graph), n=count(number))


def at_version(graph: URIRef, version: str) -> SparqlTerm:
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
        template_terms.owner_terms(root),
        p_version=term(v.VERSION),
        old=term(Literal(old_version)),
        kept=term_list(kept),
        triples=triples_block(triples),
        entries=_entries_block(entries),
    )
    return at_version(graph, old_version), operations


def remove_parts(
    graph: URIRef,
    registry: URIRef,
    root: URIRef,
    marker: URIRef,
    old_version: str,
    dependent_records: DependentRecords = (),
) -> tuple[SparqlTerm, str]:
    """The guard (``graph`` is at ``old_version``) and the marked operations that delete a graph and
    every registry entry the root owns, and the ``dependent_records`` that point at the root (none, none)."""
    operations = _fill_marked(REMOVE, graph, registry, marker, template_terms.owner_terms(root))
    if dependent_records:
        operations += ";\n" + fill_terms(
            _DROP_DEPENDENT_RECORDS,
            template_terms.registry_terms(registry),
            marker=term(marker),
            commit_marker=term(v.COMMIT_MARKER),
            root=term(root),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            pairs=pair_values(dependent_records),
        )
    return at_version(graph, old_version), operations


def registry_entries(
    tenant: str, iri: str, graph: URIRef, loaded_graphs: Sequence[URIRef]
) -> list[RegistryEntry]:
    """The registry entries a commit of the root ``iri`` writes: its graph's (unless the root is the
    tenant's, whose graph is meta) and one per graph loaded for it."""
    loaded = [
        RegistryEntry(graph=str(g), kind=RegistryKind.LOADED_GRAPH, owned_by=iri)
        for g in loaded_graphs
    ]
    # as in SessionScope.graph: the root's graph is meta, never listed (DEC-2)
    if str(iri) == tenant:
        return loaded
    return [RegistryEntry(graph=str(graph), kind=RegistryKind.AGGREGATE, owned_by=iri), *loaded]


NEVER_STORED = "stale"  # a version token is a UUID: no graph ever holds this one


def changed_text(root: str, found: str | None) -> str:
    """Why a write read at an older version is refused for ``root``, which now has version ``found`` (none: removed)."""
    who = "changed" if found is not None else "removed"
    return f"{root} was {who} by someone else since it was read"
