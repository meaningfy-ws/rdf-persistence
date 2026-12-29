"""What an entrypoint raises for another to answer (graphql-rest-coverage D-44)."""

from collections.abc import Awaitable

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.discussion.domain.generated.rp_discussion import Comment


class StoredUnread(Exception):  # noqa: N818 -- it reports a stored write (graphql-rest-coverage D-2)
    """A write is stored, or was already so, but the read after it failed: raised from the read's error."""


class AppliedUnread(StoredUnread):
    """The write of an aggregate."""

    def __init__(self, iri: str, version: str, cls: ClassDefinition) -> None:
        super().__init__(f"{iri} is stored at {version}, but the read after it failed")
        self.iri, self.version = iri, version
        self.cls = cls  # the served class: the stored one is unread


class CommentUnread(StoredUnread):
    """The write of a comment, whose thread is what could not be read (D-74)."""

    def __init__(self, comment: Comment) -> None:
        super().__init__(f"{comment.id} is stored, but the read of its thread failed")
        self.comment = comment  # as it was sent


async def or_read_error[T](write: Awaitable[T]) -> T:
    """What ``write`` answers; the read's own error when the read after it failed, as REST reports it (D-80)."""
    try:
        return await write
    except StoredUnread as unread:
        assert unread.__cause__ is not None, "it is raised from the read's error"
        raise unread.__cause__  # noqa: B904 -- the read's own error, with the cause it has
