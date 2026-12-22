"""``MemberPage``: a page of the members of a collection, with the count of those left out (PD-1)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.api import MemberPage
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page

pytestmark = pytest.mark.spec(
    "rp-service-api", "The router serves a collection's members", confidence="medium"
)

PAGING = {"items": [], "total": 0, "limit": 50, "offset": 0}


def test_a_member_page_without_a_hidden_count_is_refused() -> None:
    with pytest.raises(ValidationError):
        MemberPage(**PAGING)


def test_a_member_page_with_a_hidden_count_is_valid() -> None:
    assert MemberPage(**PAGING, hidden_count=2).hidden_count == 2, "the count is kept"


def test_a_negative_hidden_count_is_refused() -> None:
    with pytest.raises(ValidationError):
        MemberPage(**PAGING, hidden_count=-1)


def test_a_member_page_pages_by_offset_and_is_not_a_cursor_page() -> None:
    assert not issubclass(MemberPage, Page), "a member page is not a cursor page (#989)"
    assert "next_cursor" not in MemberPage.model_fields, "it carries no cursor (#989)"
