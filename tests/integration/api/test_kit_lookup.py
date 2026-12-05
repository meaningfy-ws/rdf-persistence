"""``ServiceKit.lookup`` against Fuseki: the two reads give each hit its type, its path and its label (catalogue-port D-14, D-17)."""

import pytest

from tests.toy_service import DUNE_BODY, ToyService

from .conftest import make_tenant

pytestmark = pytest.mark.spec(
    "rp-catalogue", "Lookup finds aggregates across types by text", "every label value in the item"
)


async def test_a_book_and_a_term_are_found_with_their_labels_as_a_summary_shows_them(
    toy: ToyService, client
):
    tenant = await make_tenant(toy, client)
    headers = toy.bearer("ada")
    book = await client.post(
        f"{tenant}/books", json={**DUNE_BODY, "label": "Library"}, headers=headers
    )
    term = await client.post(
        f"{tenant}/terms",
        json={
            "label": "Term A",
            "description": "d",
            "term_labels": [
                {"@value": "Library", "@language": "en"},
                {"@value": "Bibliothèque", "@language": "fr"},
            ],
        },
        headers=headers,
    )
    assert (book.status_code, term.status_code) == (201, 201), (book.text, term.text)
    caller = await toy.kit.gate.caller(headers["Authorization"])
    tenant_id = tenant.rsplit("/", 1)[1]
    page = await toy.kit.lookup(tenant_id, caller, "LIBRA", None, 20)
    found = {item.rp_path: item for item in page.items}
    assert [item.rp_path for item in page.items] == ["terms", "books"], (
        "both start with the text; the term's lowest label value `bibliothèque` comes before `library`"
    )
    assert found["books"].label == "Library", "a plain label"
    assert sorted(found["terms"].label, key=lambda value: value["@language"]) == [
        {"@value": "Library", "@language": "en"},
        {"@value": "Bibliothèque", "@language": "fr"},
    ], "every value of a language-string label, tags included"
