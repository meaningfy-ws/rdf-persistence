"""A listing page of the served document is built on ``PagePosition`` and declares its own ``items`` (typed-ts-client DD-8).

``Page.items`` is ``Any[]``, so a page whose ``allOf`` named ``Page`` typed its items ``Any[] & X[]``
and the generated client lost the item type. The position slots live in ``PagePosition``; ``Page``
keeps every field it had.
"""

import pytest

from rdf_persistence.persistence.services.generated.rp_persistence_services import Page
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec(
    "rp-typescript-client", "Listings are read page by page", confidence="medium"
)

COMPONENT = "#/components/schemas/"
# Page's fields before PagePosition was extracted from it: name -> required
PAGE_FIELDS = {"items": True, "total": True, "limit": True, "offset": True, "next_cursor": False}


def _pages_of_allof(node: object, path: str = "") -> list[tuple[str, dict]]:
    """Every schema of the document with an ``allOf``, with its path."""
    found: list[tuple[str, dict]] = []
    if isinstance(node, dict):
        if "allOf" in node:
            found.append((path, node))
        for key, value in node.items():
            found.extend(_pages_of_allof(value, f"{path}/{key}"))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found.extend(_pages_of_allof(value, f"{path}/{index}"))
    return found


@pytest.fixture(scope="module")
def listing_pages() -> list[tuple[str, dict]]:
    """The listing pages: the ``allOf`` schemas that name a page component, whole or summary."""
    document = ToyService().app.openapi()
    return [
        (path, schema)
        for path, schema in _pages_of_allof(document)
        if any(
            str(part.get("$ref", "")).removeprefix(COMPONENT) in {"Page", "PagePosition"}
            for part in schema["allOf"]
        )
    ]


def test_listing_pages_are_found(listing_pages: list[tuple[str, dict]]) -> None:
    assert len(listing_pages) > 10, "the toy's listings carry a page each"


@pytest.mark.spec(
    "rp-service-api",
    "The contract is published",
    "a listing page holds only its own items",
    confidence="medium",
)
def test_no_listing_page_refers_to_page(listing_pages: list[tuple[str, dict]]) -> None:  # TC-1.4c-1
    refusing = [p for p, s in listing_pages if {"$ref": f"{COMPONENT}Page"} in s["allOf"]]
    assert refusing == [], "a listing page built on Page types its items Any[] & X[]"


@pytest.mark.spec(
    "rp-service-api",
    "The contract is published",
    "a listing page holds only its own items",
    confidence="medium",
)
def test_each_listing_page_refers_to_page_position(
    listing_pages: list[tuple[str, dict]],
) -> None:  # TC-1.4c-1
    missing = [
        p for p, s in listing_pages if {"$ref": f"{COMPONENT}PagePosition"} not in s["allOf"]
    ]
    assert missing == [], "every listing page is built on PagePosition"


@pytest.mark.spec(
    "rp-service-api",
    "The contract is published",
    "a listing page holds only its own items",
    confidence="medium",
)
def test_each_listing_page_declares_its_own_items(
    listing_pages: list[tuple[str, dict]],
) -> None:  # TC-1.4c-1
    without = [p for p, s in listing_pages if "items" not in s.get("properties", {})]
    assert without == [], "every listing page declares its items itself"


def test_page_keeps_its_fields() -> None:  # TC-1.4c-2
    fields = {name: field.is_required() for name, field in Page.model_fields.items()}
    assert fields == PAGE_FIELDS, "Page has the same fields, required and optional, as before"
