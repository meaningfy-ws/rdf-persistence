"""The subset of SPARQL a client's query may use, checked on the translated algebra.

``check_client_query`` parses the text once (``sparql_parsing.prepare_query``, under its lock), walks the
algebra and raises ``QueryRefused`` with the first message of the table below that applies, or answers the
form of the query. A value is reached only through a predicate the query names, so refusing the predicates
in ``refused_predicates`` keeps those values out. The parse error's own text is never passed on.

The store parses the same text again with Jena, so a text the two parsers read differently is refused too
(D-29), and so is anything the walk cannot read.

The walk is iterative: a deeply nested query must not raise ``RecursionError`` here.
"""

import re
from collections.abc import Callable
from typing import Literal

from rdflib import URIRef, Variable
from rdflib.paths import AlternativePath, InvPath, MulPath, NegatedPath, Path, SequencePath

from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.core.domain.sparql_parsing import CompValue, Query, prepare_query

type QueryForm = Literal["select", "ask", "construct"]
SELECT: QueryForm = "select"
ASK: QueryForm = "ask"
CONSTRUCT: QueryForm = "construct"

EXTENSION_NAMESPACES = ("urn:x-arq:", "java:", "http://jena.apache.org/", "http://jena.hpl.hp.com/")

_FORMS: dict[str, QueryForm] = {"SelectQuery": SELECT, "AskQuery": ASK, "ConstructQuery": CONSTRUCT}
_DESCRIBE, _SERVICE, _CONSTRUCT = "DescribeQuery", "ServiceGraphPattern", "ConstructQuery"
_TRIPLES, _EVALUATOR, _BACKSLASH = "triples", "_evalfn", "\\"
type Note = Callable[[int, str], None]
_NOT_A_QUERY = "only a SPARQL SELECT, ASK or CONSTRUCT query is run"
_UNREADABLE = (
    "a part of the query cannot be checked; "
    "in an EXISTS outside FILTER and BIND, write each predicate as one IRI"
)
# D-29: rdflib translates the paths of a WHERE only; elsewhere even a plain IRI stays in these parse nodes.
_PATH_WRAPPERS = frozenset({"PathAlternative", "PathSequence", "PathElt"})
# Values holding nothing to check: an rdflib term is a str, and a set holds the variables of a node.
_LEAVES = (str, int, set, type(None))
_LONE_CR = re.compile(r"\r(?!\n)")
_CODEPOINT_ESCAPE = re.compile(r"\\u[0-9a-f]{4}", re.IGNORECASE)
# an IRI with a scheme and no "." or ".." segment in its path: resolving it changes nothing (RFC 3986, 5.2)
_RESOLVED_IRI = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:(?!(?:[^?#]*/)?\.{1,2}(?:[/?#]|$))")


def _path_parts(path: Path) -> list:
    """The paths and IRIs one step inside a path."""
    match path:
        case SequencePath() | AlternativePath() | NegatedPath():
            return list(path.args)
        case MulPath():
            return [path.path]
        case InvPath():
            return [path.arg]
    return [None]  # a kind of path this module does not know: no predicate, so row 15


def _plain(predicate: object) -> object:
    """The one IRI an untranslated path wraps, else the first node that is more than a wrapper."""
    while isinstance(predicate, CompValue) and predicate.name in _PATH_WRAPPERS:
        parts = predicate.part if isinstance(predicate.part, list) else [predicate.part]
        if predicate.mod or len(parts) != 1:
            break
        predicate = parts[0]
    return predicate


def _served(predicate: object, refused: frozenset[str], note: Note) -> None:
    """Rows 5, 7 and 15 for the predicate of one triple, or one leaf of a path."""
    predicate = _plain(predicate)
    if isinstance(predicate, Variable):
        note(5, "a predicate must be an IRI, not a variable")
    elif isinstance(predicate, URIRef):
        if str(predicate) in refused:  # a URIRef hashes unlike its str
            note(7, f"the predicate {predicate} is not served")
    elif not isinstance(predicate, Path):  # the walk enters a Path
        note(15, _UNREADABLE)


def _inspect_triples(entries: list, refused: frozenset[str], note: Note) -> None:
    """Rows 5, 7 and 15 for the predicates of (s, p, o) triples, or of untranslated runs of s, p, o, s, p, o."""
    for entry in entries:
        if len(entry) % 3:
            note(15, _UNREADABLE)
        for predicate in entry[1::3]:
            _served(predicate, refused, note)


def _inspect_path(path: Path, refused: frozenset[str], note: Note) -> list:
    """Rows 6, 7, 9 and 15 for one path node; the nodes one step inside it."""
    if isinstance(path, NegatedPath):
        note(6, "a negated property set is not run")
    if isinstance(path, MulPath) and path.mod in ("?", "*"):
        note(9, "a path that may match zero steps is not run; use +")
    parts = _path_parts(path)
    for part in parts:
        _served(part, refused, note)
    return parts


def _inspect_node(node: dict, refused: frozenset[str], note: Note) -> list:
    """Rows 4, 5, 7 and 15 for one algebra node; the values the walk goes on to."""
    name = getattr(node, "name", None)
    if name == _SERVICE:
        note(4, "SERVICE is not run")
    if _TRIPLES in node:
        _inspect_triples(node[_TRIPLES], refused, note)
    # shortcut: a CONSTRUCT template only writes out what its WHERE bound (D-2), so it is not walked
    skipped = "template" if name == _CONSTRUCT else None
    items = [value for key, value in node.items() if key != skipped]
    # D-20: EXISTS keeps its translated pattern (with the filters nested in it) as an attribute, not an item
    attributes = getattr(node, "__dict__", {})
    return [*items, *(value for key, value in attributes.items() if key != _EVALUATOR)]


def _check_resolved(iri: URIRef, note: Note) -> None:
    """Rows 13 and 14: the store reads this IRI, or the prefix it is, as rdflib does."""
    if _BACKSLASH in iri:  # only an escape in a prefixed name leaves one; the store drops it
        note(13, f"the prefixed name read as {iri} holds a backslash; write the IRI in full")
    elif not _RESOLVED_IRI.match(iri):
        note(14, f"the IRI {iri} is relative or holds a dot segment; write it in full")


def _inspect_prologue(query: Query, note: Note) -> None:
    """Rows 10, 13 and 14 for the BASE and the prefixes a query declares."""
    prologue = query.prologue
    # rdflib and the store resolve a relative IRI differently; a declared base is a URIRef, else a plain ""
    if isinstance(prologue.base, URIRef):
        note(10, "BASE is not accepted; write IRIs in full or with PREFIX")
    # the store resolves a prefix before it joins the local name, so the joined IRI does not show it
    for _, namespace in prologue.namespace_manager.namespaces():
        _check_resolved(namespace, note)


def _inspect_iri(iri: URIRef, note: Note) -> list:
    """Rows 8, 13 and 14 for one IRI; an IRI holds no values to go on to."""
    if str(iri).startswith(EXTENSION_NAMESPACES):
        note(8, f"the IRI {iri} names a store extension")
    _check_resolved(iri, note)
    return []


def _inspect(node: object, refused: frozenset[str], note: Note) -> list:
    """The rows one value of the algebra breaks, and the values inside it."""
    if isinstance(node, URIRef):
        return _inspect_iri(node, note)
    if isinstance(node, Path):
        return _inspect_path(node, refused, note)
    if isinstance(node, dict):  # CompValue is a dict
        return _inspect_node(node, refused, note)
    if isinstance(node, list | tuple):
        return list(node)
    if not isinstance(node, _LEAVES):
        note(15, _UNREADABLE)
    return []


def _check_text(text: str) -> None:
    """Rows 11 and 12: characters that end a comment or a token at another place for the store than for rdflib."""
    if _LONE_CR.search(text):
        raise QueryRefused("a carriage return is accepted only before a line feed")
    if _CODEPOINT_ESCAPE.search(text):
        raise QueryRefused("a \\u or \\U escape is not accepted; write the character itself")


def check_client_query(text: str, *, refused_predicates: frozenset[str]) -> QueryForm:
    """The form of a client's query, or ``QueryRefused`` naming the first rule it breaks (D-2's table order)."""
    _check_text(text)
    try:
        query = prepare_query(text)
    except Exception:  # noqa: BLE001 - rdflib raises parse errors, translation errors and RecursionError alike
        raise QueryRefused(_NOT_A_QUERY) from None
    algebra = query.algebra
    found: dict[int, str] = {}

    def note(row: int, message: str) -> None:
        found.setdefault(row, message)

    if algebra.name == _DESCRIBE:
        note(2, "DESCRIBE is not run; use CONSTRUCT")
    if algebra.datasetClause:
        note(3, "the service names the dataset; remove FROM and FROM NAMED")
    _inspect_prologue(query, note)

    stack: list = [algebra]
    while stack:
        stack.extend(_inspect(stack.pop(), refused_predicates, note))
    if found:
        raise QueryRefused(found[min(found)])
    return _FORMS[algebra.name]
