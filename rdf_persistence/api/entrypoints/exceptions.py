"""What an entrypoint raises for another to answer (graphql-rest-coverage D-44)."""

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.discussion.domain.generated.rp_discussion import Comment


class AppliedUnread(Exception):  # noqa: N818 -- it reports a stored write (graphql-rest-coverage D-2)
    """A write is stored, or was already so, but the read after it failed: raised from the read's error."""

    def __init__(self, iri: str, version: str, cls: ClassDefinition) -> None:
        super().__init__(f"{iri} is stored at {version}, but the read after it failed")
        self.iri, self.version = iri, version
        self.cls = cls  # the served class: the stored one is unread


class CommentUnread(Exception):  # noqa: N818 -- it reports a stored write (graphql-rest-coverage D-74)
    """A comment is stored, but the read of its thread failed: raised from the read's error."""

    def __init__(self, comment: Comment) -> None:
        super().__init__(f"{comment.id} is stored, but the read of its thread failed")
        self.comment = comment  # as it was sent
