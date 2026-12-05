"""``ServiceKit.aggregates_with`` against Fuseki: the read by slot value keeps a shared subject in each aggregate (RISK-11)."""

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from tests.fixtures.library.domain.generated.books import Book
from tests.toy_service import ToyService
from tests.unit.api.aggregates_with_scene import author_at, book_at, share_a_chapter

from .conftest import make_tenant

pytestmark = pytest.mark.spec("rp-catalogue", "Aggregates are read by slot value")


async def test_two_books_sharing_a_chapter_each_keep_it_against_fuseki(toy: ToyService, client):
    tenant = await make_tenant(toy, client)
    tenant_iri = (await client.get(tenant, headers=toy.bearer("ada"))).json()["id"]
    a = await author_at(client, toy, tenant, "A")
    b1 = await book_at(client, toy, tenant, "b1", a)
    b2 = await book_at(client, toy, tenant, "b2", a)
    chapter = await share_a_chapter(toy.kit, tenant_iri, b1, b2)
    checked = await toy.kit.require(
        toy.bearer("ada")["Authorization"], tenant_iri.rsplit("/", 1)[-1], Action.READ
    )
    found = [book async for book in toy.kit.aggregates_with(checked, Book, written_by=a)]
    assert [book.id for book in found] == sorted([b1, b2]), "both books of the author"
    for book in found:
        assert chapter in {part.id for part in book.chapters or []}, (
            f"{book.label} keeps the chapter it shares"
        )
