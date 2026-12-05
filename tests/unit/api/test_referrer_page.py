"""The typed paging and head models (PD-1): required slots stay required, defaults are typed."""

import pytest
from pydantic import ValidationError

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ReferrerPage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    ListRequest,
)

pytestmark = pytest.mark.spec("rp-service-api", confidence="medium")


@pytest.mark.spec(
    "rp-service-api", "The router serves an aggregate's referrers", confidence="medium"
)
def test_a_referrer_page_without_hidden_count_fails() -> None:
    with pytest.raises(ValidationError, match="hidden_count"):
        ReferrerPage(referrers=[], total=0, limit=50, offset=0)


def test_an_aggregate_head_without_head_version_fails() -> None:
    with pytest.raises(ValidationError, match="head_version"):
        AggregateHead(head_iri="https://example.org/a", head_types=["https://example.org/T"])


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", "the default page")
def test_a_list_request_pages_with_typed_defaults() -> None:
    request = ListRequest()
    assert (request.limit, request.offset) == (50, 0), "the default page"
    assert isinstance(request.limit, int), "limit is an int, not None-able"
    assert isinstance(request.offset, int), "offset is an int, not None-able"
