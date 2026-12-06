"""The search conformance suite on a real Fuseki (search D-7, TC-1.2-13): the same answers as on the fake."""

from collections.abc import AsyncIterator

import pytest

from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.testkit.search_conformance import SearchCase, run_search_case
from tests.search_marks import (
    EVERY_WORD,
    EVERY_WORD_CASES,
    HIDDEN,
    HIDDEN_CASES,
    LABELS_FIRST,
    LABELS_FIRST_CASES,
    LANGUAGE,
    LANGUAGE_CASES,
    PAGED,
    PAGED_CASES,
    name_of,
)


@pytest.fixture
async def store(fuseki) -> AsyncIterator[FusekiStore]:
    async with FusekiStore(fuseki.url, fuseki.user, fuseki.password) as client:
        yield client


@EVERY_WORD
@pytest.mark.parametrize("case", EVERY_WORD_CASES, ids=name_of)
async def test_fuseki_conforms_on_every_word(case: SearchCase, store: FusekiStore) -> None:
    await run_search_case(case, store)  # TC-1.2-13


@LABELS_FIRST
@pytest.mark.parametrize("case", LABELS_FIRST_CASES, ids=name_of)
async def test_fuseki_conforms_on_labels_first(case: SearchCase, store: FusekiStore) -> None:
    await run_search_case(case, store)


@LANGUAGE
@pytest.mark.parametrize("case", LANGUAGE_CASES, ids=name_of)
async def test_fuseki_conforms_on_language(case: SearchCase, store: FusekiStore) -> None:
    await run_search_case(case, store)


@PAGED
@pytest.mark.parametrize("case", PAGED_CASES, ids=name_of)
async def test_fuseki_conforms_on_paging(case: SearchCase, store: FusekiStore) -> None:
    await run_search_case(case, store)


@HIDDEN
@pytest.mark.parametrize("case", HIDDEN_CASES, ids=name_of)
async def test_fuseki_conforms_on_hidden_graphs(case: SearchCase, store: FusekiStore) -> None:
    await run_search_case(case, store)
