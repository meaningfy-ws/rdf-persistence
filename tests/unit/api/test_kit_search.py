"""``ServiceKit.search``: the search across types by words through the kit, over the toy service (search D-6, DD-8, DD-9)."""

import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import SearchPage
from rdf_persistence.core.domain.exceptions import BadQuery
from tests.scene import Scene, ban_reading
from tests.toy_service import DUNE_BODY

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "The router serves a search across types",
    "a search across books and pamphlets",
)


async def made(scene: Scene, rp_path: str, label: str, description: str) -> str:
    body = {**(DUNE_BODY if rp_path == "books" else {}), "label": label, "description": description}
    created = await scene.http.post(
        f"{scene.tenant}/{rp_path}", json=body, headers=scene.headers("ada")
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def searched(scene: Scene, text: str, **options: int | str) -> SearchPage:
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers("ada")["Authorization"])
    return await kit.search(scene.tenant.rsplit("/", 1)[1], caller, text, **options)


async def test_the_kit_answers_the_items_the_route_answers_and_the_next_offset_when_more_follows(
    scene,
) -> None:
    hidden = await made(scene, "books", "Desert Song", "d")
    await made(scene, "books", "Desert", "d")
    await made(scene, "pamphlets", "Guide", "a desert guide")
    await ban_reading(scene, hidden)
    routed = await scene.http.get(
        f"{scene.tenant}/rp-search?text=desert", headers=scene.headers("ada")
    )
    page = await searched(scene, "desert")
    assert page.model_dump(exclude_none=True) == routed.json(), "the kit answers the route's page"
    first = await searched(scene, "desert", limit=1)
    assert [item.label for item in first.items] == ["Desert"], "the best one only"
    assert first.next_offset == 1, "the guide follows"


@pytest.mark.spec("rp-service-api", "The router serves a search across types", "a window too deep")
async def test_the_kit_refuses_a_bad_window_and_takes_no_positional_integers(scene) -> None:
    with pytest.raises(BadQuery):
        await searched(scene, "desert", offset=990, limit=20)
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers("ada")["Authorization"])
    with pytest.raises(TypeError):
        await kit.search(scene.tenant.rsplit("/", 1)[1], caller, "desert", None, "en")  # type: ignore[misc]
