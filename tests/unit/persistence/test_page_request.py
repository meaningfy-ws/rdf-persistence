"""``page_request``: a query string that takes paging only (PD-2)."""

import pytest

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.list_request import MAX_OFFSET, PAGE, page_request

pytestmark = pytest.mark.spec(
    "rp-service-api", "Listings are filtered and paged", confidence="medium"
)

REFUSAL = "only limit and offset are taken here"
RANGE = f"limit is between 1 and {PAGE} and offset between 0 and {MAX_OFFSET}"


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        pytest.param([], (50, 0), id="no-params"),
        pytest.param([("limit", "2"), ("offset", "4")], (2, 4), id="limit-and-offset"),
    ],
)
def test_paging_is_taken(params, expected) -> None:
    request = page_request(params, REFUSAL)
    assert (request.limit, request.offset) == expected, "the page asked for, else the default"


@pytest.mark.parametrize(
    ("params", "text"),
    [
        pytest.param([("label", "x")], REFUSAL, id="filter"),
        pytest.param([("label~", "x")], REFUSAL, id="contains-filter"),
        pytest.param([("absent", "label")], REFUSAL, id="absent"),
        pytest.param([("sort", "label")], REFUSAL, id="sort"),
        pytest.param([("limit", "0")], RANGE, id="limit-below-range"),
        pytest.param([("limit", str(PAGE + 1))], RANGE, id="limit-above-range"),
        pytest.param(
            [("offset", "-1")],
            "offset must be given once, as a whole number",
            id="offset-below-range",
        ),
    ],
)
def test_anything_but_paging_is_refused(params, text) -> None:
    with pytest.raises(BadQuery) as refused:
        page_request(params, REFUSAL)
    assert str(refused.value) == text, "the caller's text, or the listings' for a bad range"
