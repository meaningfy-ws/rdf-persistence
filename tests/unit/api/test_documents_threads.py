"""``Documents.frame`` in several threads at once, with pyld's caches shrunk (#640, T2)."""

import pytest

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.schema.services.schema import load_schema
from tests.pyld_race import RACE_TIMEOUT, race, tiny_pyld_caches
from tests.toy import BOOK, GENERATED, TOY_SCHEMA, dune, toy_mapper


@pytest.fixture
def documents() -> Documents:
    """A new ``Documents`` per test, so no cache an earlier test warmed hides the race."""
    return Documents(load_schema(TOY_SCHEMA), GENERATED)


@pytest.mark.spec("rp-service-api", "Concurrent requests never fail on the JSON-LD processor")
@pytest.mark.spec(
    "rp-developer-checks",
    "The checks give the same answer on every run",
    "the frame race on a slow runner",
)
@pytest.mark.timeout(RACE_TIMEOUT + 60)  # the race reports a stuck thread before pytest stops it
def test_threads_framing_at_once_do_not_break_pyld_s_caches(
    documents: Documents, monkeypatch: pytest.MonkeyPatch
) -> None:
    stored = toy_mapper().to_graph(dune(BOOK))
    book_class = documents.aggregates["books"]
    tiny_pyld_caches(monkeypatch)
    failures = race(lambda: documents.frame(stored, book_class))
    assert failures == [], f"{len(failures)} threads failed, first: {failures[:1]!r}"
