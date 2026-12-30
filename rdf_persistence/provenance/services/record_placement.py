"""Where the statements of an activity record are kept (comment-activity-graph D-2)."""

from collections.abc import Sequence, Set
from dataclasses import dataclass

from rdflib import RDF
from rdflib.term import Node

from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.schema.services import vocabulary as v

# The toolkit's own vocabulary for comments in a record: two predicates and two activity classes.
COMMENT_STATEMENTS = frozenset((v.REPLIES_TO, v.TRANSITION_COMMENT, v.POST_COMMENT, v.POST_REPLY))


@dataclass(frozen=True)
class Placement:
    """A record divided: ``kept`` for the provenance graph, ``apart`` for the comment activity
    graph; ``home_is_apart`` says that the latter holds the record's home."""

    kept: list[Triple]
    apart: list[Triple]
    home_is_apart: bool


def _parts(triples: Sequence[Triple]) -> tuple[Set[Node], Set[Node]]:
    """The part nodes of a record, and those among them that are comment parts."""
    parts = {o for _, p, o in triples if p in (v.HAS_GENERATION, v.HAS_INVALIDATION)}
    typed = {s for s, p, o in triples if (p, o) == (v.ENTITY_CLASS, v.ANNOTATION)}
    return parts, parts & typed


def _is_comment_statement(triple: Triple, comment_parts: Set[Node], comments: Set[Node]) -> bool:
    """Whether a statement of a mixed record is about or names one of its comments (D-2 item 2)."""
    s, p, o = triple
    # An object that is a comment part makes the statement the link to it.
    return (
        s in comment_parts
        or o in comment_parts | comments
        or (o if p == RDF.type else p) in COMMENT_STATEMENTS
    )


def _divided(triples: Sequence[Triple], comment_parts: Set[Node]) -> Placement:
    """The two halves of a mixed record."""
    comments = {o for s, p, o in triples if p == v.ENTITY and s in comment_parts}
    kept: list[Triple] = []
    apart: list[Triple] = []
    for triple in triples:
        (apart if _is_comment_statement(triple, comment_parts, comments) else kept).append(triple)
    return Placement(kept, apart, False)


def placed(triples: Sequence[Triple]) -> Placement:
    """Divide the ``triples`` of one record, before or after skolemisation (D-2).

    A record whose parts are all comment parts (class ``oa:Annotation``) goes apart whole, one with
    none stays whole, and of a mixed one only the statements about its comments go apart.
    """
    parts, comment_parts = _parts(triples)
    if not comment_parts:
        return Placement(list(triples), [], False)
    if comment_parts == parts:
        return Placement([], list(triples), True)
    return _divided(triples, comment_parts)
