"""The size of a document as the body a REST client sends for it, and the refusal of one too large (#1324)."""

import json
from typing import Any

from rdf_persistence.api.services.document_scope import PLAIN_ID, TYPE_KEYS
from rdf_persistence.core.domain.exceptions import PayloadTooLarge

# what a ``GET`` answers at the root and a ``PUT`` need not name: the write knows the IRI and the class
ROOT_KEYS = frozenset({PLAIN_ID, *TYPE_KEYS})


def body_too_large(limit: int) -> PayloadTooLarge:
    """The refusal of a body of more than ``limit`` bytes."""
    return PayloadTooLarge(f"a body holds at most {limit} bytes")


def compact(document: dict[str, Any]) -> bytes:
    """``document`` as compact as a client may send it, so that nothing REST accepts is refused."""
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode()


def require_sendable(data: bytes, limit: int) -> None:
    """Refuse a document REST would not take as a body.

    Raises:
        PayloadTooLarge: ``data`` is over ``limit`` bytes.
    """
    if len(data) > limit:
        raise body_too_large(limit)


def changed_document(
    seen: dict[str, Any], patch: dict[str, Any], not_sent: frozenset[str] = ROOT_KEYS
) -> bytes:
    """The compact JSON a REST client sends to replace ``seen``, its plain JSON read, with the slots of ``patch`` changed.

    A ``null`` removes its slot. ``not_sent`` are the keys of the read a ``PUT`` may not name, or need not.
    """
    kept = {key: value for key, value in seen.items() if key not in not_sent}
    return compact({key: value for key, value in {**kept, **patch}.items() if value is not None})
