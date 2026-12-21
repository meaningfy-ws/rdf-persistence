"""The class a comment is built and read as, and the extension values it takes (model-extension D-9).

A schema may declare an extension of the toolkit's ``Comment`` (``rp_extends: Comment``): a subclass
that adds the consumer's slots. ``comment_class`` finds it, ``with_fields`` builds a comment of it
from the values a caller sent, checking them in the same call. Nothing here is stored or kept.
"""

from collections.abc import Mapping

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import ValidationError

from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.persistence.services.generated_models import GeneratedModels
from rdf_persistence.schema.services.schema_families import extension_of


def comment_class(view: SchemaView, models: GeneratedModels) -> type[Comment]:
    """The generated class of the schema's declared extension of ``Comment``, else ``Comment``."""
    found = models.named(extension_of(view, Comment.__name__))
    assert issubclass(found, Comment)
    return found


def _check_keys(comment_cls: type[Comment], fields: Mapping[str, object]) -> None:
    if comment_cls is Comment:
        raise InvalidBody("the schema declares no extension of Comment")
    own = set(comment_cls.model_fields) - set(Comment.model_fields)
    for key in fields:
        if key not in own:
            raise InvalidBody(f"fields.{key}: not a slot that {comment_cls.__name__} adds")


def with_fields(
    comment_cls: type[Comment], fields: Mapping[str, object] | None, **slots: object
) -> Comment:
    """``comment_cls(**slots, **fields)``.

    Raises:
        InvalidBody: ``fields`` is not an object; it is given and the schema declares no extension of ``Comment``; a key
            is not a slot the extension adds (a toolkit slot included); or a value is refused, the
            message naming its location.
    """
    if fields is not None and not isinstance(fields, Mapping):
        raise InvalidBody("fields must be an object")
    if not fields:
        return comment_cls(**slots)
    _check_keys(comment_cls, fields)
    try:
        return comment_cls(**slots, **fields)
    except ValidationError as refused:
        first = refused.errors()[0]
        place = ".".join(str(part) for part in first["loc"])
        raise InvalidBody(f"fields.{place}: {first['msg']}") from refused
