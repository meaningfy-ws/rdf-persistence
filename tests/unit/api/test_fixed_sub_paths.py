"""A route added after ``install_service`` with a fixed segment where a toolkit route has ``{id}`` is served first (split-the-api-kit DD-23, issue 788)."""

import httpx
import pytest
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from starlette.routing import BaseRoute, Route

from rdf_persistence.api.entrypoints.route_assembly import lift_fixed_routes
from tests.toy_service import ToyService, made

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A route that repeats a toolkit route stops the start",
    "routes that do not clash",
)

MEMBER = "/libraries/{t}/books/{aggregate_id}"
FIXED = "/libraries/{t}/books/workflow"


async def own() -> dict:
    return {"mine": True}


def position(app: FastAPI, method: str, path: str) -> int:
    """The index in the router of the route serving ``method`` on ``path``."""
    return next(
        i
        for i, route in enumerate(app.router.routes)
        if any(
            context.path == path and method in (context.methods or ())
            for context in iter_route_contexts([route])
        )
    )


# (method, path, lifted): a fixed segment in the id's place is lifted; a method the toolkit's
# shape lacks and a path of another length stay where they are
CASES = [
    pytest.param("GET", FIXED, True, id="fixed-segment-lifted"),
    pytest.param("POST", FIXED, False, id="method-the-toolkit-shape-lacks"),
    pytest.param("GET", f"{FIXED}/more", False, id="another-segment-count"),
]


@pytest.mark.parametrize(("method", "path", "lifted"), CASES)
async def test_a_route_is_lifted_ahead_of_the_toolkit_only_where_it_is_more_specific(
    method: str, path: str, lifted: bool
) -> None:
    toy = ToyService()
    toy.app.add_api_route(path, own, methods=[method])
    async with toy.app.router.lifespan_context(toy.app):
        mine = position(toy.app, method, path)
        theirs = position(toy.app, "GET", MEMBER)
    assert (mine < theirs) == lifted, (
        "the route is ahead of the toolkit's member route only if lifted"
    )


async def test_a_lifted_route_answers_and_the_member_route_still_reads_an_aggregate() -> None:
    toy = ToyService()
    toy.app.add_api_route(FIXED, own, methods=["GET"])
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        headers = toy.bearer("ada")
        _, book, _ = await made(http, headers)
        fixed = await http.get(f"{book.rsplit('/', 1)[0]}/workflow", headers=headers)
        member = await http.get(book, headers=headers)
    assert fixed.json() == {"mine": True}, "the consumer's handler answers the fixed path"
    assert member.status_code == httpx.codes.OK, "the toolkit's member route still reads the book"


@pytest.mark.spec(
    "rp-service-api", "The toolkit finds its own routes by identity", "an equal consumer route"
)
def test_an_equal_consumer_route_keeps_its_place_and_the_lift_precedes_the_toolkits_first() -> None:
    first = Route(MEMBER, own, methods=["GET"])
    last = Route("/libraries/{t}/other", own, methods=["GET"])
    equal = Route(MEMBER, own, methods=["GET"])
    fixed = Route(FIXED, own, methods=["GET"])
    assert equal == first, "the consumer's route is equal to the toolkit's first"
    assert equal is not first, "but it is another object"
    routes: list[BaseRoute] = [equal, first, last, fixed]
    lift_fixed_routes(routes, [first, last])
    assert [id(r) for r in routes] == [id(r) for r in (equal, fixed, first, last)], (
        "the lifted route goes before the toolkit's own first route; the equal consumer route stays"
    )


async def test_a_route_repeating_a_toolkit_route_still_stops_the_start() -> None:
    toy = ToyService()
    toy.app.add_api_route("/libraries/{t}/books/{x}", own, methods=["GET"])
    with pytest.raises(ValueError, match="repeats"):
        async with toy.app.router.lifespan_context(toy.app):
            pass


async def test_a_literal_sibling_of_a_root_activity_read_answers() -> None:
    """Issue 938: ``GET …/reviews/latest`` added after ``install_service`` reaches its own handler, not the generic read."""
    toy = ToyService()
    toy.app.add_api_route("/libraries/{t}/reviews/latest", own, methods=["GET"])
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        headers = toy.bearer("ada")
        _, book, _ = await made(http, headers)
        latest = await http.get(f"{book.rsplit('/books/', 1)[0]}/reviews/latest", headers=headers)
    assert latest.json() == {"mine": True}, "the consumer's handler answers, no 404 from the read"
