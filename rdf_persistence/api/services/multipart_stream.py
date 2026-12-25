"""The parts of an upload's ``multipart/form-data`` body, parsed as the body arrives (file-routes-per-class D-10).

``parse_stream`` feeds the chunks of a body to ``python_multipart``'s parser and keeps the ``document``
part in memory (bounded by ``max_document_bytes``) and the ``file`` part in a spooled file (1 MiB in
memory, the rest on disk), counting its size and SHA-256 as it goes. A malformed body, a part too many
or too few, a part over its bound, an encoding it cannot decode and a file name that breaks
``checked_file_name`` are refused here, as ``multipart_upload`` states the rules.

shortcut: the spool is written on the event loop, a 64 KiB chunk at a time; move it to a thread if a
slow disk shows up in a trace.
"""

import binascii
import hashlib
import re
from collections.abc import AsyncIterable, Callable
from dataclasses import dataclass
from email import policy
from email.message import EmailMessage
from tempfile import SpooledTemporaryFile
from typing import BinaryIO, cast

from python_multipart import MultipartParser
from python_multipart.exceptions import FormParserError, MultipartParseError

from rdf_persistence.api.services.multipart_upload import (
    DOCUMENT,
    FILE,
    MULTIPART,
    OCTET_STREAM,
    checked_file_name,
    has_control,
)
from rdf_persistence.core.domain.exceptions import InvalidBody, PayloadTooLarge

SPOOL_BYTES = 1024 * 1024
NESTED, BASE64 = (
    "multipart",
    "base64",
)  # a part that is itself multipart is refused; the one encoding decoded
MAX_BOUNDARY = 70
IDENTITY_ENCODINGS = frozenset({"7bit", "8bit", "binary"})
_LAST_LATIN_1 = "\xff"  # the download sends the media type as a header, in latin-1
_WHITESPACE = re.compile(rb"\s+")


@dataclass
class UploadParts:
    """What an upload's body held: the document, the file in a spool (at its start; the caller closes it), its name and media type, size and SHA-256."""

    document: bytes
    file: BinaryIO
    name: str | None
    media_type: str
    size: int
    sha256: str


class _Base64:
    """A base64 decoder fed chunk by chunk: it holds back what does not fill a group of four characters."""

    def __init__(self) -> None:
        self._rest = b""

    def feed(self, data: bytes) -> bytes:
        text = self._rest + _WHITESPACE.sub(b"", data)
        usable = len(text) - len(text) % 4
        self._rest = text[usable:]
        try:
            return binascii.a2b_base64(text[:usable], strict_mode=True)
        except binascii.Error:
            raise InvalidBody("a part is not valid base64") from None

    def end(self) -> bytes:
        if self._rest:
            raise InvalidBody("a part is not valid base64")
        return b""


def _decoder_of(encoding: str) -> _Base64 | None:
    """The decoder a part's ``Content-Transfer-Encoding`` needs (none for the identity encodings)."""
    encoding = encoding.strip().lower()
    if encoding not in IDENTITY_ENCODINGS | {BASE64}:
        raise InvalidBody(f"the transfer encoding {encoding} is not taken")
    return _Base64() if encoding == BASE64 else None


def _file_headers(part: EmailMessage) -> tuple[str | None, str]:
    """The checked file name (none when it has none) and the media type of the ``file`` part."""
    raw_name = part.get_filename()
    # the download sends it as a header, which cannot end in a space (RFC 9110, 5.5)
    media_type = str(part["content-type"] or OCTET_STREAM).rstrip(" ")
    if has_control(media_type):
        raise InvalidBody("the file's media type holds a control character")
    if any(char > _LAST_LATIN_1 for char in media_type):
        raise InvalidBody("the file's media type holds a character above U+00FF")
    return None if raw_name is None else checked_file_name(raw_name), media_type


def _headers_of(content_type: str) -> EmailMessage:
    if has_control(content_type):
        raise InvalidBody("the Content-Type header is not valid")
    message = EmailMessage(policy=policy.HTTP)
    message["content-type"] = content_type
    return message


class _Reader:
    """The callbacks of one parse: they sort the parts and take what each holds."""

    def __init__(self, max_file_bytes: int, max_document_bytes: int) -> None:
        self._limits = {FILE: max_file_bytes, DOCUMENT: max_document_bytes}
        self._document = bytearray()
        # kept open past the parse: the caller closes it (``parse_stream`` on a refusal)
        self.file = cast(BinaryIO, SpooledTemporaryFile(max_size=SPOOL_BYTES))  # noqa: SIM115 -- outlives this block, the caller closes it
        self._digest = hashlib.sha256()
        self._size = 0
        self._seen: list[str] = []
        self._current: str | None = None
        self._decoder: _Base64 | None = None
        self._headers: list[tuple[str, str]] = []
        self._field = bytearray()
        self._value = bytearray()
        self._name: str | None = None
        self._media_type = OCTET_STREAM
        self.ended = False

    def callbacks(self) -> dict[str, Callable[..., None]]:
        return {
            "on_part_begin": self._part_begin,
            "on_header_field": lambda data, start, end: self._field.extend(data[start:end]),
            "on_header_value": lambda data, start, end: self._value.extend(data[start:end]),
            "on_header_end": self._header_end,
            "on_headers_finished": self._headers_finished,
            "on_part_data": lambda data, start, end: self._data(data[start:end]),
            "on_part_end": self._part_end,
            "on_end": self._end,
        }

    def _part_begin(self) -> None:
        if len(self._seen) == len(self._limits):
            raise InvalidBody(f"the body takes exactly the parts {FILE} and {DOCUMENT}, once each")
        self._headers, self._current, self._decoder = [], None, None

    def _header_end(self) -> None:
        try:
            self._headers.append((self._field.decode().lower(), self._value.decode()))
        except UnicodeDecodeError:
            raise InvalidBody("a part header is not UTF-8") from None
        self._field.clear()
        self._value.clear()

    def _headers_finished(self) -> None:
        part = EmailMessage(policy=policy.HTTP)
        try:
            for name, value in self._headers:
                part[name] = value
        except ValueError:
            raise InvalidBody("a part header is not valid") from None
        named = part.get_param("name", header="content-disposition")
        if not isinstance(named, str) or named not in self._limits or named in self._seen:
            raise InvalidBody(f"the body takes exactly the parts {FILE} and {DOCUMENT}, once each")
        if part.get_content_maintype() == NESTED and part["content-type"]:
            raise InvalidBody("a part of the body is not valid")
        self._decoder = _decoder_of(str(part["content-transfer-encoding"] or "7bit"))
        self._current = named
        self._seen.append(named)
        if named == FILE:
            self._name, self._media_type = _file_headers(part)

    def _data(self, data: bytes) -> None:
        if self._current is None:
            raise InvalidBody("a part of the body is not valid")
        self._take(self._decoder.feed(data) if self._decoder else data)

    def _part_end(self) -> None:
        if self._decoder:
            self._take(self._decoder.end())

    def _take(self, data: bytes) -> None:
        held = self._size if self._current == FILE else len(self._document)
        if held + len(data) > self._limits[self._current or FILE]:
            raise PayloadTooLarge(
                f"the {self._current} part holds at most {self._limits[self._current or FILE]} bytes"
            )
        if self._current == FILE:
            self._size += len(data)
            self._digest.update(data)
            self.file.write(data)
        else:
            self._document.extend(data)

    def _end(self) -> None:
        self.ended = True

    def parts(self) -> UploadParts:
        if not self.ended or set(self._seen) != set(self._limits):
            raise InvalidBody(f"the body takes exactly the parts {FILE} and {DOCUMENT}, once each")
        self.file.seek(0)
        return UploadParts(
            bytes(self._document),
            self.file,
            self._name,
            self._media_type,
            self._size,
            self._digest.hexdigest(),
        )


async def parse_stream(
    content_type: str,
    chunks: AsyncIterable[bytes],
    *,
    max_file_bytes: int,
    max_document_bytes: int,
) -> UploadParts:
    """The two parts of the ``multipart/form-data`` body ``chunks`` yields, whose ``Content-Type`` header value is ``content_type``.

    The caller closes ``UploadParts.file``; on a refusal it is closed here.

    Raises:
        InvalidBody: The header or the body is not valid multipart (a body without its closing
            boundary included), is not exactly one ``file`` and one ``document`` part, a part
            is encoded in a way that does not decode, the file name breaks ``checked_file_name``,
            or the file's media type holds a control character or one above U+00FF.
        PayloadTooLarge: The ``document`` part is over ``max_document_bytes`` or the ``file`` part
            over ``max_file_bytes``, once decoded.
    """
    headers = _headers_of(content_type)
    boundary = headers.get_param("boundary")
    if headers.get_content_type() != MULTIPART or not isinstance(boundary, str):
        raise InvalidBody("the body is not valid multipart/form-data")
    if not 1 <= len(boundary) <= MAX_BOUNDARY:  # RFC 2046: one to seventy characters
        raise InvalidBody("the body is not valid multipart/form-data")
    reader = _Reader(max_file_bytes, max_document_bytes)
    try:
        parser = MultipartParser(boundary.encode("latin-1", "replace"), reader.callbacks())  # type: ignore[arg-type]  # -- a plain dict where the parser declares a TypedDict
        async for chunk in chunks:
            parser.write(chunk)
        parser.finalize()
        return reader.parts()
    except (MultipartParseError, FormParserError):
        reader.file.close()
        raise InvalidBody("the body is not valid multipart/form-data") from None
    except BaseException:
        reader.file.close()
        raise
