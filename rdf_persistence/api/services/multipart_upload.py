"""The parts of an upload's ``multipart/form-data`` body, and the rules they must meet (split-the-api-kit D-9 steps 1 and 2).

``parse_multipart`` turns a body into its two parts, the ``document`` and the ``file``, with the
standard library's ``email`` parser: no new dependency, and the caller has bounded the body before a
byte of it is parsed. A malformed body, a part too many or too few, a part over its bound and a file
name that breaks ``checked_file_name`` are refused here.
"""

import hashlib
import json
import re
from email import policy
from email.message import EmailMessage, MIMEPart
from email.parser import BytesFeedParser
from typing import cast

from rdf_persistence.core.domain.exceptions import InvalidBody, PayloadTooLarge
from rdf_persistence.files.domain.blob_keys import DELETE_CHARACTER

MULTIPART = "multipart/form-data"
FILE, DOCUMENT = "file", "document"
EXPECTED_PARTS = frozenset({FILE, DOCUMENT})
OCTET_STREAM = "application/octet-stream"
MAX_NAME_BYTES = 255
# The slots of ``StoredFile`` the service sets and a client's document may not name (``file_key`` is
# ``internal``: the document parser refuses it already).
SERVICE_SLOTS = ("file_name", "media_type", "byte_size", "sha256", "uploaded", "uploaded_by")
_PATH_SEPARATORS = re.compile(r"[\\/]")

Parts = tuple[bytes, bytes, str | None, str]
"""The document's bytes, the file's bytes, its file name (none when the part has none) and its media type."""


def _has_control(text: str) -> bool:
    return any(ord(c) < ord(" ") or c == DELETE_CHARACTER for c in text)


def checked_file_name(name: str) -> str | None:
    """``name`` stripped of any path, or ``None`` when nothing is left.

    Raises:
        InvalidBody: The name holds a control character (U+0000 to U+001F, U+007F), is not UTF-8
            or is longer than 255 bytes in UTF-8.
    """
    bare = _PATH_SEPARATORS.split(name)[-1]
    if _has_control(bare):
        raise InvalidBody("the file name holds a control character")
    try:
        size = len(bare.encode("utf-8"))
    except UnicodeEncodeError:
        raise InvalidBody("the file name is not UTF-8") from None
    if size > MAX_NAME_BYTES:
        raise InvalidBody(f"the file name is longer than {MAX_NAME_BYTES} bytes")
    return bare or None


def _named(part: MIMEPart) -> str | None:
    name = part.get_param("name", header="content-disposition")
    return name if isinstance(name, str) else None


def parse_multipart(
    content_type: str, body: bytes, *, max_file_bytes: int, max_document_bytes: int
) -> Parts:
    """The two parts of a ``multipart/form-data`` ``body`` whose ``Content-Type`` header value is ``content_type``.

    Raises:
        InvalidBody: The body is not valid multipart (the parser reports a defect, as for a body
            without its closing boundary), is not exactly one ``file`` and one ``document`` part,
            or the file name breaks ``checked_file_name``.
        PayloadTooLarge: The ``document`` part is over ``max_document_bytes`` or the ``file`` part
            over ``max_file_bytes``.
    """
    by_name = _parts_of(content_type, body)
    document = _bounded(by_name[DOCUMENT], DOCUMENT, max_document_bytes)
    content = _bounded(by_name[FILE], FILE, max_file_bytes)
    raw_name = by_name[FILE].get_filename()
    name = None if raw_name is None else checked_file_name(raw_name)
    media_type = str(by_name[FILE].get("content-type") or OCTET_STREAM)
    if _has_control(media_type):
        raise InvalidBody("the file's media type holds a control character")
    return document, content, name, media_type


def parsed_upload(
    content_type: str, body: bytes, *, max_file_bytes: int, max_document_bytes: int
) -> tuple[bytes, bytes, str | None, str, tuple[int, str]]:
    """``parse_multipart``'s parts and the file's size and SHA-256, all computed in the calling thread (off the event loop)."""
    document, content, name, media_type = parse_multipart(
        content_type, body, max_file_bytes=max_file_bytes, max_document_bytes=max_document_bytes
    )
    return document, content, name, media_type, (len(content), hashlib.sha256(content).hexdigest())


def _message_of(content_type: str, body: bytes) -> EmailMessage:
    """``body`` parsed as the multipart message its ``Content-Type`` header value says it is.

    Raises:
        InvalidBody: The header has a control character, or the parser finds the body is no
            ``multipart/form-data`` or reports a defect.
    """
    if _has_control(content_type):
        raise InvalidBody("the Content-Type header is not valid")
    header = content_type.encode("latin-1", "replace")
    parser = BytesFeedParser(policy=policy.HTTP)
    parser.feed(b"Content-Type: " + header + b"\r\nMIME-Version: 1.0\r\n\r\n")
    parser.feed(body)  # the header and the body are fed apart: no joined copy of the body
    # the HTTP policy builds ``EmailMessage``s, which the stubs do not say
    message = cast(EmailMessage, parser.close())
    if message.get_content_type() != MULTIPART or not message.is_multipart() or message.defects:
        raise InvalidBody("the body is not valid multipart/form-data")
    return message


def _parts_of(content_type: str, body: bytes) -> dict[str | None, MIMEPart]:
    """The two parts of ``body`` by name: ``file`` and ``document``, once each, none nested or defective."""
    parts = list(_message_of(content_type, body).iter_parts())
    if any(part.defects or part.is_multipart() for part in parts):
        raise InvalidBody("a part of the body is not valid")
    by_name = {_named(part): part for part in parts}
    if len(parts) != len(EXPECTED_PARTS) or set(by_name) != EXPECTED_PARTS:
        raise InvalidBody(f"the body takes exactly the parts {FILE} and {DOCUMENT}, once each")
    return by_name


def _bounded(part: MIMEPart, name: str, limit: int) -> bytes:
    """The bytes of ``part``, if there are at most ``limit`` of them.

    Raises:
        PayloadTooLarge: The part holds more.
    """
    payload = cast(bytes, part.get_payload(decode=True))
    if len(payload) > limit:
        raise PayloadTooLarge(f"the {name} part holds at most {limit} bytes")
    return payload


def refuse_service_slots(document: bytes) -> None:
    """Raise unless the JSON ``document`` names none of the slots the service sets.

    Raises:
        InvalidBody: A key names one of ``SERVICE_SLOTS``; the message names it.
    """
    try:
        body = json.loads(document)
    except ValueError:
        return  # ``Documents.parse`` refuses it, with its own words
    if isinstance(body, dict):
        for slot in SERVICE_SLOTS:
            if slot in body:
                raise InvalidBody(f"{slot} is set by the service and may not be in the document")
