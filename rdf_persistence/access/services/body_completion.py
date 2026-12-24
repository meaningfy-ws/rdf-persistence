"""Completing a replace body with the statements its caller cannot see (fine-grained-access D-5, DD-16, DD-19).

Pure graph work, no policy: given the stored aggregate, the body and the ``(subject, predicate)`` pairs
the caller may not read in each, the body that keeps every hidden value. ``CallerGuard`` decides which
pairs those are.
"""

from rdflib import Graph, URIRef
from rdflib.term import Node

from rdf_persistence.access.services.hidden_statements import without_hidden
from rdf_persistence.core.domain.exceptions import Forbidden, InvalidBody

Hidden = set[tuple[Node, Node]]


def not_a_part_message(part: object, root: str) -> str:
    """The refusal of a body subject that is no part of the aggregate ``root``, a part the caller may not see included."""
    return f"{part} is not a part of the aggregate {root}"


def _require_whole(root: str, body: Graph, stored: Graph, seen: Graph, hidden: Hidden) -> None:
    """Refuse a body that names a part outside the caller's view, or drops one that holds a hidden statement.

    A part is named as a subject or as the object of a slot: an open slot pointed at a hidden part
    would otherwise re-attach it, and every later read would show it.

    A part of the view with a hidden statement stored and no subject in the body was dropped, or sent
    without its id and so re-minted: its hidden values would be lost.
    """
    unseen = set(stored.subjects()) - set(seen.subjects())
    present = set(body.subjects())
    named = sorted(s for s in (present | set(body.objects())) & unseen if isinstance(s, URIRef))
    if named:
        raise InvalidBody(not_a_part_message(named[0], root))
    holding = {s for s, p in stored.subject_predicates() if (s, p) in hidden}
    if holding - unseen - present:
        raise Forbidden("modify is not permitted")


def completed_body(
    root: str, body: Graph, stored: Graph | None, hidden_stored: Hidden, hidden_body: Hidden
) -> Graph:
    """``body`` plus the stored statements the caller may not see, when the body drops none and states none.

    ``stored`` is the aggregate as stored, none for a create; ``hidden_stored`` and ``hidden_body`` are
    the hidden ``(subject, predicate)`` pairs of ``stored`` and of ``body``. The statements added are
    those of the hidden slots of the parts the body names and the parts only they reach. ``body``
    itself comes back when there is nothing to add.

    Raises:
        InvalidBody: The body names a subject stored but outside the caller's view.
        Forbidden: The body drops or re-mints a part that holds a hidden statement, or states a hidden slot.
    """
    seen = None if stored is None else without_hidden(stored, [root], hidden_stored)
    if stored is not None and seen is not None:
        _require_whole(root, body, stored, seen, hidden_stored)
    _require_none_stated(body, hidden_body)
    return (
        body
        if stored is None or seen is None
        else _with(body, [t for t in stored if t not in seen])
    )


def _require_none_stated(body: Graph, hidden: Hidden) -> None:
    """Refuse a body that states a hidden slot."""
    if any((s, p) in hidden for s, p, _ in body):
        raise Forbidden("modify is not permitted")


def _with(body: Graph, kept: list[tuple[Node, Node, Node]]) -> Graph:
    """``body`` and ``kept`` as a new graph; ``body`` itself when ``kept`` is empty."""
    if not kept:
        return body
    result = Graph(identifier=body.identifier)
    for prefix, namespace in body.namespaces():
        result.bind(prefix, namespace, override=False)
    for triple in (*body, *kept):
        result.add(triple)
    return result
