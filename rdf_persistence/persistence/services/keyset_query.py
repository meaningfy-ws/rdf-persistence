"""The keyset page of a listing (D-10): its query pieces and the reading of its answer.

A keyset page holds the roots past a position, in the total order of the listing: the sort key, then
the root's own text. The templates and ``keyset_filter`` build the SELECT; ``keys_of`` and
``keyset_split`` read its rows back into the page's roots, its offset, the listing's size and the
position after it. ``SparqlCatalogue`` fills and runs them.
"""

from typing import cast

from rdflib import Literal, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.persistence.services.cursor import key_of, literal_text
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
)
from rdf_persistence.persistence.services.listing_query import MATCHING

# The matches up to a position: those the keyset filter leaves out.
BEFORE = " UNION { SELECT (COUNT(DISTINCT ?root) AS ?before) WHERE { %(keyed)s $before } }"
# Each root with the text it is ordered by, the root's own text last (D-10, D-12).
KEYED_BY_IRI = (
    MATCHING
    + " BIND (STR(?root) AS ?root_key)"  # nosemgrep: mfy-sparql-built-from-strings -- the constant MATCHING and a literal; no value enters here
)
# By a slot: an IRI or a language string sorts by its text, as SPARQL's `<` is no order on them (D-10).
# One key per root, the smallest over all its matching graphs, so a page limits roots, not graphs.
KEYED_BY_SLOT = (
    "{ SELECT ?root "  # nosemgrep: mfy-sparql-built-from-strings -- a literal joined with the constant MATCHING and literals
    "(MIN(?text) AS ?key) "  # nosemgrep: mfy-sparql-built-from-strings -- a literal; nothing is interpolated
    "WHERE { "
    + MATCHING
    + " $sort_value"  # nosemgrep: mfy-sparql-built-from-strings -- a literal; $sort_value is a fragment() whose predicate goes through term()
    # A BIND over no value leaves the text unbound on every store; inside the aggregate the same
    # error would be a bound error-text literal in rdflib (D-43).
    + ' BIND (IF(isIRI(?value), STR(?value), IF(LANG(?value) != "", STR(?value), ?value)) AS ?text) }'  # nosemgrep: mfy-sparql-built-from-strings -- a literal; nothing is interpolated
    # With no match the engine still answers one group with no root, which would join every graph.
    + " GROUP BY ?root HAVING (BOUND(?root)) } BIND (STR(?root) AS ?root_key)"  # nosemgrep: mfy-sparql-built-from-strings -- a literal; nothing is interpolated
)
# A keyset page: the roots past the position, in order, one more than a page to know whether more follow.
# One row per root, without its graphs: a root in two matching graphs fills one place of the page.
KEYSET_PAGE = (
    "SELECT DISTINCT ?root ?key ?root_key WHERE { %(keyed)s $after } "
    "ORDER BY $order LIMIT $limit OFFSET $offset"
)


def keyset_split(
    rows: list[ResultRow], keys: dict[URIRef, Literal | None], plan: ListPlan
) -> tuple[list[URIRef], int, int, KeysetPosition | None]:
    """The roots of a keyset page (D-10), its ``offset``, the listing's ``total`` and the position after it.

    ``keys`` holds the page's roots in the store's order, each with its sort key, one more than
    ``plan.limit`` when more follow; then the position is the one after the page's last root, and
    none otherwise. Past ``plan.after`` the ``offset`` is the number of matches up to the position
    (``plan.offset`` is then not read); without one it is ``plan.offset``.

    Raises:
        StoreUnavailable: The store answered without the count row.
    """
    total = next((int(str(r.total)) for r in rows if r.total is not None), None)
    if total is None:
        raise StoreUnavailable("the store answered a listing page without its count")
    offset = next((int(str(r.before)) for r in rows if r.before is not None), plan.offset)
    roots = list(keys)
    if len(roots) <= plan.limit:
        return roots, offset, total, None
    last = roots[plan.limit - 1]
    return (
        roots[: plan.limit],
        offset,
        total,
        position(last, keys[last], by_slot=plan.sort_by is not None),
    )


def keys_of(rows: list[ResultRow]) -> dict[URIRef, Literal | None]:
    """The roots of a keyset page's ``rows`` in the store's order, each with its sort key."""
    return {
        URIRef(r.root): cast(Literal | None, r.key)  # a key is a text or a native literal
        for r in rows
        if r.root is not None  # the count's rows have no root
    }


def position(root: URIRef, key: Literal | None, *, by_slot: bool) -> KeysetPosition:
    """The position after ``root``, whose sort key is ``key`` (none: it holds no value of the sort slot)."""
    if key is None:
        return KeysetPosition(after_key_absent=by_slot, after_root=str(root))
    return KeysetPosition(after_key=literal_text(key), after_root=str(root))


def keyset_filter(plan: ListPlan) -> str | None:
    """The condition, on ``?key`` and ``?root_key``, that holds for the matches after ``plan.after``; none without a position.

    The total order is the sort key, then the root's text ascending (D-10): no key comes first
    ascending and last descending, as SPARQL orders an unbound variable. Every comparison of the key
    is guarded by ``BOUND``, so the condition never errors and ``!(...)`` counts the matches up to
    the position.
    """
    after = plan.after
    if after is None:
        return None
    later = f"?root_key > {term(Literal(after.after_root))}"
    down = bool(plan.descending)
    if plan.sort_by is None:
        return f"?root_key {'<' if down else '>'} {term(Literal(after.after_root))}"
    key = key_of(after)
    if key is None:
        return f"!BOUND(?key) && {later}" if down else f"(!BOUND(?key) && {later}) || BOUND(?key)"
    if down:
        return f"!BOUND(?key) || ?key < {term(key)} || (?key = {term(key)} && {later})"
    return f"BOUND(?key) && (?key > {term(key)} || (?key = {term(key)} && {later}))"
