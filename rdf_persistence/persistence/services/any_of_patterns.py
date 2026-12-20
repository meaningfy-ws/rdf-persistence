"""The patterns of the any-of conditions of an HTTP listing (listing-queries D-1, D-7).

An any-of condition matches an aggregate that holds any of its values. It is rendered apart from
``condition_patterns``, so a rule, a find and the commit guard (which need every value) never read one.
"""

from collections.abc import Iterable

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.sparql import SparqlTerm, fragment, join, term
from rdf_persistence.core.domain.sparql_patterns import hop_patterns
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX
from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition


def split_any_of(conditions: list[Condition]) -> tuple[list[Condition], list[Condition]]:
    """``conditions`` apart: the ones that need every statement they name, and the any-of ones (D-7)."""
    return [c for c in conditions if not c.any_of], [c for c in conditions if c.any_of]


def _term(condition: Condition, text: str) -> URIRef | Literal:
    """One value of the condition as the store holds it: its reference, or a literal of its datatype."""
    if condition.reference:
        return URIRef(text)
    return Literal(text, datatype=URIRef(condition.datatype) if condition.datatype else None)


def _values(condition: Condition) -> SparqlTerm:
    """The typed terms of the condition's values, as the list of a ``VALUES``."""
    return join(term(_term(condition, text)) for text in condition.any_of or [])


def nested_hops(
    variable: str, prefix: str, via: list[URIRef], hidden: list[URIRef], patterns: SparqlTerm
) -> SparqlTerm:
    """``patterns`` inside the hops of ``via``, hop ``j`` (from 1) binding ``?{prefix}_{j}``; hop 1 starts at ``?{variable}``."""
    for j in range(len(via), 0, -1):
        outer = variable if j == 1 else f"{prefix}_{j - 1}"
        patterns = hop_patterns(outer, via[j - 1], f"{prefix}_{j}", GRAPH_SUFFIX, hidden, patterns)
    return patterns


def _any_of_pattern(
    variable: str, n: int, condition: Condition, hidden: list[URIRef]
) -> SparqlTerm:
    """One condition, the ``n``-th of its plan: a ``FILTER EXISTS`` on a value of the predicate among its values.

    ``VALUES`` joins on term equality, as an equality's triple pattern does; inside ``EXISTS`` an
    aggregate holding two of the values still gives one row. A path's hops nest as ``_path_patterns``
    nests them, hop ``j`` (from 1) binding ``?{variable}_a{n}_{j}``, the test on the last.
    """
    via = [URIRef(predicate) for predicate in condition.via or []]
    subject = f"{variable}_a{n}_{len(via)}" if via else variable
    value = f"{variable}_a{n}_v" if via else f"{variable}_a{n}"
    patterns = fragment(
        f"?{subject} $predicate ?{value} . VALUES ?{value} {{ $values }}",
        predicate=term(URIRef(condition.predicate)),
        values=_values(condition),
    )
    nested = nested_hops(variable, f"{variable}_a{n}", via, hidden, patterns)
    return fragment("FILTER EXISTS { $patterns }", patterns=nested)


def any_of_patterns(
    variable: str, conditions: Iterable[Condition], hidden: Iterable[str] = ()
) -> SparqlTerm:
    """The patterns that hold every any-of condition on ``?variable``, each path hop leaving out the ``hidden`` graphs."""
    hidden_graphs = [URIRef(graph) for graph in hidden]
    return join(
        _any_of_pattern(variable, n, condition, hidden_graphs)
        for n, condition in enumerate(conditions)
    )
