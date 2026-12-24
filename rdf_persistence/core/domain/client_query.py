"""The subset of SPARQL a client's query may use, and the query the toolkit writes from it (D-2, D-30).

rdflib checks a query and the store runs it with Jena, so the store never reads the client's text.
``check_client_query`` cuts that text into the listed kinds of token, writes the query again from them
(``client_query_text.write_query``), parses what it wrote once (``sparql_parsing.prepare_query``, under its lock), walks the
algebra and answers the form and the written text. What is on no list, of tokens or of algebra nodes, is
refused: it raises ``QueryRefused`` with the first message of D-2's table that applies. A query names only
the predicates in ``served_predicates`` (D-31): any other may be one the store answers by code, from values
the query does not name. The parse error's own text is never passed on.

The walk is iterative: a deeply nested query must not raise ``RecursionError`` here.
"""

from typing import Any, Literal

from rdflib import XSD, URIRef, Variable
from rdflib.paths import (
    AlternativePath,
    InvPath,
    MulPath,
    NegatedPath,
    OneOrMore,
    Path,
    SequencePath,
)

from rdf_persistence.core.domain.client_query_text import NOT_A_QUERY, Note, write_query
from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.core.domain.sparql_parsing import CompValue, prepare_query

type QueryForm = Literal["select", "ask", "construct"]
SELECT: QueryForm = "select"
ASK: QueryForm = "ask"
CONSTRUCT: QueryForm = "construct"

_FORMS: dict[str, QueryForm] = {"SelectQuery": SELECT, "AskQuery": ASK, "ConstructQuery": CONSTRUCT}
_DESCRIBE, _SERVICE = "DescribeQuery", "ServiceGraphPattern"
# shortcut: a CONSTRUCT template only writes out what its WHERE bound (D-2), so it is not walked
_NOT_WALKED = {"ConstructQuery": "template"}
_TRIPLES, _EVALUATOR, _FUNCTION = "triples", "_evalfn", "Function"
_NOT_SERVED = 7  # D-2's row, named last: any other row says more of a predicate that breaks both
_UNREADABLE = (
    "a part of the query cannot be checked; "
    "in an EXISTS outside FILTER and BIND, write each predicate as one IRI"
)
# D-29: rdflib translates the paths of a WHERE only; elsewhere even a plain IRI stays in these parse nodes.
_PATH_WRAPPERS = frozenset({"PathAlternative", "PathSequence", "PathElt"})
# The nodes a query may hold beside a function call: rdflib's algebra, the parse nodes it leaves in an
# EXISTS outside FILTER and BIND, and the expressions.
READ_NODES = (
    _PATH_WRAPPERS
    | frozenset(_FORMS)
    | frozenset(
        [
            "Project",
            "Distinct",
            "Reduced",
            "Slice",
            "OrderBy",
            "OrderCondition",
            "Group",
            "AggregateJoin",
            "Extend",
            "Filter",
            "Join",
            "LeftJoin",
            "Union",
            "Minus",
            "Graph",
            "BGP",
            "ToMultiSet",
            "values",
            "TrueFilter",
            "GroupGraphPatternSub",
            "TriplesBlock",
            "OptionalGraphPattern",
            "MinusGraphPattern",
            "GroupOrUnionGraphPattern",
            "GraphGraphPattern",
            "Bind",
            "InlineData",
            "SubSelect",
            "vars",
            "GroupClause",
            "GroupAs",
            "HavingClause",
            "OrderClause",
            "LimitOffsetClauses",
            "ValuesClause",
            "ConditionalOrExpression",
            "ConditionalAndExpression",
            "RelationalExpression",
            "AdditiveExpression",
            "MultiplicativeExpression",
            "UnaryNot",
            "UnaryPlus",
            "UnaryMinus",
        ]
    )
    | {
        f"Aggregate_{name}"
        for name in ("Count", "Sum", "Min", "Max", "Avg", "Sample", "GroupConcat")
    }
    | {
        f"Builtin_{name}"
        for name in [
            "EXISTS",
            "NOTEXISTS",
            "STR",
            "LANG",
            "LANGMATCHES",
            "DATATYPE",
            "BOUND",
            "IRI",
            "URI",
            "BNODE",
            "RAND",
            "ABS",
            "CEIL",
            "FLOOR",
            "ROUND",
            "CONCAT",
            "SUBSTR",
            "STRLEN",
            "REPLACE",
            "UCASE",
            "LCASE",
            "ENCODE_FOR_URI",
            "CONTAINS",
            "STRSTARTS",
            "STRENDS",
            "STRBEFORE",
            "STRAFTER",
            "YEAR",
            "MONTH",
            "DAY",
            "HOURS",
            "MINUTES",
            "SECONDS",
            "TIMEZONE",
            "TZ",
            "NOW",
            "UUID",
            "STRUUID",
            "MD5",
            "SHA1",
            "SHA256",
            "SHA384",
            "SHA512",
            "COALESCE",
            "IF",
            "STRLANG",
            "STRDT",
            "sameTerm",
            "isIRI",
            "isURI",
            "isBLANK",
            "isLITERAL",
            "isNUMERIC",
            "REGEX",
        ]
    }
)
_CASTS = frozenset(
    str(XSD[name])
    for name in (
        "boolean",
        "date",
        "dateTime",
        "decimal",
        "double",
        "float",
        "integer",
        "string",
        "time",
    )
)
# Values holding nothing to check: an rdflib term is a str, and a set holds the variables of a node.
_LEAVES = (str, int, set, type(None))


def _path_parts(path: Path) -> list[object]:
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


def _check_predicate(predicate: object, served: frozenset[str], note: Note) -> None:
    """Rows 5, 7 and 15 for the predicate of one triple, or one leaf of a path."""
    predicate = _plain(predicate)
    if isinstance(predicate, Variable):
        note(5, "a predicate must be an IRI, not a variable")
    elif isinstance(predicate, URIRef):
        if str(predicate) not in served:  # a URIRef hashes unlike its str
            note(_NOT_SERVED, f"the predicate {predicate} is not served")
    elif not isinstance(predicate, Path):  # the walk enters a Path
        note(15, _UNREADABLE)


def _inspect_triples(entries: list[Any], served: frozenset[str], note: Note) -> None:
    """Rows 5, 7 and 15 for the predicates of (s, p, o) triples, or of untranslated runs of s, p, o, s, p, o."""
    for entry in entries:
        if len(entry) % 3:
            note(15, _UNREADABLE)
        for predicate in entry[1::3]:
            _check_predicate(predicate, served, note)


def _inspect_path(path: Path, served: frozenset[str], note: Note) -> list[object]:
    """Rows 6, 7, 9 and 15 for one path node; the nodes one step inside it."""
    if isinstance(path, NegatedPath):
        note(6, "a negated property set is not run")
    if isinstance(path, MulPath) and path.mod != OneOrMore:
        note(9, "a path that may match zero steps is not run; use +")
    parts = _path_parts(path)
    for part in parts:
        _check_predicate(part, served, note)
    return parts


def _check_listed(node: CompValue, note: Note) -> None:
    """Rows 4, 13 and 15: the node is one a query may hold."""
    if node.name == _SERVICE:
        note(4, "SERVICE is not run")
    elif node.name == _FUNCTION:
        iri = str(node["iri"])
        if iri not in _CASTS:
            note(13, f"the function {iri} is not run; only the casts to an XSD datatype are")
    elif node.name not in READ_NODES:
        note(15, _UNREADABLE)


def _inspect_node(node: CompValue, served: frozenset[str], note: Note) -> list[object]:
    """The rows one algebra node breaks; the values the walk goes on to."""
    _check_listed(node, note)
    if _TRIPLES in node:
        _inspect_triples(node[_TRIPLES], served, note)
    skipped = (_EVALUATOR, _NOT_WALKED.get(node.name))
    # D-20: EXISTS keeps its translated pattern (with the filters nested in it) as an attribute, not an item
    return [v for key, v in (*node.items(), *vars(node).items()) if key not in skipped]


def _inspect(node: object, served: frozenset[str], note: Note) -> list[object]:
    """The rows one value of the algebra breaks, and the values inside it."""
    if isinstance(node, Path):
        return _inspect_path(node, served, note)
    if isinstance(node, CompValue):
        return _inspect_node(node, served, note)
    if type(node) is dict:  # a row of VALUES
        return list(node.values())
    if isinstance(node, list | tuple):
        return list(node)
    if not isinstance(node, _LEAVES):
        note(15, _UNREADABLE)
    return []


def check_client_query(text: str, *, served_predicates: frozenset[str]) -> tuple[QueryForm, str]:
    """The form of a client's query and the text to send the store, which is the text checked.

    Raises:
        QueryRefused: It names the first rule the query breaks (D-2's table order, row 7 last).
    """
    found: dict[int, str] = {}

    def note(row: int, message: str) -> None:
        found.setdefault(row, message)

    written = write_query(text, note)
    try:
        algebra = prepare_query(written).algebra
    except Exception:  # noqa: BLE001 -- rdflib raises parse errors, translation errors and RecursionError alike
        raise QueryRefused(NOT_A_QUERY) from None

    if algebra.name == _DESCRIBE:
        note(2, "DESCRIBE is not run; use CONSTRUCT")
    if algebra.datasetClause:
        note(3, "the service names the dataset; remove FROM and FROM NAMED")
    stack: list[object] = [algebra]
    while stack:
        stack.extend(_inspect(stack.pop(), served_predicates, note))
    if found:
        raise QueryRefused(found[min(found, key=lambda row: (row == _NOT_SERVED, row))])
    return _FORMS[algebra.name], written
