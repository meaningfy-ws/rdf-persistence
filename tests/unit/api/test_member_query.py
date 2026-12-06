"""``member_query``: the query string of the members route, ``deep``, ``limit`` and ``offset`` only (PD-4)."""

import pytest

from rdf_persistence.api.entrypoints.reach_queries import member_query
from rdf_persistence.core.domain.exceptions import BadQuery

pytestmark = pytest.mark.spec("rp-service-api", "The router serves a collection's members")

ACCEPTED = [
    pytest.param([], (False, 50, 0), id="absent"),
    pytest.param([("deep", "true")], (True, 50, 0), id="deep-true"),
    pytest.param([("deep", "false")], (False, 50, 0), id="deep-false"),
    pytest.param([("limit", "200"), ("offset", "3")], (False, 200, 3), id="paging"),
    pytest.param([("deep", "true"), ("limit", "1")], (True, 1, 0), id="deep-and-limit"),
]

REFUSED = [
    pytest.param([("deep", "yes")], id="deep-yes"),
    pytest.param([("deep", "TRUE")], id="deep-upper-case"),
    pytest.param([("deep", "1")], id="deep-one"),
    pytest.param([("deep", "true"), ("deep", "true")], id="deep-twice"),
    pytest.param([("limit", "0")], id="limit-zero"),
    pytest.param([("limit", "201")], id="limit-over-the-page"),
    pytest.param([("limit", "abc")], id="limit-letters"),
    pytest.param([("limit", "1.5")], id="limit-fraction"),
    pytest.param([("limit", "")], id="limit-empty"),
    pytest.param([("limit", "1"), ("limit", "2")], id="limit-twice"),
    pytest.param([("offset", "-1")], id="offset-negative"),
    pytest.param([("offset", "abc")], id="offset-letters"),
    pytest.param([("offset", "99999999999999999999")], id="offset-huge"),
    pytest.param([("offset", "1"), ("offset", "2")], id="offset-twice"),
    pytest.param([("deep", "")], id="deep-empty"),
    pytest.param([("sort", "label"), ("sort", "id")], id="sort-twice"),
    pytest.param([("label", "Dune")], id="filter"),
    pytest.param([("label~", "d")], id="contains-filter"),
    pytest.param([("absent", "label")], id="absent"),
    pytest.param([("sort", "label")], id="sort"),
]


@pytest.mark.parametrize(("params", "expected"), ACCEPTED)
def test_member_query_takes(params, expected) -> None:
    assert member_query(params) == expected, "deep, limit, offset"


@pytest.mark.parametrize("params", REFUSED)
def test_member_query_refuses(params) -> None:
    with pytest.raises(BadQuery):
        member_query(params)
