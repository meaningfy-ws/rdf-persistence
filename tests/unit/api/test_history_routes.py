"""The history route of an aggregate, over the toy service: the page, the refusals, the item's own class (model-extension D-6)."""

import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import HistoryPage
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from tests.scene import Scene
from tests.toy import ShelveBooks, dune, toy_mapper
from tests.toy_service import ToyService, assert_problem, principal_of
from tests.unit.api.test_openapi import COMPONENT, TENANT, operation, schema_of

pytestmark = pytest.mark.spec("rp-service-api", "An aggregate's history is served in PROV-O")

CONTEXT = Path("rdf_persistence/core/domain/generated/context.jsonld")


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    toy = ToyService()
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def history(scene: Scene, query: str = "", who: str = "ada", path: str | None = None):
    return await scene.http.get(f"{path or scene.book}/history?{query}", headers=scene.headers(who))


async def test_the_history_is_one_page_oldest_first_with_its_paging(scene: Scene) -> None:
    # TC-2.3-1
    answer = await history(scene)
    assert answer.status_code == 200, answer.text
    page = HistoryPage.model_validate(answer.json())
    assert len(page.items) == 1, page.items
    assert (page.limit, page.offset, page.next_offset) == (50, 0, None), (
        "the default page, the last"
    )


@pytest.mark.parametrize(
    ("query", "refused"),
    [("limit=201", True), ("sort=id", True), ("limit=200", False), ("", False)],
)
async def test_the_query_takes_only_limit_and_offset(
    scene: Scene, query: str, refused: bool
) -> None:
    # TC-2.3-2
    answer = await history(scene, query)
    if refused:
        assert_problem(answer, 400, "bad-query")
    else:
        assert answer.status_code == 200, answer.text


async def test_an_aggregate_that_is_not_stored_is_not_found(scene: Scene) -> None:
    # TC-2.3-3
    assert_problem(await history(scene, path=f"{scene.tenant}/books/gone"), 404, "not-found")


async def test_a_caller_the_gate_refuses_gets_the_status_of_the_member_read(scene: Scene) -> None:
    # TC-2.3-4
    member = await scene.http.get(scene.book, headers=scene.headers("omar"))
    assert (await history(scene, who="omar")).status_code == member.status_code == 404, (
        "an outsider sees nothing, as for the member"
    )


def test_an_items_key_is_expanded_by_the_generated_context() -> None:
    # TC-2.3-5
    key = json.loads(CONTEXT.read_text(encoding="utf-8"))["@context"]["started_at_time"]
    assert key["@id"] == "prov:startedAtTime", "the key means PROV-O's"


async def test_an_item_carries_the_slots_of_its_own_class(scene: Scene) -> None:
    # TC-2.3-6
    kit = scene.service.kit
    async with kit.session(scene.tenant_iri, principal_of("ada")) as session:
        stored = await session.get_graph(scene.book_iri)
        await session.replace_graph(
            scene.book_iri,
            toy_mapper().to_triples(dune(scene.book_iri, chapters=1)),
            stored[2],
            served=toy_mapper().served(
                ShelveBooks(id=new_activity_id(), used_resource=scene.book_iri, shelf_note="top")
            ),
        )
    items = HistoryPage.model_validate((await history(scene)).json()).items
    assert [i.get("shelf_note") for i in items] == [None, "top"], (
        "the slot Activity lacks is dumped"
    )


def test_the_operation_names_the_page_and_its_refusals() -> None:
    document = ToyService().app.openapi()
    op = operation(document, f"{TENANT}/books/{{aggregate_id}}/history", "get")
    assert schema_of(op["responses"]["200"]["content"][JSON]) == {
        "$ref": f"{COMPONENT}HistoryPage"
    }, "the answer is a history page"
    assert {"400", "404"} <= set(op["responses"]), "the refusals are named"
    assert "HistoryPage" in document["components"]["schemas"], "the page is a component"
