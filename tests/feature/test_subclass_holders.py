"""Steps of ``subclass_holders.feature``: a referring shelf says where to read it (T16), and a nesting
special shelf holds special shelves only (T15a).

The world and the shared steps are those of ``holder_steps``, shared with ``collection_holder_class.feature``.
"""

import pytest
from pytest_bdd import given, parsers, scenario, then, when

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ReferrerPage
from tests.feature import holder_steps
from tests.feature.holder_steps import World
from tests.toy_service import assert_problem, body_of, nesting_shelf

pytestmark = pytest.mark.spec(
    "rp-reference-collections",
    "A collection may nest collections of its own kind",
    "a nesting subclass collection holds its own kind only",
)

# The world fixture and the steps both outlines share, registered as fixtures of this module too.
globals().update(
    {name: fixture for name, fixture in vars(holder_steps).items() if name.startswith("pytestbdd_")}
    | {"world": holder_steps.world}
)


@pytest.mark.spec(
    "rp-service-api",
    "A referrer says where to read it",
    "a referrer of a subclass with no path of its own",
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


@scenario("subclass_holders.feature", "A nesting special shelf holds special shelves only")
def test_a_nesting_special_shelf_holds_special_shelves_only():
    """Each example saves a nesting special shelf holding one member of its kind or not."""


@given(parsers.parse('a {kind} "{name}" of books'))
def _member(world: World, kind: str, name: str) -> None:
    body = body_of(nesting_shelf(name, None, nests=False))
    # a special shelf has no path of its own: it is created at the shelves' route, naming its type
    if kind == "special shelf":
        world.run(world.make("shelves", name, {**body, "type": "SpecialShelf"}))
    else:
        world.run(world.make(holder_steps.ROUTE_OF[kind], name, body))


@when(parsers.parse('Ada saves a nesting special shelf of books holding "{member}"'))
def _saves(world: World, member: str) -> None:
    body = body_of(nesting_shelf("nesting", [world.iris[member]], nests=True))
    world.answer = world.run(
        world.http.post(
            f"{world.scene.tenant}/shelves",
            json={**body, "type": "SpecialShelf"},
            headers=world.scene.headers(holder_steps.ADA),
        )
    )


@then(parsers.parse("the save is {outcome}"))
def _outcome(world: World, outcome: str) -> None:
    assert world.answer is not None, "the shelf was saved"
    if outcome == "accepted":
        assert world.answer.status_code == 201, world.answer.text
    else:
        assert_problem(world.answer, 422, "invalid-body")
