"""A holder stored with two types is named by its most specific collection class (spec: rp-service-api,
"a holder stored as a class and its parent"; D-13 rows 4 to 6).

The write path writes one type, so the heads are built by hand, as ``test_collections_route`` does.
"""

import pytest

from rdf_persistence.api.entrypoints.reach_queries import collection_items
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from rdf_persistence.reference_collections.services.generated.rp_reference_collections_services import (
    MemberList,
)
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "The router serves the collections that hold an aggregate",
    "a holder stored as a class and its parent",
)

TENANT = "https://example.org/data/library/t1"


@pytest.mark.parametrize(
    ("types", "collection_class", "rp_path"),
    [
        pytest.param(
            ["Shelf", "StudyShelf"], "StudyShelf", "study-shelves", id="a-class-and-a-child"
        ),
        pytest.param(
            ["Shelf", "SpecialShelf"], "SpecialShelf", "shelves", id="a-child-with-no-path"
        ),
        pytest.param(
            ["Shelf", "BookCollection"], "BookCollection", "book-collections", id="two-unrelated"
        ),
    ],
)
def test_a_holder_of_two_types_is_the_most_specific_and_read_where_it_is_served(
    types: list[str], collection_class: str, rp_path: str
) -> None:
    kit = ToyService().kit
    view, iris = kit.view, kit.iris
    holder = str(iris.mint_aggregate(TENANT, "shelf", "shelves"))
    head = AggregateHead(
        head_iri=holder,
        head_types=[view.get_uri(name, expand=True) for name in types],
        head_version="v1",
    )

    (item,) = collection_items(view, iris, MemberList(member_iris=[holder], hidden_count=0), [head])

    assert item.collection_class == collection_class, "the most specific of the collection classes"
    assert (item.collection_rp_path, item.collection_id) == (
        rp_path,
        holder.rsplit("/", 1)[1],
    ), "the address of the most specific served root that holds it"
