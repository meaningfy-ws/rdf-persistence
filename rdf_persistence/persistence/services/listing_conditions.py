"""The conditions of a listing plan and the patterns that render them (PD-15, listing-queries).

``Listings`` builds the conditions of a plan; this module turns them into the query patterns. The
listing, ``Session.matches`` and the commit guard all render through ``condition_patterns``, so they
agree. ``listing`` re-exports ``condition_pairs`` and ``condition_patterns``, their old home.
"""

from collections.abc import Iterable

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.sparql import SparqlTerm, fragment, join, term, term_list
from rdf_persistence.core.domain.sparql_patterns import (
    contains_patterns,
    match_patterns,
    no_value_patterns,
)
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX
from rdf_persistence.persistence.services.any_of_patterns import nested_hops
from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition


def make_condition(
    predicate: URIRef, value: URIRef | Literal, via: list[str] | None = None
) -> Condition:
    """The condition that the aggregate has ``predicate`` with ``value`` (through ``via``), as the plan keeps it."""
    if isinstance(value, URIRef):
        return Condition(predicate=str(predicate), value=str(value), reference=True, via=via)
    datatype = str(value.datatype) if value.datatype else None
    return Condition(predicate=str(predicate), value=str(value), datatype=datatype, via=via)


def _term(condition: Condition) -> URIRef | Literal:
    if condition.reference:
        return URIRef(condition.value)
    return Literal(
        condition.value, datatype=URIRef(condition.datatype) if condition.datatype else None
    )


def condition_pairs(conditions: Iterable[Condition]) -> list[tuple[URIRef, URIRef | Literal]]:
    """The ``(predicate, value)`` each condition of a plan asks for: equality conditions only; use ``condition_patterns``."""
    return [(URIRef(c.predicate), _term(c)) for c in conditions]


def _path_patterns(variable: str, n: int, condition: Condition, hidden: list[URIRef]) -> SparqlTerm:
    """One path condition, the ``n``-th of its plan: its hops nested in one ``FILTER EXISTS`` (D-2).

    Hop ``j`` (from 1) binds ``?{variable}_p{n}_{j}``; the condition's own statement is tested on the last.
    """
    via = [URIRef(predicate) for predicate in condition.via or []]
    last = f"{variable}_p{n}_{len(via)}"
    if condition.contains:
        # not ``contains_patterns``: alone in a hop's GRAPH, Fuseki matches its EXISTS on any aggregate
        patterns = fragment(
            f"?{last} $predicate ?{last}_c0 . "
            f"FILTER (CONTAINS(LCASE(STR(?{last}_c0)), LCASE($text)))",
            predicate=term(URIRef(condition.predicate)),
            text=term(Literal(condition.value)),
        )
    else:
        patterns = match_patterns(last, condition_pairs([condition]))
    patterns = nested_hops(variable, f"{variable}_p{n}", via, hidden, patterns)
    return SparqlTerm(f"FILTER EXISTS {{ {patterns} }}")


def condition_patterns(
    variable: str, conditions: Iterable[Condition], hidden: Iterable[str] = ()
) -> SparqlTerm:
    """The patterns that hold every condition of a plan on ``?variable``: the one renderer of conditions.

    An equality condition is a ``?variable <predicate> <value> .`` triple pattern; a contains condition
    is a ``FILTER EXISTS`` on a value of the predicate holding its text, ignoring case; an absent
    condition is a ``FILTER NOT EXISTS`` on a value of the predicate (``no_value_patterns``). A condition
    with a ``via`` crosses references: its hops nest in one ``FILTER EXISTS``, one row per root, and each
    hop leaves out the ``hidden`` graphs; a condition set with no path never reads ``hidden``. The
    listing, ``Session.matches`` and the commit guard all render through it, so they agree.
    """
    conditions = list(conditions)
    hidden_graphs = [URIRef(graph) for graph in hidden]
    paths = [c for c in conditions if c.via]
    return _joined(
        _root_patterns(variable, [c for c in conditions if not c.via]),
        *(_path_patterns(variable, n, c, hidden_graphs) for n, c in enumerate(paths)),
    )


def own_graph_shown(hidden: Iterable[str]) -> SparqlTerm:
    """The filter that keeps a ``?root`` whose own graph is not hidden, whatever graph it was found in."""
    return fragment(
        "FILTER (IRI(CONCAT(STR(?root), $suffix)) NOT IN ($hidden))",
        suffix=term(Literal(GRAPH_SUFFIX)),
        hidden=term_list(map(URIRef, hidden)),
    )


def _joined(*parts: SparqlTerm) -> SparqlTerm:
    """The non-empty ``parts``, joined."""
    return join(part for part in parts if part)


def _root_patterns(variable: str, conditions: list[Condition]) -> SparqlTerm:
    """The conditions on the listed aggregate itself: equal, then contains, then absent."""
    equal = condition_pairs(c for c in conditions if not c.contains and not c.absent)
    containing = [(URIRef(c.predicate), Literal(c.value)) for c in conditions if c.contains]
    absent = [URIRef(c.predicate) for c in conditions if c.absent]
    return _joined(
        match_patterns(variable, equal),
        contains_patterns(variable, containing),
        no_value_patterns(variable, absent),
    )
