"""A route added after ``install_service`` that repeats a toolkit route stops the start (workflow-route-control, DEC-3 to DEC-5)."""

import httpx
import pytest
from fastapi import APIRouter, FastAPI
from starlette.routing import Mount

from tests.toy_service import ToyService, installed

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A route that repeats a toolkit route stops the start",
    "a later included router repeats the move",
)

MOVE = "/libraries/{t}/books/{aggregate_id}/transitions"
MOVE_OTHER_NAME = "/libraries/{t}/books/{cm_id}/transitions"
MEMBER = "/libraries/{t}/books/{aggregate_id}"


async def own() -> dict:
    return {"mine": True}


async def start(app: FastAPI) -> None:
    """Run the app's start-up and shut-down, as a production server does."""
    async with app.router.lifespan_context(app):
        pass


# (method, later path, toolkit path, hints declined_moves): a later route repeating a toolkit one
CLASHES = [
    ("POST", MOVE_OTHER_NAME, MOVE, True),
    ("PUT", "/libraries/{t}/books/{x}", MEMBER, False),
]


@pytest.mark.spec(
    "rp-service-api",
    "A route that repeats a toolkit route stops the start",
    "a later route repeats the move",
)
@pytest.mark.spec(
    "rp-service-api",
    "A route that repeats a toolkit route stops the start",
    "a later route repeats another generic route",
)
@pytest.mark.parametrize(
    ("method", "path", "toolkit_path", "hinted"), CLASHES, ids=["the-move", "another-route"]
)
async def test_a_later_route_that_repeats_a_toolkit_route_stops_the_start(  # E5, E6
    method: str, path: str, toolkit_path: str, hinted: bool
) -> None:
    toy = ToyService()
    toy.app.add_api_route(path, own, methods=[method])
    with pytest.raises(ValueError) as refused:
        await start(toy.app)
    message = str(refused.value)
    assert method in message, "the message names the method"
    assert path in message, "the message names the route"
    assert toolkit_path in message, "the message names the toolkit's route"
    assert ("declined_moves" in message) == hinted, "only a move points at declined_moves"
    assert await toy.store.list_datasets() == [], "no database was created"


@pytest.mark.spec(
    "rp-service-api",
    "A route that repeats a toolkit route stops the start",
    "routes that do not clash",
)
async def test_routes_that_do_not_clash_let_the_service_start() -> None:  # E7
    toy = ToyService()
    toy.app.add_api_route(MEMBER, own, methods=["PATCH"])
    toy.app.add_api_route("/elsewhere", own, methods=["GET"])
    toy.app.router.routes.append(Mount("/static", app=FastAPI()))
    await start(toy.app)


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "the consumer's own move on a declined path",
)
async def test_the_consumers_move_on_a_declined_class_lets_the_service_start() -> None:  # E2
    toy = ToyService(declined_moves=["Book"])
    toy.app.add_api_route(MOVE_OTHER_NAME, own, methods=["POST"])
    await start(toy.app)


@pytest.mark.spec(
    "rp-service-api",
    "A route that repeats a toolkit route stops the start",
    "an earlier route keeps overriding",
)
async def test_a_route_registered_before_install_service_keeps_answering() -> None:  # E8
    app = FastAPI()
    app.add_api_route(MOVE, own, methods=["POST"])
    toy = ToyService()
    installed(app, toy)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http,
    ):
        response = await http.post("/libraries/t1/books/b1/transitions")
    assert response.json() == {"mine": True}, "the consumer's route answers"


@pytest.mark.spec(
    "rp-service-api", "A route that repeats a toolkit route stops the start", "a prefix"
)
async def test_a_clash_is_named_by_its_full_path_under_a_prefix() -> None:  # E9
    app = FastAPI()
    installed(app, ToyService(), prefix="/api")
    app.add_api_route("/api/libraries/{t}/books/{x}", own, methods=["PUT"])
    with pytest.raises(ValueError, match="/api/libraries/"):
        await start(app)


async def test_a_clash_inside_a_later_included_router_stops_the_start() -> None:  # E10
    toy = ToyService()
    later = APIRouter()
    later.add_api_route("/libraries/{t}/books/{x}/transitions", own, methods=["POST"])
    toy.app.include_router(later)
    with pytest.raises(ValueError) as refused:
        await start(toy.app)
    assert "POST" in str(refused.value), "the message names the method"
    assert "/libraries/{t}/books/{x}/transitions" in str(refused.value), (
        "the message names the route"
    )
