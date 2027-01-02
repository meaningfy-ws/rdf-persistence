"""The rules an upload's ``multipart/form-data`` body and document must meet (split-the-api-kit D-9 steps 1 and 2).

The parts are read as the body arrives by ``multipart_stream.parse_stream``. This module holds what
it and the upload share: the part names, ``checked_file_name`` and ``refuse_service_slots``.
"""

import json
import re
from collections.abc import Iterable

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.files.domain.blob_keys import DELETE_CHARACTER

MULTIPART = "multipart/form-data"
FILE, DOCUMENT = "file", "document"
OCTET_STREAM = "application/octet-stream"
MAX_NAME_BYTES = 255
# The slots of ``StoredFile`` the service sets and a client's document may not name (``file_key`` is
# ``internal``: the document parser refuses it already).
SERVICE_SLOTS = ("file_name", "media_type", "byte_size", "sha256", "uploaded", "uploaded_by")
_PATH_SEPARATORS = re.compile(r"[\\/]")


def has_control(text: str) -> bool:
    """Whether ``text`` holds a control character (U+0000 to U+001F, U+007F)."""
    return any(ord(c) < ord(" ") or c == DELETE_CHARACTER for c in text)


def checked_file_name(name: str) -> str | None:
    """``name`` stripped of any path, or ``None`` when nothing is left.

    Raises:
        InvalidBody: The name holds a control character (U+0000 to U+001F, U+007F), is not UTF-8
            or is longer than 255 bytes in UTF-8.
    """
    bare = _PATH_SEPARATORS.split(name)[-1]
    if has_control(bare):
        raise InvalidBody("the file name holds a control character")
    try:
        size = len(bare.encode("utf-8"))
    except UnicodeEncodeError:
        raise InvalidBody("the file name is not UTF-8") from None
    if size > MAX_NAME_BYTES:
        raise InvalidBody(f"the file name is longer than {MAX_NAME_BYTES} bytes")
    return bare or None


def refuse_service_slots(document: bytes, filled: Iterable[str] = ()) -> None:
    """Raise unless the JSON ``document`` names none of the slots the service sets and none of the ``filled`` ones, by JSON name.

    Raises:
        InvalidBody: A key names one of ``SERVICE_SLOTS`` or of ``filled``; the message names it.
    """
    try:
        body = json.loads(document)
    except (ValueError, RecursionError):  # the second: brackets nested past the parser
        return  # ``Documents.parse`` refuses it, with its own words
    if isinstance(body, dict):
        for slot in SERVICE_SLOTS:
            if slot in body:
                raise InvalidBody(f"{slot} is set by the service and may not be in the document")
        for slot in filled:
            if slot in body:
                raise InvalidBody(
                    f"{slot} is filled from the file's bytes and may not be in the document"
                )
