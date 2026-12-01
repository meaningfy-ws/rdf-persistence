"""The router serves the collections that hold an aggregate (spec: rp-service-api; collections-of-route).

Task 1.1 adds the page models; the route's tests follow in task 1.3.
"""

import pytest
from pydantic import ValidationError

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    CollectionPage,
    CollectionRef,
)

SHELF = "https://example.org/data/shelf/s1"


@pytest.mark.parametrize(
    ("page", "refused"),
    [
        ({"collections": [], "total": 0, "limit": 50, "offset": 0}, "hidden_count"),
        (
            {
                "collections": [{"collection": SHELF, "collection_class": "Shelf"}],
                "total": 1,
                "limit": 50,
                "offset": 0,
                "hidden_count": 0,
            },
            "by_rule",
        ),
    ],
)
def test_a_collection_page_refuses_a_missing_required_field(page, refused):
    with pytest.raises(ValidationError) as raised:
        CollectionPage.model_validate(page)
    assert refused in str(raised.value), f"the refusal names {refused}"


def test_a_collection_ref_dumps_without_its_address_when_it_has_none():
    ref = CollectionRef(collection=SHELF, collection_class="Shelf", by_rule=True)
    dumped = ref.model_dump(exclude_none=True)
    assert dumped == {"collection": SHELF, "collection_class": "Shelf", "by_rule": True}, (
        "a collection not served has no rp_path and no id"
    )
