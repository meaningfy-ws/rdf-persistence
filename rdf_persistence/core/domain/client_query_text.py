"""The query the toolkit writes from a client's text, token by token (gated-sparql-graphql D-30).

``write_query`` cuts the text into the kinds of token ``_TOKEN`` lists and writes the query again from
them; a character that starts no listed token is refused. ``client_query`` checks what is written here.
"""

import re
from collections.abc import Callable

from rdflib import RDFS

from rdf_persistence.core.domain.exceptions import QueryRefused

# Jena's own, and what a stock Fuseki answers by code although it looks like data (D-31)
EXTENSION_NAMESPACES = (
    "urn:x-arq:",
    "java:",
    "http://jena.apache.org/",
    "http://jena.hpl.hp.com/",
    "http://www.opengis.net/",
    str(RDFS.member),
)
NOT_A_QUERY = "only a SPARQL SELECT, ASK or CONSTRUCT query is run"
MAX_WRITTEN = 2**20  # characters: a long prefix used often grows a text as the square of its size

type Note = Callable[
    [int, str], None
]  # takes a row of D-2's table that the query breaks, and its message
type Token = tuple[str, str]  # its kind, a group of _TOKEN, and its text

_CODEPOINT_ESCAPE = re.compile(r"\\u[0-9a-f]{4}", re.IGNORECASE)
# an IRI with a scheme and no "." or ".." segment in its path: resolving it changes nothing (RFC 3986, 5.2)
_RESOLVED_IRI = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:(?!(?:[^?#]*/)?\.{1,2}(?:[/?#]|$))")

# The terminals of SPARQL 1.1, names in ASCII. The first that matches wins: an IRI before the operator "<",
# a signed number before the operator "+", a string of three quotes before one of one.
# shortcut: a prefix has at most 100 characters, so a text without a colon is scanned in linear time.
_TOKEN = re.compile(
    r"""
    (?P<gap>[ \t\r\n]+|\#[^\r\n]*)
    |(?P<iri><[^\x00-\x20<>"{}|^`\\]*>)
    |(?P<string>
        "{3}(?:[^"\\]|\\[tbnrf"'\\]|"(?!""))*"{3} | '{3}(?:[^'\\]|\\[tbnrf"'\\]|'(?!''))*'{3}
        |"(?:[^"\\\r\n]|\\[tbnrf"'\\])*" | '(?:[^'\\\r\n]|\\[tbnrf"'\\])*'
    )
    |(?P<number>[+-]?(?:
        [0-9]+\.[0-9]*[eE][+-]?[0-9]+ | \.?[0-9]+[eE][+-]?[0-9]+ | [0-9]*\.[0-9]+ | [0-9]+
    ))
    |(?P<variable>[?$][A-Za-z0-9_]+)
    |(?P<blank>_:[A-Za-z0-9_](?:\.*[A-Za-z0-9_-])*)
    |(?P<language>@[A-Za-z]+(?:-[A-Za-z0-9]+)*)
    |(?P<name>(?:[A-Za-z](?:[A-Za-z0-9_.-]{0,98}[A-Za-z0-9_-])?)?:
        (?:(?:[A-Za-z0-9_:]|%[0-9A-Fa-f]{2})(?:\.*(?:[A-Za-z0-9_:-]|%[0-9A-Fa-f]{2}))*)?)
    |(?P<word>[A-Za-z][A-Za-z0-9_]*)
    |(?P<mark>\^\^|&&|\|\||!=|<=|>=|[{}()\[\].,;=<>!|/^*+?-])
    """,
    re.VERBOSE,
)
_GAP, _WORD, _LANGUAGE = "gap", "word", "language"
_ESCAPE = re.compile(r"\\(.)")
# the escapes written; the one read beside them, \', is the character itself
_CHARACTERS = {"t": "\t", "b": "\b", "n": "\n", "r": "\r", "f": "\f", '"': '"', "\\": "\\"}
_ESCAPED = str.maketrans({char: f"\\{key}" for key, char in _CHARACTERS.items()})
# rdflib reads a path's modifier, a language tag and a datatype only where they touch the token before them
_TOUCHING = frozenset({"+", "*", "?", "^^"})


def _tokens(text: str) -> list[Token]:
    """The tokens of ``text`` but for white space and comments; rows 11 and 12."""
    if _CODEPOINT_ESCAPE.search(text):
        raise QueryRefused("a \\u or \\U escape is not accepted; write the character itself")
    tokens, at = [], 0
    while at < len(text):
        found = _TOKEN.match(text, at)
        if found is None:
            raise QueryRefused(
                f"the query cannot be read from character {at + 1} on; "
                "write names in ASCII and without a backslash"
            )
        at = found.end()
        if found.lastgroup != _GAP:
            tokens.append((str(found.lastgroup), found.group()))
    return tokens


def _iri(iri: str, note: Note) -> str:
    """``iri`` as the store reads it; rows 8 and 14."""
    if iri.startswith(EXTENSION_NAMESPACES):
        note(8, f"the IRI {iri} names a store extension")
    _check_resolved(iri, note)
    return f"<{iri}>"


def _check_resolved(iri: str, note: Note) -> None:
    """Row 14: the store resolves an IRI that is not in full, and removes dot segments."""
    if not _RESOLVED_IRI.match(iri):
        note(14, f"the IRI {iri} is relative or holds a dot segment; write it in full")


def _string(token: str) -> str:
    """A string token of any of the four quotings, in one."""
    quotes = 3 if token[:3] in ('"""', "'''") else 1
    value = _ESCAPE.sub(lambda escape: _CHARACTERS.get(escape[1], escape[1]), token[quotes:-quotes])
    return f'"{value.translate(_ESCAPED)}"'


def _prologue(tokens: list[Token], note: Note) -> tuple[dict[str, str], int]:
    """The prefixes a query declares and where its prologue ends; rows 10 and 14."""
    prefixes: dict[str, str] = {}
    at = 0
    while True:
        match [
            (kind, text.upper() if kind == _WORD else text) for kind, text in tokens[at : at + 3]
        ]:
            case [("word", "BASE"), ("iri", _), *_]:
                note(10, "BASE is not accepted; write IRIs in full or with PREFIX")
                at += 2
            case [("word", "PREFIX"), ("name", name), ("iri", iri)] if (
                name.find(":") == len(name) - 1
            ):
                _check_resolved(iri[1:-1], note)
                prefixes[name[:-1]] = iri[1:-1]
                at += 3
            case _:
                return prefixes, at


def write_query(text: str, note: Note) -> str:
    """The query of ``text`` written again: no prologue or comment, IRIs in full, one quoting, one spacing.

    Raises:
        QueryRefused: No query can be written: rows 11 and 12, an undeclared prefix, or too long a text.
    """
    tokens = _tokens(text)
    prefixes, start = _prologue(tokens, note)
    written: list[str] = []
    size, before = 0, ""
    for kind, read in tokens[start:]:
        token = read
        match kind:
            case "iri":
                token = _iri(read[1:-1], note)
            case "name":
                prefix, _, local = read.partition(":")
                if prefix not in prefixes:
                    raise QueryRefused(NOT_A_QUERY)
                token = _iri(prefixes[prefix] + local, note)
            case "string":
                token = _string(read)
        if not (token in _TOUCHING or kind == _LANGUAGE or before in ("", "^^")):
            written.append(" ")
        written.append(token)
        before = token
        size += len(token) + 1
        if size > MAX_WRITTEN:
            raise QueryRefused("the query is too long once its prefixed names are written in full")
    return "".join(written)
