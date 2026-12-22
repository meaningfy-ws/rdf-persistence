"""The subset of SPARQL a client's query may use, checked on the translated algebra.

``check_client_query`` parses the text once (``sparql_parsing.prepare_query``, under its lock), walks the
algebra and raises ``QueryRefused`` with the first message of the table below that applies, or answers the
form of the query. A value is reached only through a predicate the query names, so refusing the predicates
in ``refused_predicates`` keeps those values out. The parse error's own text is never passed on.

The walk is iterative: a deeply nested query must not raise ``RecursionError`` here.
"""

from collections.abc import Callable
from typing import Literal

from rdflib import URIRef, Variable
from rdflib.paths import AlternativePath, InvPath, MulPath, NegatedPath, Path, SequencePath

from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.core.domain.sparql_parsing import prepare_query

type QueryForm = Literal["select", "ask", "construct"]
SELECT: QueryForm = "select"
ASK: QueryForm = "ask"
CONSTRUCT: QueryForm = "construct"

EXTENSION_NAMESPACES = ("urn:x-arq:", "java:", "http://jena.apache.org/", "http://jena.hpl.hp.com/")

_FORMS: dict[str, QueryForm] = {"SelectQuery": SELECT, "AskQuery": ASK, "ConstructQuery": CONSTRUCT}
_DESCRIBE, _SERVICE, _CONSTRUCT = "DescribeQuery", "ServiceGraphPattern", "ConstructQuery"
type Note = Callable[[int, str], None]
_NOT_A_QUERY = "only a SPARQL SELECT, ASK or CONSTRUCT query is run"
# Nodes holding triples as (s, p, o); EXISTS keeps its pattern as a TriplesBlock until it is evaluated.
_TRIPLE_NODES = frozenset({"BGP", "TriplesBlock"})


def _path_parts(path: Path) -> list:
    """The paths and IRIs one step inside a path."""
    match path:
        case SequencePath() | AlternativePath() | NegatedPath():
            return list(path.args)
        case MulPath():
            return [path.path]
        case InvPath():
            return [path.arg]
    return []


def _served(predicate: object, refused: frozenset[str], note: Note) -> None:
    """Rows 5 and 7 for the predicate of one triple, or one leaf of a path."""
    if isinstance(predicate, Variable):
        note(5, "a predicate must be an IRI, not a variable")
    elif (
        isinstance(predicate, URIRef) and str(predicate) in refused
    ):  # a URIRef hashes unlike its str
        note(7, f"the predicate {predicate} is not served")


def _inspect_path(path: Path, refused: frozenset[str], note: Note) -> list:
    """Rows 6, 7 and 9 for one path node; the nodes one step inside it."""
    if isinstance(path, NegatedPath):
        note(6, "a negated property set is not run")
    if isinstance(path, MulPath) and path.mod in ("?", "*"):
        note(9, "a path that may match zero steps is not run; use +")
    parts = _path_parts(path)
    for part in parts:
        if not isinstance(part, Variable):
            _served(part, refused, note)
    return parts


def _inspect_node(node: dict, refused: frozenset[str], note: Note) -> list:
    """Rows 4, 5 and 7 for one algebra node; the values the walk goes on to."""
    name = getattr(node, "name", None)
    if name == _SERVICE:
        note(4, "SERVICE is not run")
    if name in _TRIPLE_NODES:
        for _, predicate, _ in node["triples"]:
            _served(predicate, refused, note)
    # shortcut: a CONSTRUCT template only writes out what its WHERE bound (D-2), so it is not walked
    skipped = "template" if name == _CONSTRUCT else None
    items = [value for key, value in node.items() if key != skipped]
    # D-20: EXISTS keeps its translated pattern (with the filters nested in it) as an attribute, not an item
    return [*items, *getattr(node, "__dict__", {}).values()]


def _inspect_iri(iri: URIRef, note: Note) -> list:
    """Row 8 for one IRI; an IRI holds no values to go on to."""
    if str(iri).startswith(EXTENSION_NAMESPACES):
        note(8, f"the IRI {iri} names a store extension")
    return []


def _inspect(node: object, refused: frozenset[str], note: Note) -> list:
    """The rows one value of the algebra breaks, and the values inside it."""
    if isinstance(node, URIRef):
        return _inspect_iri(node, note)
    if isinstance(node, Path):
        return _inspect_path(node, refused, note)
    if isinstance(node, dict):  # CompValue is a dict
        return _inspect_node(node, refused, note)
    return list(node) if isinstance(node, list | tuple) else []


def check_client_query(text: str, *, refused_predicates: frozenset[str]) -> QueryForm:
    """The form of a client's query, or ``QueryRefused`` naming the first rule it breaks (D-2's table order)."""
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
    # rdflib and the store resolve a relative IRI differently; a declared base is a URIRef, else a plain ""
    if isinstance(query.prologue.base, URIRef):
        note(10, "BASE is not accepted; write IRIs in full or with PREFIX")

    stack: list = [algebra]
    while stack:
        stack.extend(_inspect(stack.pop(), refused_predicates, note))
    if found:
        raise QueryRefused(found[min(found)])
    return _FORMS[algebra.name]
