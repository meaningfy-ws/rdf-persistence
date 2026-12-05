"""The only place that calls pyshacl, which parses SPARQL with rdflib on the way.

pyshacl runs SPARQL of its own: the queries of the shapes (``sh:sparql``, ``sh:select``) and the ones it
builds from a shape (``sh:closed``, ``sh:equals``, the focus nodes of a class). Each goes through rdflib's
parser, whose parse actions are not safe to run for the first time in two threads at once
(``domain.sparql_parsing``). Two ways to validate, by who knows the shapes:

* ``validate_locked`` for shapes nobody warmed up (any shapes a test brings): the whole validation holds
  the lock.
* ``warm_up`` once for a fixed set of shapes, under the lock, then ``validate_warm`` as often and as
  concurrently as needed, without it.

Why the second is safe: the race is only on the first call of a parse action. ``warm_up`` validates two
instances of every target class of the shapes, so each shape runs its queries once, and every query is
one of a fixed set of templates filled in from the shapes (the focus nodes, the ignored properties, the
paths), parsed by the same grammar elements for any data. Validating other data later calls no parse
action for the first time. What this does not cover is a shape that targets nothing a class names
(``sh:targetNode``, ``sh:targetSubjectsOf``, a SPARQL target): warm those with ``validate_locked``.
"""

import hashlib
from functools import lru_cache
from pathlib import Path

import anyio.to_thread
from pyshacl import validate
from rdflib import RDF, SH, Graph, URIRef
from rdflib.namespace import Namespace
from rdflib.term import Node

from rdf_persistence.core.domain import sparql_parsing
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import TURTLE

MAX_MESSAGES = 5
_WARM = Namespace("urn:rdf-persistence:warm-up:")
_INSTANCES = 2  # one focus node and several take different paths through the generated queries

Validation = tuple[bool, Graph, str]

# The digests of the shapes warmed in this process (``_warm_up_once``).
_WARMED_SHAPES: set[str] = set()


def _validate(data: Graph, shapes: Graph) -> Validation:
    conforms, report, text = validate(data, shacl_graph=shapes, inference="none")
    assert isinstance(report, Graph)
    return bool(conforms), report, str(text)


def validate_locked(data: Graph, shapes: Graph) -> Validation:
    """Validate ``data`` against ``shapes``, holding the parser lock for the whole validation.

    Returns ``(conforms, report graph, report text)``. ``shapes`` is added to, so pass a copy.
    """
    with sparql_parsing.SPARQL_PARSER_LOCK:
        return _validate(data, shapes)


def warm_up(shapes: Graph) -> None:
    """Parse every query that validating against ``shapes`` runs, once, under the lock."""
    data = Graph()
    for target in set(shapes.objects(None, SH.targetClass)):
        if isinstance(target, URIRef):
            for number in range(_INSTANCES):
                data.add((_WARM[f"{len(data)}-{number}"], RDF.type, target))
    scratch = Graph()
    scratch += shapes  # pyshacl adds to the shapes graph it is given
    validate_locked(data, scratch)


@lru_cache(maxsize=8)
def _shape_triples(digest: str, data: bytes) -> tuple[tuple[Node, Node, Node], ...]:
    """The triples of the Turtle ``data``, parsed once per ``digest`` and ``data`` (the cache is keyed by both).

    The digest is carried for ``_warm_up_once``, which keys its process-wide warm-up by it.
    """
    return tuple(Graph().parse(data=data, format=TURTLE))


def _read_shapes(path: Path) -> tuple[Graph, str]:
    """A graph of its own holding the shapes in ``path``, and the digest of their bytes."""
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    graph = Graph()
    graph.addN((s, p, o, graph) for s, p, o in _shape_triples(digest, data))
    return graph, digest


def load_warm_shapes(path: Path) -> Graph:
    """The shapes in the Turtle file ``path``, warmed up once per content in this process.

    Returns a graph of the caller's own. The digest is that of the bytes read, so the same content
    at two paths warms once and different content warms again.
    """
    shapes, digest = _read_shapes(path)
    _warm_up_once(shapes, digest)
    return shapes


def _warm_up_once(shapes: Graph, digest: str) -> None:
    """Warm ``shapes`` up unless this process has warmed shapes of the same digest: the warm-up's effect
    is process-wide. Read without the lock (a set lookup); decided again under it.

    The digest must be that of the bytes the shapes were parsed from (``load_warm_shapes`` sees to it):
    a wrong digest that was already warmed skips the warm-up ``validate_warm`` relies on.
    """
    if digest in _WARMED_SHAPES:
        return
    with sparql_parsing.SPARQL_PARSER_LOCK:
        if digest not in _WARMED_SHAPES:
            warm_up(shapes)
            _WARMED_SHAPES.add(digest)


def validate_warm(data: Graph, shapes: Graph) -> Validation:
    """Validate ``data`` against ``shapes`` that ``warm_up`` has seen, without the parser lock.

    Returns ``(conforms, report graph, report text)``. ``shapes`` is added to, so pass a copy.
    """
    return _validate(data, shapes)


def _local(name: Node | None) -> str:
    return str(name).rsplit("#", 1)[-1].rsplit("/", 1)[-1] if name is not None else "the body"


def _messages(report: Graph) -> str:
    """The distinct ``slot: message`` lines of a validation report, the first few."""
    lines = dict.fromkeys(
        f"{_local(report.value(r, SH.resultPath))}: {report.value(r, SH.resultMessage)}"
        for r in report.subjects(SH.resultMessage, None)
    )
    return "; ".join(list(lines)[:MAX_MESSAGES])


def _validate_on_a_copy(data: Graph, shapes: Graph) -> Validation:
    """Copy ``shapes`` and validate against the copy: the worker thread copies, not the event loop."""
    scratch = Graph()
    scratch += shapes  # pyshacl adds to the graph it is given
    return validate_warm(data, scratch)


async def require_conforms(graph: Graph, shapes: Graph) -> None:
    """Check ``graph`` against ``shapes`` that ``warm_up`` has seen, in a worker thread.

    ``shapes`` is not changed: the validation runs on a copy, as requests share the one graph.

    Raises:
        InvalidBody: A shape is violated; the message names the slots.
    """
    conforms, report, _ = await anyio.to_thread.run_sync(_validate_on_a_copy, graph, shapes)
    if not conforms:
        raise InvalidBody(_messages(report))
