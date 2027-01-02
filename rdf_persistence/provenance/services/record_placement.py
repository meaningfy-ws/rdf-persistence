"""Where the statements of an activity record are kept (comment-activity-graph D-2)."""

from collections.abc import Container, Sequence, Set

from rdflib import RDF, URIRef
from rdflib.namespace import PROV
from rdflib.term import Node

from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.schema.services import vocabulary as v

# The toolkit's own vocabulary for comments in a record: two predicates and two activity classes.
COMMENT_STATEMENTS = frozenset((v.REPLIES_TO, v.TRANSITION_COMMENT, v.POST_COMMENT, v.POST_REPLY))


class Placement:
    """A record divided: ``kept`` for the provenance graph, ``apart`` for the comment activity
    graph; ``home_is_apart`` says that the latter holds the record's home.
    A plain class, as ``Served`` is: it holds the triples of one commit, which a generated model
    does not."""

    def __init__(self, kept: list[Triple], apart: list[Triple], home_is_apart: bool) -> None:
        self.kept = kept
        self.apart = apart
        self.home_is_apart = home_is_apart

    def moved(self, comments: Set[str]) -> "Placement":
        """This with the statements that name one of ``comments``, by IRI or as a whole text, apart."""
        kept = [t for t in self.kept if str(t[2]) not in comments]
        goes = [t for t in self.kept if str(t[2]) in comments]
        return Placement(kept, [*self.apart, *goes], self.home_is_apart)


def _subjects(triples: Sequence[Triple], predicate: Node, objects: Set[Node]) -> Set[Node]:
    return {s for s, p, o in triples if p == predicate and o in objects}


def _objects(triples: Sequence[Triple], subjects: Set[Node], predicate: Node) -> Set[Node]:
    return {o for s, p, o in triples if p == predicate and s in subjects}


def _parts(triples: Sequence[Triple]) -> Set[Node]:
    """The part nodes of a record."""
    return {o for _, p, o in triples if p in (v.HAS_GENERATION, v.HAS_INVALIDATION)}


def _command_statements(triples: Sequence[Triple], parts: Set[Node]) -> Set[Triple]:
    """What the record of a comment command says of the command itself (D-35); none for another.

    That is all but what is known to stay, so a slot that is not known is among them: the slots of
    ``Activity``, which the session fills, ``rp:Activity``, the ``parts`` and the delegation.
    """
    commands = _subjects(triples, RDF.type, COMMENT_STATEMENTS)
    if not commands:
        return frozenset()
    agents = _objects(triples, commands, v.SERVICE_AGENT)
    others = parts | agents | _objects(triples, agents, PROV.qualifiedDelegation)
    stays = {
        (s, p, o)
        for s, p, o in triples
        if s in commands and (p in v.SESSION_FILLED_PREDICATES or (p, o) == (RDF.type, v.ACTIVITY))
    }
    return {t for t in triples if t[0] not in others} - stays


def _comment_statements(
    triples: Sequence[Triple], comment_parts: Set[Node], comments: Set[Node]
) -> Set[Triple]:
    """The statements of a record that are about or name one of its comments (D-2 item 2)."""
    about = comment_parts | comments  # an object that is a comment part makes the link to it
    return {
        (s, p, o)
        for s, p, o in triples
        if s in comment_parts or o in about or p in COMMENT_STATEMENTS
    }


def of_a_comment(named: str | None, comment_classes: Container[Node]) -> bool:
    """Whether the class IRI ``named`` for an aggregate, None for none, counts as a comment's."""
    return named is None or URIRef(named) == v.ANNOTATION or URIRef(named) in comment_classes


def _comments(
    triples: Sequence[Triple], parts: Set[Node], comment_classes: Container[Node]
) -> Set[Node]:
    """The entities a part gives a comment's class or no class."""
    named = [(s, o) for s, p, o in triples if p == v.ENTITY_CLASS]
    of_comments = {s for s, o in named if of_a_comment(str(o), comment_classes)}
    classless = parts - {s for s, _ in named}
    return _objects(triples, (parts & of_comments) | classless, v.ENTITY)


def placed(triples: Sequence[Triple], comment_classes: Container[Node] = frozenset()) -> Placement:
    """Divide the ``triples`` of one record, before or after skolemisation (D-2).

    A comment part is one whose entity a part gives the class ``oa:Annotation`` or one in
    ``comment_classes``, or no class. A record whose parts are all comment parts goes apart whole; of
    any other, the statements about its comments and what a comment command says of itself go apart.
    """
    parts = _parts(triples)
    comments = _comments(triples, parts, comment_classes)
    comment_parts = parts & _subjects(triples, v.ENTITY, comments)
    if parts and comment_parts == parts:
        return Placement([], list(triples), True)
    goes = _comment_statements(triples, comment_parts, comments) | _command_statements(
        triples, parts
    )
    return Placement(
        [t for t in triples if t not in goes], [t for t in triples if t in goes], False
    )
