"""The classes of a comment in a schema: the one source of that set (comment-activity-graph D-2)."""

from functools import lru_cache

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.schema.services import vocabulary as v


class CommentClasses(frozenset[URIRef]):
    """The comment classes a schema has, and ``others``: the IRIs of its classes that are no comment's.

    ``in`` answers for any class a record names: all but the ``others`` count as a comment's, so one
    the schema does not know and none (``None``) do. The members are the classes the schema has.
    """

    others: frozenset[URIRef]

    def __contains__(self, named: object) -> bool:
        return named is None or URIRef(str(named)) not in self.others


@lru_cache(maxsize=8)  # asked for every event of every follower and every session
def comment_class_iris(view: SchemaView) -> CommentClasses:
    """The IRIs of the toolkit's ``Comment`` and of each class below it.

    None for a schema without the discussion module, or whose ``Comment`` is the application's own,
    which the schema that declares it tells, as an own class may share the IRI.
    """
    comment = view.get_class("Comment")
    own = comment is None or comment.from_schema != v.metamodel().get_class("Comment").from_schema
    names = [] if own else view.class_descendants(comment.name)
    found = CommentClasses(
        URIRef(view.get_uri(view.get_class(name), expand=True)) for name in names
    )
    known = {URIRef(view.get_uri(name, expand=True)) for name in view.all_classes()}
    found.others = frozenset(known - {v.ANNOTATION, *found})
    return found
