"""The pattern renderers of the SPARQL text module: equality, substring, hop, absence and order patterns (PD-3).

Each one builds its text from ``term``, so the injection audit of ``sparql`` covers it; a variable
name is checked here, since it is the one thing ``term`` does not render.
"""

import re
from collections.abc import Iterable, Sequence

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import SparqlError
from rdf_persistence.core.domain.sparql import SparqlTerm, count, term, term_list

_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def match_patterns(variable: str, pairs: Iterable[tuple[URIRef, URIRef | Literal]]) -> SparqlTerm:
    """Render ``?variable <predicate> <value> .`` for each pair: equality filters on a subject variable."""
    if not _VARIABLE.fullmatch(variable):
        raise SparqlError(f"not a plain variable name: {variable!r}")
    return SparqlTerm(" ".join(f"?{variable} {term(p)} {term(o)} ." for p, o in pairs))


def contains_patterns(variable: str, pairs: Iterable[tuple[URIRef, Literal]]) -> SparqlTerm:
    """Render a case-insensitive substring filter on ``?variable`` for each ``(predicate, text)`` pair.

    The n-th pair (from 0) becomes ``FILTER EXISTS { ?variable <predicate> ?variable_cN . FILTER
    (CONTAINS(LCASE(STR(?variable_cN)), LCASE("text"))) }``: a subject matches when some value of the
    predicate holds the text. Each pair has its own ``?variable_cN``, so the filters never share a
    binding. The predicate and the text go through ``term``, like the value of ``match_patterns``;
    no pairs render the empty pattern.

    Raises:
        SparqlError: The variable is not a plain name, or a text is a raw string, not a ``Literal``.
    """
    if not _VARIABLE.fullmatch(variable):
        raise SparqlError(f"not a plain variable name: {variable!r}")
    filters = []
    for n, (predicate, text) in enumerate(pairs):
        if not isinstance(text, Literal):
            raise SparqlError(
                f"contains_patterns() takes a Literal text, not {type(text).__name__}"
            )
        bound = f"?{variable}_c{n}"
        filters.append(
            f"FILTER EXISTS {{ ?{variable} {term(predicate)} {bound} . "
            f"FILTER (CONTAINS(LCASE(STR({bound})), LCASE({term(text)}))) }}"
        )
    return SparqlTerm(" ".join(filters))


def hop_patterns(  # noqa: PLR0913 -- the hop's two ends, its graph suffix, the hidden graphs and the inner patterns (D-2)
    subject: str,
    predicate: URIRef,
    target: str,
    suffix: str,
    hidden: Sequence[URIRef],
    inner: SparqlTerm,
) -> SparqlTerm:
    """Render one reference hop from ``?subject`` to ``?target``, with ``inner`` holding in the target's graph.

    ``?subject <predicate> ?target .`` binds ``?target_g`` to the target's IRI plus ``suffix`` (the
    aggregate's graph, which the caller knows and ``core`` does not), leaves out each ``hidden`` graph
    with a ``NOT IN`` filter (none when ``hidden`` is empty) and puts ``inner`` in ``GRAPH ?target_g``.
    The suffix goes through ``term`` as a literal, the predicate and each hidden graph as IRIs.

    Raises:
        SparqlError: A variable is not a plain name, or an IRI is not a safe one.
    """
    for variable in (subject, target):
        if not _VARIABLE.fullmatch(variable):
            raise SparqlError(f"not a plain variable name: {variable!r}")
    if not isinstance(inner, SparqlTerm):
        raise SparqlError(f"hop_patterns() takes a SparqlTerm inner, not {type(inner).__name__}")
    bound = f"?{target}_g"
    parts = [
        f"?{subject} {term(predicate)} ?{target} .",
        f"BIND (IRI(CONCAT(STR(?{target}), {term(Literal(suffix))})) AS {bound})",
    ]
    if hidden:
        parts.append(f"FILTER ({bound} NOT IN ({term_list(hidden)}))")
    parts.append(f"GRAPH {bound} {{ {inner} }}")
    return SparqlTerm(" ".join(parts))


def no_value_patterns(variable: str, predicates: Iterable[URIRef]) -> SparqlTerm:
    """Render ``FILTER NOT EXISTS { ?variable <predicate> ?variable_aN . }`` for the n-th predicate (from 0).

    A subject matches when it holds no statement of the predicate at all (D-9): a blank node is a value,
    unlike in ``absent_patterns``, which a unique key reads. Each predicate has its own
    ``?variable_aN``; no predicates render the empty pattern.

    Raises:
        SparqlError: The variable is not a plain name, or a predicate is not a safe IRI.
    """
    if not _VARIABLE.fullmatch(variable):
        raise SparqlError(f"not a plain variable name: {variable!r}")
    return SparqlTerm(
        " ".join(
            f"FILTER NOT EXISTS {{ ?{variable} {term(p)} ?{variable}_a{n} . }}"
            for n, p in enumerate(predicates)
        )
    )


def value_patterns(subject: str, predicates: Sequence[URIRef]) -> SparqlTerm:
    """Render ``?subject <predicate> ?v0 .``, ``?v1`` and so on, one pattern per predicate in order."""
    if not _VARIABLE.fullmatch(subject):
        raise SparqlError(f"not a plain variable name: {subject!r}")
    return SparqlTerm(" ".join(f"?{subject} {term(p)} ?v{n} ." for n, p in enumerate(predicates)))


def absent_patterns(subject: str, predicates: Sequence[URIRef]) -> SparqlTerm:
    """Render ``FILTER NOT EXISTS { ?subject <predicate> ?key_absent_0 . FILTER (!isBlank(…)) }`` per predicate.

    A blank node is no value, so a predicate holding only blank nodes counts as absent (PD-3).
    """
    if not _VARIABLE.fullmatch(subject):
        raise SparqlError(f"not a plain variable name: {subject!r}")
    return SparqlTerm(
        " ".join(
            f"FILTER NOT EXISTS {{ ?{subject} {term(p)} ?key_absent_{n} . "
            f"FILTER (!isBlank(?key_absent_{n})) }}"
            for n, p in enumerate(predicates)
        )
    )


def optional_value_patterns(
    subject: str, predicates: Sequence[URIRef], default: URIRef
) -> SparqlTerm:
    """Render, per predicate, an ``OPTIONAL`` value bound to ``?v0``, ``?v1`` … or ``default`` when it is absent.

    The variables are those of ``value_variables``; a blank node is no value (PD-5).
    """
    if not _VARIABLE.fullmatch(subject):
        raise SparqlError(f"not a plain variable name: {subject!r}")
    return SparqlTerm(
        " ".join(
            f"OPTIONAL {{ ?{subject} {term(p)} ?key_raw_{n} . FILTER (!isBlank(?key_raw_{n})) }} "
            f"BIND (COALESCE(?key_raw_{n}, {term(default)}) AS ?v{n})"
            for n, p in enumerate(predicates)
        )
    )


def value_variables(number: int) -> SparqlTerm:
    """Render the variables ``?v0 ?v1 …`` that ``value_patterns`` binds, ``number`` of them."""
    # count() refuses a bool, a negative or a non-int
    return SparqlTerm(" ".join(f"?v{n}" for n in range(int(count(number)))))


def order_by(*keys: tuple[str, bool]) -> SparqlTerm:
    """Render the sort keys, each a ``(variable, descending)`` pair, as the conditions of an ``ORDER BY``."""
    for variable, _ in keys:
        if not _VARIABLE.fullmatch(variable):
            raise SparqlError(f"not a plain variable name: {variable!r}")
    return SparqlTerm(" ".join(f"{'DESC' if down else 'ASC'}(?{name})" for name, down in keys))
