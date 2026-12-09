"""The representation of an aggregate listing and the lines of its NDJSON stream (catalogue-port D-13, RISK-5)."""

import json
import logging

import pytest

from rdf_persistence.api.entrypoints.catalogue_routes import (
    Batch,
    accepted_aggregate_listing_type,
    ndjson_lines,
)
from rdf_persistence.core.domain.exceptions import NotAcceptable
from rdf_persistence.core.domain.media import JSON, JSON_LD, NDJSON, TURTLE
from rdf_persistence.persistence.services.generated.rp_persistence_services import KeysetPosition

pytestmark = pytest.mark.spec("rp-catalogue", "The stream gives every match")

A, B, C = ({"label": name} for name in "ABC")
AFTER_B = KeysetPosition(after_root="https://ex.org/b")


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", "a listing in NDJSON"
)
@pytest.mark.parametrize(
    ("accept", "summary", "served"),
    [
        (None, False, JSON),
        (NDJSON, False, NDJSON),
        (NDJSON, True, NDJSON),
        (f"{JSON_LD}, {NDJSON};q=0.5", False, JSON_LD),
        (f"{JSON};q=0.5, {NDJSON}", False, NDJSON),
        (JSON_LD, False, JSON_LD),
        (JSON_LD, True, None),
        (TURTLE, False, None),
    ],
    ids=[
        "none-is-json",
        "ndjson",
        "ndjson-with-fields",
        "json-ld-ranked-higher",
        "ndjson-ranked-higher",
        "json-ld-without-fields",
        "json-ld-with-fields-is-refused",
        "turtle-is-refused",
    ],
)
def test_an_aggregate_listing_is_served_as_json_json_ld_or_ndjson_and_a_summary_one_not_as_json_ld(
    accept: str | None, summary: bool, served: str | None
) -> None:  # D-13, error matrix
    if served is None:
        with pytest.raises(NotAcceptable):
            accepted_aggregate_listing_type(accept, summary=summary)
    else:
        assert accepted_aggregate_listing_type(accept, summary=summary) == served, (
            f"{accept!r} asks for {served}"
        )


class Pages:
    """The pages after the first, by the position each is asked after; a ``None`` page is a store failure."""

    def __init__(self, *pages: Batch | None) -> None:
        self.pages = list(pages)
        self.asked: list[KeysetPosition] = []

    async def __call__(self, after: KeysetPosition) -> Batch:
        self.asked.append(after)
        page = self.pages.pop(0)
        if page is None:
            raise RuntimeError("the store went away")
        return page


class Client:
    """A client that goes away after ``stays`` questions whether it is still there."""

    def __init__(self, stays: int = 99) -> None:
        self.stays = stays

    async def __call__(self) -> bool:
        self.stays -= 1
        return self.stays < 0


async def read(
    first: Batch, more: Pages, client: Client | None = None
) -> tuple[list[dict], BaseException | None]:
    """The items the lines hold, and what ended the stream if it did not end by itself."""
    lines: list[bytes] = []
    failure = None
    try:
        async for line in ndjson_lines(first, more, client or Client()):
            lines.append(line)
    except RuntimeError as error:
        failure = error
    assert all(line.endswith(b"\n") for line in lines), "each line ends with a newline"
    return [json.loads(line) for line in lines], failure


async def test_the_lines_are_the_items_of_every_page_in_order() -> None:  # D-13 paged inside
    more = Pages(([B], AFTER_B), ([C], None))
    items, failure = await read(([A], KeysetPosition(after_root="https://ex.org/a")), more)
    assert items == [A, B, C], "one line per item, the pages one after the other"
    assert failure is None, "the stream ends by itself after the last page"
    assert [p.after_root for p in more.asked] == ["https://ex.org/a", "https://ex.org/b"], (
        "each page is asked after the position of the page before"
    )


async def _line_of(item: dict) -> bytes:
    """The one line the stream writes for ``item``."""
    (line,) = [line async for line in ndjson_lines(([item], None), Pages(), Client())]
    return line


@pytest.mark.spec("rp-catalogue", "The stream gives every match", "a label holds a line separator")
async def test_a_line_separator_in_a_label_is_escaped_and_reads_back_equal() -> None:  # D-2
    summary = {"label": "A B C"}
    line = await _line_of(summary)
    assert b"\xe2\x80\xa8" not in line, "U+2028 is not written raw"
    assert b"\xe2\x80\xa9" not in line, "U+2029 is not written raw"
    assert json.loads(line) == summary, "a JSON parser reads the label back with both characters"


@pytest.mark.spec("rp-catalogue", "The stream gives every match", "a label holds a line separator")
async def test_a_next_line_character_in_a_label_is_escaped_and_reads_back_equal() -> None:  # D-2
    summary = {"label": "a\u0085b"}
    line = await _line_of(summary)
    assert b"\xc2\x85" not in line, "U+0085 is not written raw"
    assert len(line.decode().splitlines()) == 1, "a reader that splits on it sees one line"
    assert json.loads(line) == summary, "a JSON parser reads the label back with the character"


async def test_other_characters_are_written_as_before() -> None:  # D-2
    line = await _line_of({"label": "é\n"})
    assert line == '{"label": "é\\n"}\n'.encode(), "é as UTF-8, the newline escaped, one line"


async def test_a_client_that_went_away_is_not_sent_the_next_page() -> None:  # D-13 disconnect
    more = Pages(([B], None))
    items, failure = await read(([A], AFTER_B), more, Client(stays=0))
    assert (items, failure, more.asked) == ([A], None, []), (
        "the page read is written, the next is not read"
    )


@pytest.mark.spec("rp-catalogue", "The stream gives every match", "the store fails mid-stream")
async def test_a_store_failure_after_a_line_aborts_the_stream_and_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:  # D-13, P-0010
    with caplog.at_level(logging.ERROR):
        items, failure = await read(([A], AFTER_B), Pages(None))
    assert items == [A], "the line sent stays sent, and no line reports the failure"
    assert isinstance(failure, RuntimeError), (
        "the failure ends the stream, so the connection aborts"
    )
    (record,) = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert record.exc_info is not None, "the log carries the exception"
    assert "went away" not in record.getMessage(), "the message is constant"
