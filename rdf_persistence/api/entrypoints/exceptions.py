"""What an entrypoint raises for another to answer (graphql-rest-coverage D-44)."""

from linkml_runtime.linkml_model.meta import ClassDefinition


class AppliedUnread(Exception):  # noqa: N818 -- it reports a stored write (graphql-rest-coverage D-2)
    """A write is stored, but the read after it failed: raised from the read's error."""

    def __init__(self, iri: str, version: str, cls: ClassDefinition) -> None:
        super().__init__(f"{iri} is stored at {version}, but the read after it failed")
        self.iri, self.version = iri, version
        self.cls = cls  # the served class: the stored one is unread
