"""A partial plain body merged into the JSON-LD its caller sees (graphql-read-write D-8).

The merge is on the document, not on the triples: what the patch does not name stays as it was
rendered, datatypes and language tags included.
"""

from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.api.services.document_scope import PLAIN_ID, TYPE_KEYS
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.services.artifacts import CONTEXT_KEY, ID_KEY, TYPE_KEY


def merged(
    documents: Documents, visible: dict[str, Any], patch: dict[str, Any], kind: ClassDefinition
) -> dict[str, Any]:
    """``visible``, the JSON-LD of an aggregate of ``kind``, with the keys ``patch`` names.

    A named key holds its value typed as a plain JSON body's, whole; ``null`` drops it. A type or an
    identifier is set, never dropped: the parse of the result judges it, as it does a replacement.
    The result is a JSON-LD body; ``visible`` and ``patch`` are left as they are.

    Raises:
        InvalidBody: A key is no slot of the class or names an ``internal`` one, ``null`` or not,
            or a value or type is one a plain JSON body cannot have.
    """
    typed = documents.typed_document(patch, kind)
    result = dict(visible)
    for key, value in patch.items():
        if key != CONTEXT_KEY:  # the document keeps its own
            _set(result, key, value, typed)
    return result


def _set(result: dict[str, Any], key: str, value: Any, typed: dict[str, Any]) -> None:
    """One key of a patch on ``result``; ``typed`` is the patch as a JSON-LD document."""
    if key in TYPE_KEYS:
        result[TYPE_KEYS[0]] = typed[TYPE_KEY]
    elif key in (PLAIN_ID, ID_KEY):
        result[PLAIN_ID] = value
    elif value is None:
        result.pop(key, None)
    else:
        result[key] = typed[key]
