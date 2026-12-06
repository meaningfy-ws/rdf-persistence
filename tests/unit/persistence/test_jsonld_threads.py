"""Every pyld call of the toolkit runs under one lock; the request path of ``Documents`` makes none (D-1, D-8, T3)."""

from collections.abc import Callable

import pytest
from pyld import jsonld
from pyld.jsonld import JsonLdProcessor

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.persistence.services import jsonld as one_path
from rdf_persistence.persistence.services.jsonld import _PYLD, triples_of
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import GENERATED, TOY_SCHEMA

pytestmark = pytest.mark.spec(
    "rp-service-api", "Concurrent requests never fail on the JSON-LD processor"
)

DOCUMENT = {"@id": "https://example.org/b", "https://example.org/p": "x"}
CONTEXT = {"ex": "https://example.org/"}
DATASET = {"@default": []}


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, bool]]:
    """Each pyld entry the toolkit may reach, wrapped to record ``(name, _PYLD.locked())`` per call."""
    seen: list[tuple[str, bool]] = []

    def spy(owner: object, name: str) -> None:
        original = getattr(owner, name)

        def recorded(*args: object, **kwargs: object) -> object:
            seen.append((name, _PYLD.locked()))
            return original(*args, **kwargs)

        monkeypatch.setattr(owner, name, recorded)

    for name in ("expand", "to_rdf", "from_rdf", "frame"):
        spy(jsonld, name)
    spy(JsonLdProcessor, "process_context")
    return seen


@pytest.mark.parametrize(
    ("name", "call"),
    [
        ("expand", lambda: one_path.expand(DOCUMENT, one_path.LOADER)),
        (
            "to_rdf",
            lambda: one_path.to_rdf(DOCUMENT, {"format": one_path.N_QUADS, **one_path.LOADER}),
        ),
        ("from_rdf", lambda: one_path.from_rdf(DATASET, {})),
        ("frame", lambda: one_path.frame(DOCUMENT, {"@context": CONTEXT}, one_path.LOADER)),
        ("process_context", lambda: one_path.term_map(CONTEXT)),
    ],
)
def test_each_entry_runs_its_pyld_call_locked(
    calls: list[tuple[str, bool]], name: str, call: Callable[[], object]
) -> None:
    call()
    own = [locked for seen, locked in calls if seen == name]
    assert own, f"{name}: pyld was not called"
    assert all(own), f"{name}: a pyld call ran without the lock"


def test_triples_of_makes_locked_calls_only(calls: list[tuple[str, bool]]) -> None:
    triples_of(DOCUMENT)
    assert calls, "triples_of called no pyld entry"
    assert all(locked for _, locked in calls), f"an unlocked pyld call: {calls}"


@pytest.mark.parametrize(
    "request_path",
    [
        lambda documents: documents.expand_iri("ex:a"),
        lambda documents: documents._plain._unknown("title", "Book"),
    ],
    ids=["expand_iri", "_unknown"],
)
def test_the_request_path_makes_no_pyld_call(
    calls: list[tuple[str, bool]], request_path: Callable[[Documents], object]
) -> None:
    documents = Documents(load_schema(TOY_SCHEMA), GENERATED)
    calls.clear()  # the constructor builds the term map: that is its one pyld call
    request_path(documents)
    assert calls == [], f"the request path reached pyld: {calls}"
