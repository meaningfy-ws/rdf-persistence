"""``Searches``: the search across types by words, over the toy service (search D-5)."""

from typing import Any

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.services.lookup import Lookups
from rdf_persistence.api.services.search import Searches, words
from rdf_persistence.core.domain.exceptions import BadQuery
from tests.scene import Scene, ban_reading
from tests.toy import graph_of
from tests.toy_service import DUNE_BODY

pytestmark = pytest.mark.spec("rp-catalogue", "Search finds aggregates by the words in their text")

FINDS = "Search finds aggregates by the words in their text"
ROUTE = "The router serves a search across types"
REFUSES = "The search route refuses a bad query"
ORDERED = "Search reads by language, orders and pages"
FRESH = "Search sees every commit that returned"
HIDES = "Search leaves out what the caller may not read"


class Recording:
    """The Catalogue of a session, that keeps the plan of every search it answers."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.plans: list[Any] = []

    async def search(self, plan):
        self.plans.append(plan)
        return await self._inner.search(plan)

    async def page(self, plan):
        return await self._inner.page(plan)


async def made(scene: Scene, rp_path: str, label: str, **more: Any) -> str:
    """The IRI of an aggregate of ``rp_path`` created with the label ``label`` and the slots ``more``."""
    body = {**(DUNE_BODY if rp_path == "books" else {"description": "d"}), "label": label, **more}
    created = await scene.http.post(
        f"{scene.tenant}/{rp_path}", json=body, headers=scene.headers("ada")
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def searched(
    scene: Scene,
    text: str,
    types: list[str] | None = None,
    *,
    lang: str | None = None,
    limit: int = 20,
    offset: int = 0,
    searches: Searches | None = None,
) -> tuple[list[dict[str, Any]], int | None]:
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers("ada")["Authorization"])
    access = await kit.gate.tenant_access(caller, scene.tenant.rsplit("/", 1)[1], Action.READ)
    searches = searches or Searches(kit.view, kit.lookups, kit.policy)
    async with kit.session(access.tenant, caller.principal) as session:
        return await searches.find(
            session.catalogue, caller, access, text, types, lang, limit, offset
        )


def labels(items: list[dict[str, Any]]) -> list[str]:
    return [str(item["label"]) for item in items]


@pytest.mark.spec("rp-catalogue", FINDS, "every word is required")
def test_words_are_the_distinct_white_space_separated_words_in_text_order() -> None:
    assert words("Dune  dune DESERT\tplanet") == ["Dune", "DESERT", "planet"], (
        "split on white space, case-insensitively distinct, first spelling kept"
    )


@pytest.mark.spec("rp-service-api", ROUTE)
@pytest.mark.parametrize(
    ("text", "accepted"),
    [
        ("", False),
        ("   ", False),
        ("x" * 201, False),
        ("x" * 200, True),
        (" ".join(f"w{n}" for n in range(9)), False),
        (" ".join(f"w{n}" for n in range(8)), True),
    ],
    ids=["empty", "white-space", "201-characters", "200-characters", "9-words", "8-words"],
)
async def test_a_text_is_one_to_200_characters_of_at_most_8_distinct_words(
    scene, text, accepted
) -> None:
    if accepted:
        await searched(scene, text)
    else:
        with pytest.raises(BadQuery):
            await searched(scene, text)


@pytest.mark.spec("rp-service-api", REFUSES, "a window too deep")
@pytest.mark.parametrize(
    ("limit", "offset", "accepted"),
    [(0, 0, False), (201, 0, False), (20, -1, False), (20, 990, False), (20, 980, True)],
    ids=["limit-0", "limit-201", "offset-minus-1", "window-passed", "window-reached"],
)
async def test_a_page_is_one_to_200_items_within_the_first_1000(
    scene, limit, offset, accepted
) -> None:
    if accepted:
        await searched(scene, "atlas", limit=limit, offset=offset)
    else:
        with pytest.raises(BadQuery):
            await searched(scene, "atlas", limit=limit, offset=offset)


@pytest.mark.spec("rp-service-api", REFUSES, "not a language tag")
@pytest.mark.parametrize(
    ("lang", "accepted"),
    [("en_GB", False), ("e n", False), ("e", False), ("abcdefghi", False)]
    + [("en", True), ("en-GB", True), ("de", True)],
)
async def test_a_language_is_a_tag(scene, lang, accepted) -> None:
    if accepted:
        await searched(scene, "atlas", lang=lang)
    else:
        with pytest.raises(BadQuery):
            await searched(scene, "atlas", lang=lang)


@pytest.mark.spec("rp-service-api", ROUTE)
async def test_a_type_that_is_no_served_path_is_refused_naming_it(scene) -> None:
    with pytest.raises(BadQuery, match="nosuch"):
        await searched(scene, "atlas", ["nosuch"])


@pytest.mark.spec("rp-catalogue", HIDES, "a hidden book in the search")
async def test_a_slot_the_caller_may_not_read_is_never_searched(scene) -> None:
    kit = scene.service.kit

    class NoDescription(type(kit.policy)):
        def readable_slots(self, caller, access, cls):
            return frozenset({"label"}) if cls.name == "Book" else None

    stub = NoDescription.__new__(NoDescription)
    stub.__dict__.update(kit.policy.__dict__)
    blind = Searches(kit.view, Lookups(kit.view, kit.documents, kit.aggregates, stub), stub)
    assert labels((await searched(scene, "planet", ["books"]))[0]) == ["Dune"], (
        "the book's description holds the word, and the caller may read it"
    )
    assert (await searched(scene, "planet", ["books"], searches=blind))[0] == [], (
        "the description is not readable: nothing to find"
    )


@pytest.mark.spec("rp-catalogue", HIDES, "a hidden book in the search")
async def test_a_book_a_prohibition_hides_is_left_out_and_the_pages_follow_the_rest(
    scene,
) -> None:
    hidden = await made(scene, "books", "Dune", description="The desert planet Arrakis")
    await made(scene, "books", "Desert Planet")
    await made(scene, "pamphlets", "Planets", description="a desert guide")
    await ban_reading(scene, hidden)
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers("ada")["Authorization"])
    access = await kit.gate.tenant_access(caller, scene.tenant.rsplit("/", 1)[1], Action.READ)
    searches = Searches(kit.view, kit.lookups, kit.policy)

    async def page(limit: int, offset: int):
        async with kit.session(access.tenant, caller.principal) as session:
            catalogue = Recording(session.catalogue)
            found = await searches.find(
                catalogue, caller, access, "desert", None, None, limit, offset
            )
            return found, catalogue.plans[0]

    (items, next_offset), plan = await page(20, 0)
    assert plan.hidden_graphs == [graph_of(hidden)], "the plan carries the hidden graph"
    assert labels(items) == ["Desert Planet", "Planets"], "the hidden book is left out"
    assert next_offset is None, "nothing says a hit was left out"
    (first, after_first), _ = await page(1, 0)
    (second, after_second), _ = await page(1, 1)
    assert (len(first), after_first) == (1, 1), "the first page, with the next offset"
    assert (len(second), after_second) == (1, None), "the second page, the last"
    assert [i["iri"] for i in first + second] == [i["iri"] for i in items], "one order"


@pytest.mark.spec("rp-catalogue", ORDERED, "paged within the window")
async def test_a_page_holds_limit_items_and_names_the_next_offset_until_the_last(scene) -> None:
    for label in ("Desert A", "Desert B", "Desert C"):
        await made(scene, "books", label)
    first, after_first = await searched(scene, "desert", limit=2)
    last, after_last = await searched(scene, "desert", limit=2, offset=2)
    assert (len(first), after_first) == (2, 2), "two items and the offset of the third"
    assert (len(last), after_last) == (1, None), "the last one, and no next offset"


class AlwaysMore(Recording):
    """The Catalogue of a session, deep in a long result: the first hit, with a further one after it."""

    async def search(self, plan):
        hits = await super().search(plan.model_copy(update={"offset": 0}))
        return hits.model_copy(update={"has_more": True})


@pytest.mark.spec("rp-catalogue", ORDERED, "paged within the window")
@pytest.mark.parametrize(
    ("limit", "offset", "expected"),
    [(20, 980, None), (20, 960, 980)],
    ids=["window-reached", "below-the-window"],
)
async def test_no_next_offset_names_a_page_beyond_the_window(
    scene, limit, offset, expected
) -> None:
    await made(scene, "books", "Desert")
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers("ada")["Authorization"])
    access = await kit.gate.tenant_access(caller, scene.tenant.rsplit("/", 1)[1], Action.READ)
    async with kit.session(access.tenant, caller.principal) as session:
        _, next_offset = await Searches(kit.view, kit.lookups, kit.policy).find(
            AlwaysMore(session.catalogue), caller, access, "desert", None, None, limit, offset
        )
    assert next_offset == expected, "a further hit follows; the window is the cap"


@pytest.mark.spec("rp-catalogue", FINDS, "every word is required")
async def test_an_item_has_the_keys_of_a_lookup_item(scene) -> None:
    iri = await made(scene, "books", "Desert")
    items, _ = await searched(scene, "desert", ["books"])
    assert items == [
        {
            "iri": iri,
            "type": "Book",
            "rp_path": "books",
            "id": iri.rsplit("/", 1)[1],
            "label": "Desert",
        }
    ], "iri, type, rp_path, id and label"


@pytest.mark.spec("rp-catalogue", FRESH, "a search right after a write")
async def test_a_description_replaced_is_found_at_once(scene) -> None:
    iri = await made(scene, "books", "Dune")
    url = f"{scene.tenant}/books/{iri.rsplit('/', 1)[1]}"
    headers = scene.headers("ada")
    etag = (await scene.http.get(url, headers=headers)).headers["etag"]
    put = await scene.http.put(
        url,
        json={**DUNE_BODY, "id": iri, "description": "The desert planet"},
        headers={**headers, "If-Match": etag},
    )
    assert put.status_code in (200, 204), put.text
    items, _ = await searched(scene, "desert planet")
    assert [item["iri"] for item in items] == [iri], "the book is answered"
