"""The one place that turns values into SPARQL text (PD-3).

``term`` renders an rdflib IRI, literal or blank node as an escaped SPARQL term. ``fill`` puts
rendered terms into a query template whose placeholders are ``$name``. No other code produces
SPARQL text from a value, so injection is audited here only.

The pattern renderers are in ``sparql_patterns`` and the check of untrusted pattern text in
``sparql_check``; both build on this module.
"""

import re
from collections.abc import Iterable
from string import Template
from typing import Any

from pydantic import BaseModel, GetCoreSchemaHandler
from pydantic_core import core_schema
from rdflib import BNode, Literal, URIRef

from rdf_persistence.core.domain.exceptions import SparqlError
from rdf_persistence.core.domain.lang_string import LANGUAGE_TAG

FORBIDDEN_IRI_CHARS = re.compile(r'[\x00-\x20<>"{}|\\^`\x7f]')
_ABSOLUTE_IRI = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:.+")  # a scheme, then something
_BLANK_LABEL = re.compile(r"[A-Za-z0-9_]([A-Za-z0-9_.-]*[A-Za-z0-9_-])?")  # may not end in "."
_STRING_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
# Before the control escapes, a backslash in escaped text is only ever the second of "\\".
_AFTER_BACKSLASH = re.compile(r"(?<=\\)[uU]")


class SparqlTerm(str):
    """SPARQL text that ``term`` produced: the only kind of value ``fill`` accepts."""

    __slots__ = ()

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: type[Any], handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        """A model field of this type takes a ``SparqlTerm`` and nothing else: a raw ``str`` fails."""
        return core_schema.is_instance_schema(cls)


def is_absolute_iri(value: str) -> bool:
    """Whether ``value`` is an absolute IRI (a scheme, then more) holding none of ``FORBIDDEN_IRI_CHARS``."""
    return bool(_ABSOLUTE_IRI.fullmatch(value)) and not FORBIDDEN_IRI_CHARS.search(value)


def _iri(value: str) -> str:
    if not value or FORBIDDEN_IRI_CHARS.search(value):
        raise SparqlError(f"not a valid IRI for SPARQL: {value!r}")
    return f"<{value}>"


def _codepoint_escape(match: re.Match[str]) -> str:
    # The 8-digit form (#270): rdflib reads \u with 4 or 8 digits, so "\u001f" + "0000" would
    # extend to one code point; nothing can extend an escape that already has 8.
    return f"\\U{ord(match.group()):08X}"


def _string(value: str) -> str:
    escaped = "".join(_STRING_ESCAPES.get(c, c) for c in value)
    # SPARQL expands \u and \U over the whole request first (#108); the u after an escaped
    # backslash goes out as a codepoint escape, so both readings give the text back.
    escaped = _AFTER_BACKSLASH.sub(_codepoint_escape, escaped)
    return '"' + _CONTROL.sub(_codepoint_escape, escaped) + '"'


def _literal(value: Literal) -> str:
    text = _string(str(value))
    if value.language:
        if not LANGUAGE_TAG.fullmatch(value.language):
            raise SparqlError(f"not a valid language tag: {value.language!r}")
        return f"{text}@{value.language}"
    if value.datatype:
        return f"{text}^^{_iri(str(value.datatype))}"
    return text


# Not rdflib's `n3()`: in rdflib 7.6 it escapes only `\ " \r \n` (#270, #108), lets control
# characters into an IRI and accepts a language tag that ends in a newline, so this module escapes
# and checks each term itself (P-0041's KEEP row).
def term(value: URIRef | Literal | BNode) -> SparqlTerm:
    """Render an IRI, literal or blank node as an escaped SPARQL term.

    Raises:
        SparqlError: The value is a raw string, or an IRI, language tag or blank-node label that
            could change the meaning of the text around it.
    """
    if isinstance(value, URIRef):
        return SparqlTerm(_iri(str(value)))
    if isinstance(value, Literal):
        return SparqlTerm(_literal(value))
    if isinstance(value, BNode):
        if not _BLANK_LABEL.fullmatch(str(value)):
            raise SparqlError(f"not a valid blank node label: {str(value)!r}")
        return SparqlTerm(f"_:{value}")
    raise SparqlError(
        f"term() takes an rdflib URIRef, Literal or BNode, not {type(value).__name__}"
    )


def fill(template: str, **terms: SparqlTerm) -> str:
    """Substitute each ``$name`` placeholder of ``template`` with its rendered term.

    Raises:
        SparqlError: A value is not a ``SparqlTerm``, or the names do not match the placeholders.
    """
    raw = sorted(name for name, value in terms.items() if not isinstance(value, SparqlTerm))
    if raw:
        raise SparqlError(f"fill() takes only values from term(); raw value for {raw}")
    placeholders = set(Template(template).get_identifiers())
    if missing := placeholders - terms.keys():
        raise SparqlError(f"missing terms for {sorted(missing)}")
    if unused := terms.keys() - placeholders:
        raise SparqlError(f"unused terms {sorted(unused)}")
    return Template(template).substitute(terms)


def fragment(template: str, **terms: SparqlTerm) -> SparqlTerm:
    """``fill`` for a piece of a larger text: the result is a ``SparqlTerm``, so ``join`` and ``fill`` take it."""
    return SparqlTerm(fill(template, **terms))


def _bundle_terms(terms: BaseModel, more: dict[str, SparqlTerm]) -> dict[str, SparqlTerm]:
    """The set fields of a term model, with ``more``; a ``None`` field is left out.

    Iterating the model yields its attribute values as they are, so each stays a ``SparqlTerm``
    (``model_dump()`` would turn it into a ``str``).
    """
    given = {name: value for name, value in terms if value is not None}
    if twice := sorted(given.keys() & more.keys()):
        raise SparqlError(f"term given twice: {twice}")
    return {**given, **more}


def fill_terms(template: str, terms: BaseModel, **more: SparqlTerm) -> str:
    """``fill`` with the ``SparqlTerm`` fields of a model, and ``more`` that one call adds to it.

    Raises:
        SparqlError: A name is both a field of ``terms`` and in ``more``, or ``fill`` refuses.
    """
    return fill(template, **_bundle_terms(terms, more))


def fragment_terms(template: str, terms: BaseModel, **more: SparqlTerm) -> SparqlTerm:
    """``fill_terms`` for a piece of a larger text: the result is a ``SparqlTerm``."""
    return SparqlTerm(fill_terms(template, terms, **more))


def _joined(separator: str, parts: Iterable[SparqlTerm], caller: str) -> SparqlTerm:
    items = list(parts)
    if raw := [type(p).__name__ for p in items if not isinstance(p, SparqlTerm)]:
        raise SparqlError(f"{caller}() takes only SparqlTerm parts; got {raw}")
    return SparqlTerm(separator.join(items))


def join(parts: Iterable[SparqlTerm]) -> SparqlTerm:
    """Join ``SparqlTerm``s, one space apart, into one: patterns, guards or a ``VALUES`` list.

    Raises:
        SparqlError: A part is not a ``SparqlTerm``.
    """
    return _joined(" ", parts, "join")


def union(parts: Iterable[SparqlTerm]) -> SparqlTerm:
    """Join ``SparqlTerm``s, each a group pattern, into the alternatives of one ``UNION``.

    Raises:
        SparqlError: A part is not a ``SparqlTerm``.
    """
    return _joined(" UNION ", parts, "union")


Triple = tuple[URIRef | BNode, URIRef, URIRef | Literal | BNode]


def triples_block(triples: Iterable[Triple]) -> SparqlTerm:
    """Render triples as the dotted triple patterns of an ``INSERT DATA`` or template body."""
    return SparqlTerm(" ".join(f"{term(s)} {term(p)} {term(o)} ." for s, p, o in triples))


def term_list(values: Iterable[URIRef | Literal | BNode]) -> SparqlTerm:
    """Render values as the comma-separated terms of an ``IN (...)`` list."""
    return SparqlTerm(", ".join(term(value) for value in values))


def count(value: int) -> SparqlTerm:
    """Render a non-negative integer as the digits of a ``LIMIT`` or ``OFFSET``."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SparqlError(f"a count is a non-negative integer, not {value!r}")
    return SparqlTerm(str(value))
