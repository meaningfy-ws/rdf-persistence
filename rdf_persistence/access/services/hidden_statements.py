"""Leaving hidden statements out of a stored graph (fine-grained-access D-4, DD-2).

Pure graph work, no policy: given the ``(subject, predicate)`` pairs a caller may not read, the graph
without them and without every subject only they reached. ``CallerGuard`` decides which pairs those are.
"""

from collections.abc import Iterable, Iterator

from rdflib import BNode, Graph, URIRef
from rdflib.term import Node


def _linked(graph: Graph, subject: Node, predicate: Node | None) -> Iterator[Node]:
    """The objects of ``subject`` (with ``predicate``, or any) that are themselves subjects: IRIs and blank nodes."""
    return (obj for obj in graph.objects(subject, predicate) if isinstance(obj, URIRef | BNode))


def _reachable(graph: Graph, starts: Iterable[Node]) -> set[Node]:
    """``starts`` and every subject ``graph`` links to from them, through any chain of objects."""
    seen: set[Node] = set(starts)
    pending: list[Node] = list(seen)
    while pending:
        for obj in _linked(graph, pending.pop(), None):
            if obj not in seen:
                seen.add(obj)
                pending.append(obj)
    return seen


def _behind(graph: Graph, hidden: set[tuple[Node, Node]]) -> set[Node]:
    """Every subject ``graph`` links to, through any chain, from the objects of the ``hidden`` pairs."""
    behind: set[Node] = set()
    for subject, predicate in hidden:
        for obj in _linked(graph, subject, predicate):
            if obj not in behind:
                behind |= _reachable(graph, [obj])
    return behind


def without_hidden(graph: Graph, roots: Iterable[str], hidden: set[tuple[Node, Node]]) -> Graph:
    """``graph`` without the statements of the ``hidden`` pairs and the parts only they reached from ``roots``."""
    kept = Graph(identifier=graph.identifier)
    for prefix, namespace in graph.namespaces():
        kept.bind(prefix, namespace, override=False)
    for s, p, o in graph:
        if (s, p) not in hidden:
            kept.add((s, p, o))
    starts = [URIRef(root) for root in roots]
    # Everything a hidden value reaches, unless a root still reaches it through an open slot.
    # Not "whatever the roots miss": the tracking subjects are not reached from them either.
    for subject in _behind(graph, hidden) - _reachable(kept, starts):
        kept.remove((subject, None, None))
    return kept
