"""The two REST pages that name principals say who asks and whether the names were read (#1273, #1274)."""

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.access.services.identity import NoIdentity
from rdf_persistence.core.domain.exceptions import IdentityUnavailable
from rdf_persistence.testkit import FakeIdentity
from tests.scene import Scene
from tests.toy_service import ADA, RITA, principal_of
from tests.unit.api.graphql_writes import library, made

REQUIREMENT = "A page with names says who asks and whether the names were read"
ASSIGNABLE, COMMENTS = "rp-assignable", "comments"
PAGES = pytest.mark.parametrize("page", [ASSIGNABLE, COMMENTS])


def scenario(title: str) -> pytest.MarkDecorator:
    return pytest.mark.spec("rp-service-api", REQUIREMENT, title)


async def page_of(scene: Scene, page: str, *who: str, offset: int = 0) -> dict:
    """The JSON of ``page``, asked by ``who`` (a name, then its global roles)."""
    url = scene.tenant if page == ASSIGNABLE else scene.book
    answer = await scene.http.get(
        f"{url}/{page}", params={"offset": offset}, headers=scene.headers(*who)
    )
    assert answer.status_code == 200, answer.text
    return answer.json()


async def commented_by_ada(scene: Scene) -> None:
    await made(scene, f"books/{scene.book_iri.rsplit('/', 1)[1]}/comments", {"body_value": "Hm"})


@PAGES
@pytest.mark.parametrize(
    ("identity", "offset", "read"),
    [
        pytest.param("another", 0, True, marks=scenario("a principal the provider does not name")),
        pytest.param("another", 9, True, marks=scenario("a page with nobody to name")),
        pytest.param("down", 0, False, marks=scenario("the provider is down or not wired")),
        pytest.param("unwired", 0, False, marks=scenario("the provider is down or not wired")),
        pytest.param("unwired", 9, False, marks=scenario("the provider is down or not wired")),
    ],
    ids=["not-named", "nobody", "down", "unwired", "unwired-nobody"],
)
async def test_a_page_says_whether_the_names_were_read(
    page: str, identity: str, offset: int, read: bool
) -> None:
    async with library() as scene:
        await commented_by_ada(scene)
        # the provider knows mia only, who is on neither page
        mia = AccountSummary(account_id="mia", user_name="mia", active=True)
        port = FakeIdentity([mia], names={"mia": "Mia"})
        if identity == "down":
            port.on("display_names", IdentityUnavailable("down"))
        scene.service.kit.identity = NoIdentity() if identity == "unwired" else port
        answer = await page_of(scene, page, RITA, offset=offset)
        assert answer["names_read"] is read, "whether a missing name means anything"
        named = [p for p in answer.get("principals", answer.get("authors")) if "display_name" in p]
        assert named == [], "the premise: no one on the page is named"


@PAGES
@pytest.mark.parametrize(
    ("who", "offset"),
    [((ADA,), 0), ((ADA,), 9), (("root", "admin"), 0)],
    ids=["on-the-page", "past-the-last-page", "not-listed"],
)
@scenario("the caller is not on the page")
async def test_a_page_names_the_caller_also_when_it_is_not_on_it(
    page: str, who: tuple[str, ...], offset: int
) -> None:
    async with library() as scene:
        await commented_by_ada(scene)
        answer = await page_of(scene, page, *who, offset=offset)
        listed = (
            [item["principal"] for item in answer["principals"]]
            if page == ASSIGNABLE
            else [comment["creator"] for comment in answer["comments"]]
        )
        caller = principal_of(who[0])
        assert (caller in listed) == (who == (ADA,) and offset == 0), "the premise: who is on it"
        assert answer["caller"] == caller, "the principal of who asks"
