"""The generated search models: the plan, the hits and the page (search D-1)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import SearchPage
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    SearchHits,
    SearchPlan,
)

pytestmark = pytest.mark.spec(
    "rp-metamodel",
    "A class marks its search slots",
    "a mark adds a search slot to the lookup slots",
)


def test_the_search_mark_is_named_rp_search() -> None:
    """TC-1.1-1: the annotation the generator and the schema services read."""
    assert RpAnnotation.RP_SEARCH.value == "rp_search", "the mark is rp_search"


def test_a_plan_needs_its_words() -> None:
    """TC-1.1-2: ``search_words`` is required; the 1 to 8 count is the service's check."""
    with pytest.raises(ValidationError, match="search_words"):
        SearchPlan(limit=20, offset=0)  # type: ignore[call-arg]


def test_a_plan_with_words_alone_is_valid_and_empty_elsewhere() -> None:
    """TC-1.1-3: language absent, no hidden graph, no type, no row."""
    plan = SearchPlan(search_words=["a"], limit=20, offset=0)
    assert plan.search_language is None, "no language by default"
    # Generated multivalued slots default to None (LookupPlan's do too); "empty" is falsy.
    assert not plan.hidden_graphs, "no hidden graph by default"
    assert not plan.types, "no type by default"
    assert not plan.rows, "no row by default"


def test_a_hits_answer_holds_roots_and_more() -> None:
    """D-1: ``hit_roots`` may be empty; ``has_more`` is required."""
    assert SearchHits(hit_roots=[], has_more=False).has_more is False, "an empty answer is valid"
    with pytest.raises(ValidationError, match="has_more"):
        SearchHits(hit_roots=[])  # type: ignore[call-arg]


def test_an_empty_page_dumps_without_next_offset() -> None:
    """TC-1.1-4: ``next_offset`` is omitted when unset."""
    page = SearchPage(items=[])
    assert page.model_dump(by_alias=True, exclude_unset=True) == {"items": []}, "no next_offset key"
