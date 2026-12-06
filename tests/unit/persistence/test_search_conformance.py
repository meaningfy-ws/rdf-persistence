"""The search conformance suite on the fake store (search D-7, DEC-13); the same cases run on Fuseki in the integration lane."""

import pytest

from rdf_persistence.persistence.services.sparql_catalogue import SparqlCatalogue
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.search_conformance import (
    REGISTRY,
    SearchCase,
    no_rows_answers_nothing,
    run_search_case,
)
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


@EVERY_WORD
@pytest.mark.parametrize("case", EVERY_WORD_CASES, ids=name_of)
async def test_the_fake_conforms_on_every_word(case: SearchCase) -> None:
    await run_search_case(case, FakeStore())


@LABELS_FIRST
@pytest.mark.parametrize("case", LABELS_FIRST_CASES, ids=name_of)
async def test_the_fake_conforms_on_labels_first(case: SearchCase) -> None:
    await run_search_case(case, FakeStore())


@LANGUAGE
@pytest.mark.parametrize("case", LANGUAGE_CASES, ids=name_of)
async def test_the_fake_conforms_on_language(case: SearchCase) -> None:
    await run_search_case(case, FakeStore())


@PAGED
@pytest.mark.parametrize("case", PAGED_CASES, ids=name_of)
async def test_the_fake_conforms_on_paging(case: SearchCase) -> None:
    await run_search_case(case, FakeStore())


@HIDDEN
@pytest.mark.parametrize("case", HIDDEN_CASES, ids=name_of)
async def test_the_fake_conforms_on_hidden_graphs(case: SearchCase) -> None:
    await run_search_case(case, FakeStore())


@EVERY_WORD
async def test_a_plan_with_no_rows_sends_no_query() -> None:  # TC-1.2-10
    store = FakeStore()
    await store.create_dataset("db")
    catalogue = SparqlCatalogue(store, "db", REGISTRY)
    sent = len(store.sent("query"))
    await no_rows_answers_nothing(catalogue, store, "db", REGISTRY)
    assert len(store.sent("query")) == sent, "no query reached the store"
