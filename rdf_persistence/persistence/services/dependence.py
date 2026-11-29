"""The pure SPARQL fragments of dependence: a part's pointer, the whole guard, the discovery query
and the no-late-part guard (dependent-aggregates PD-3, PD-6, PD-7).

A part is an aggregate with a pointer to its whole (``DependenceLink``). Nothing here reads or
writes a store: each function returns text filled with ``term``s, or a value parsed from a
solution; ``Transaction`` and ``Session`` own the calls, as they do for ``referrers``. A guard's
variables end in its index ``n`` in the request, so several guards never join.
"""

from collections.abc import Iterable, Sequence

from rdflib import URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.generated.rp_core import DependenceLink, RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    Triple,
    count,
    fill,
    fragment,
    join,
    term,
    term_list,
)
from rdf_persistence.schema.services import vocabulary as v

# The whole exists (its graph holds a version) and is of a whole class when the request is
# applied (PD-3). Its variables end in $n, so guards never join.
_WHOLE_GUARD = (
    "GRAPH $graph { $graph $p_version ?wv$n . $whole a ?wt$n FILTER (?wt$n IN ($classes)) }"
)
# One level of the cascade: the parts of $wholes, one row per part (a part of two classes gives its
# first, so LIMIT counts parts, D-10), each with its class and version (PD-6). The
# link pairs come first, so a store starts from the pointer triples.
_DISCOVERY = """
SELECT (MIN(?w) AS ?whole) ?part (MIN(?t) AS ?type) ?version WHERE {
  VALUES ?w { $wholes }  VALUES (?t ?pointer) { $links }
  GRAPH ?g { ?part ?pointer ?w ; a ?t . ?g $p_version ?version }
  GRAPH $registry { ?g $p_kind $aggregate ; $p_owned_by ?part }
} GROUP BY ?part ?version ORDER BY ?part LIMIT $limit
"""
# No aggregate of a part class points to any of $roots from a graph this request does not remove
# (PD-7): one guard for all the roots, so the request grows linearly with them (D-11).
_NO_LATE_PART = """
FILTER NOT EXISTS {
  VALUES (?lt$n ?lp$n) { $links }  VALUES ?lroot$n { $roots }
  GRAPH ?lg$n { ?lpart$n ?lp$n ?lroot$n ; a ?lt$n }
  GRAPH $registry { ?lg$n $p_kind $aggregate ; $p_owned_by ?lpart$n }
  FILTER (?lg$n NOT IN ($removed))
}
"""
# The diagnosis of a late part: the roots with a part outside the removed graphs, one plain join (PD-2
# of session-and-converter-structure); the guard above is not reused, for it binds the roots in an
# inner VALUES, a corner where stores differ.
_LATE_PART_ROOTS = """
SELECT DISTINCT ?root WHERE {
  VALUES ?root { $roots }  VALUES (?lt ?lp) { $links }
  GRAPH ?lg { ?lpart ?lp ?root ; a ?lt }
  GRAPH $registry { ?lg $p_kind $aggregate ; $p_owned_by ?lpart }
  FILTER (?lg NOT IN ($removed))
}
"""
# The diagnosis of a gone whole: the wholes that hold a version and a whole class (PD-2).
_HOLDING_WHOLES = """
SELECT DISTINCT ?whole WHERE {
  VALUES (?g ?whole ?t) { $rows }
  GRAPH ?g { ?g $p_version ?v . ?whole a ?t }
}
"""


def pointer_of(part: str, triples: Iterable[Triple], link: DependenceLink) -> URIRef:
    """The whole the part ``part`` points to, read from its ``triples`` (PD-3).

    Raises:
        InvalidBody: The part has no value or several for the pointer, the value is not an IRI,
            or it is the part's own IRI (A-7). The message names the part only.
    """
    own, pointer = URIRef(part), URIRef(link.pointer)
    values = {o for s, p, o in triples if s == own and p == pointer}
    if len(values) != 1:
        raise InvalidBody(f"{part} needs exactly one value for {link.pointer}, not {len(values)}")
    (whole,) = values
    if not isinstance(whole, URIRef):
        raise InvalidBody(f"the value of {link.pointer} on {part} is not an IRI")
    if whole == own:
        raise InvalidBody(f"{part} cannot depend on itself")
    return whole


def link_of(types: Iterable[object], links: Sequence[DependenceLink]) -> DependenceLink | None:
    """The first of ``links`` whose part classes include one of ``types``, or ``None``: the
    aggregate is no part."""
    classes = {str(t) for t in types}
    return next((link for link in links if classes & set(link.part_classes)), None)


def whole_guard(whole_graph: URIRef, whole: URIRef, link: DependenceLink, n: int) -> SparqlTerm:
    """The guard of the part's request: ``whole`` holds a version in ``whole_graph`` and is of one
    of the link's whole classes (PD-3). Its variables end in ``n``, the guard's index."""
    return fragment(
        _WHOLE_GUARD,
        graph=term(whole_graph),
        p_version=term(v.VERSION),
        whole=term(whole),
        classes=term_list(URIRef(c) for c in sorted(link.whole_classes)),
        n=count(n),
    )


def link_pairs(links: Sequence[DependenceLink]) -> SparqlTerm:
    """The rows of a ``VALUES (?class ?pointer)`` list: one per part class of each link, sorted."""
    pairs = sorted({(c, link.pointer) for link in links for c in link.part_classes})
    return join(
        fragment("($cls $pointer)", cls=term(URIRef(c)), pointer=term(URIRef(p))) for c, p in pairs
    )


def discovery_query(
    wholes: Iterable[URIRef], links: Sequence[DependenceLink], registry: URIRef, limit: int
) -> str:
    """The query of one level of discovery: the parts of ``wholes`` as rows of ``?whole ?part ?type
    ?version`` (PD-6), at most ``limit + 1`` of them, so the caller sees the limit passed.

    Raises:
        SparqlError: A whole or a link is not a safe IRI, or ``limit`` is not a count.
    """
    return fill(
        _DISCOVERY,
        wholes=join(term(w) for w in sorted(set(wholes))),
        links=link_pairs(links),
        p_version=term(v.VERSION),
        registry=term(registry),
        p_kind=term(v.REGISTRY_KIND),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        p_owned_by=term(v.REGISTRY_OWNED_BY),
        limit=count(limit + 1),
    )


def discovered(row: ResultRow) -> tuple[str, str, str, str]:
    """One solution of the discovery query as ``(whole, part, type, version)``; a version is a
    token (a UUID), not a number."""
    return (str(row.whole), str(row.part), str(row.type), str(row.version))


def whole_ask(whole_graph: URIRef, whole: URIRef, link: DependenceLink) -> str:
    """The question whether ``whole`` exists and is of a whole class now: the guard as an ``ASK``."""
    return fill("ASK { $guard }", guard=whole_guard(whole_graph, whole, link, 0))


def no_late_part_ask(
    root: URIRef, removed: Iterable[URIRef], links: Sequence[DependenceLink], registry: URIRef
) -> str:
    """The question whether no part of ``root`` outside ``removed`` is stored now (true: none)."""
    return fill("ASK { $guard }", guard=no_late_part_guard([root], removed, links, registry, 0))


def late_part_roots_query(
    roots: Iterable[URIRef],
    removed: Iterable[URIRef],
    links: Sequence[DependenceLink],
    registry: URIRef,
) -> str:
    """The diagnosis of a refused delete: the ``?root`` among ``roots`` that has a part outside
    ``removed``, one ``SELECT`` for all the roots (session-and-converter-structure PD-2). A plain
    join: the caller chooses the root to name."""
    return fill(
        _LATE_PART_ROOTS,
        roots=join(term(r) for r in sorted(set(roots))),
        links=link_pairs(links),
        registry=term(registry),
        p_kind=term(v.REGISTRY_KIND),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        p_owned_by=term(v.REGISTRY_OWNED_BY),
        removed=term_list(sorted(set(removed))),
    )


def holding_wholes_query(pairs: Iterable[tuple[URIRef, URIRef, DependenceLink]]) -> str:
    """The diagnosis of a gone whole: the ``?whole`` among ``pairs`` (whole graph, whole, link) that
    holds a version and is of a whole class of its link, one ``SELECT`` for all of them (PD-2)."""
    rows = sorted(
        {(g, w, c) for g, w, link in pairs for c in link.whole_classes}, key=lambda row: str(row)
    )
    return fill(
        _HOLDING_WHOLES,
        rows=join(
            fragment("($g $whole $t)", g=term(g), whole=term(w), t=term(URIRef(c)))
            for g, w, c in rows
        ),
        p_version=term(v.VERSION),
    )


def no_late_part_guard(
    roots: Iterable[URIRef],
    removed: Iterable[URIRef],
    links: Sequence[DependenceLink],
    registry: URIRef,
    n: int,
) -> SparqlTerm:
    """The guard of a delete for ``roots``: no aggregate of a part class points to one of them from
    a graph outside ``removed`` (the graphs the request drops), i.e. no part was written after
    discovery (PD-7). One guard serves every root, so its size is linear in the roots and the
    graphs (D-11). Its variables end in ``n``, the guard's index."""
    return fragment(
        _NO_LATE_PART,
        links=link_pairs(links),
        roots=join(term(r) for r in sorted(set(roots))),
        registry=term(registry),
        p_kind=term(v.REGISTRY_KIND),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        p_owned_by=term(v.REGISTRY_OWNED_BY),
        removed=term_list(sorted(set(removed))),
        n=count(n),
    )
