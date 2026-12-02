"""Steps of ``subclass_holders.feature``: a referring shelf says where to read it (T16).

The world and the shared steps are those of ``collection_holder_class.feature``. The nesting outline is
bound by task 3.5; only the referrer outline is bound here.
"""

from pytest_bdd import parsers, scenario, then, when

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ReferrerPage
from tests.feature import test_collection_holder_class as holders
from tests.feature.test_collection_holder_class import World

# The world fixture and the steps both outlines share, registered as fixtures of this module too.
globals().update(
    {name: fixture for name, fixture in vars(holders).items() if name.startswith("pytestbdd_")}
    | {"world": holders.world}
)


@scenario("subclass_holders.feature", "A referring shelf says where to read it")
def test_a_referring_shelf_says_where_to_read_it():
    """Each example lists the holder with its own kind and its address."""


@when(parsers.parse('Ada lists the referrers of the book "{book}"'))
def _lists(world: World, book: str) -> None:
    world.answer = world.run(world.get(f"books/{world.id_of(book)}/referrers"))


@then(parsers.parse('"{name}" is listed as a {cls} read at {path}'))
def _listed(world: World, name: str, cls: str, path: str) -> None:
    assert world.answer is not None, "the referrers were listed"
    assert world.answer.status_code == 200, world.answer.text
    page = ReferrerPage.model_validate(world.answer.json())
    (item,) = [
        r for r in page.referrers if r.referrer == world.iris[name] and r.referrer_class == cls
    ]
    world.address = (item.referrer_rp_path, item.referrer_id)
    assert world.address == (path, world.id_of(name)), "where the library serves it"
