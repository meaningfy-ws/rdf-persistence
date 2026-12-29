"""The toy service with GraphQL writes on, and what the tests of its mutations ask of it."""

from collections.abc import AsyncIterator, Iterable, Mapping
from contextlib import asynccontextmanager
from typing import Any

import httpx

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.testkit import FakeStore
from tests.scene import Scene
from tests.toy_service import ADA, ToyService
from tests.unit.api.transition_scene import BOOK_TAG

# the edit of ``library_with`` by which the service writes ``Book`` itself
SERVICE_BOOK = (BOOK_TAG, f"{BOOK_TAG}      rp_writes: service\n")
FAILED = "the mutation is applied, but its answer failed: read the rest"


class FailingStore(FakeStore):
    """A ``FakeStore`` whose next update raises ``fails_with``."""

    fails_with: Exception | None = None

    async def update(self, dataset: str, sparql: str, *args: Any, **kwargs: Any) -> Any:
        if self.fails_with is not None:
            raise self.fails_with
        return await super().update(dataset, sparql, *args, **kwargs)


def settings(*, writes: bool = True, deletes: bool = True, **limits: int) -> ToolkitSettings:
    graphql = GraphqlSettings(enabled=True, allow_writes=writes, allow_deletes=deletes, **limits)
    return ToolkitSettings(graphql=graphql)


@asynccontextmanager
async def library(
    declined_moves: Iterable[str] = (), toy_args: Mapping[str, Any] = {}, **limits: int
) -> AsyncIterator[Scene]:
    """The scene (one book) on a toy with GraphQL writes and deletes on; ``toy_args`` go to it."""
    toy = ToyService(
        store=FailingStore(),
        toolkit=settings(**limits),
        declined_moves=declined_moves,
        **toy_args,
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def post(
    scene: Scene, query: str, *, headers: dict[str, str] | None = None, **variables: Any
) -> dict[str, Any]:
    answer = await scene.http.post(
        f"{scene.tenant}/rp-graphql",
        json={"query": query, "variables": variables},
        headers=headers or scene.headers(ADA),
    )
    assert answer.status_code == 200, answer.text
    return answer.json()


async def made(scene: Scene, path: str, body: dict[str, Any]) -> str:
    answer = await scene.http.post(f"{scene.tenant}/{path}", json=body, headers=scene.headers(ADA))
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


async def rest(scene: Scene, path: str, iri: str) -> httpx.Response:
    url = f"{scene.tenant}/{path}/{iri.rsplit('/', 1)[1]}"
    return await scene.http.get(url, headers=scene.headers(ADA))


async def version_of(scene: Scene, path: str, iri: str) -> str:
    return (await rest(scene, path, iri)).headers["etag"].strip('"')


def problems(answer: dict[str, Any]) -> list[tuple[list[Any], str]]:
    """Each error's path and the slug of its problem."""
    return [
        (e["path"], e["extensions"]["problem"]["type"].rsplit("/", 1)[1])
        for e in answer.get("errors", [])
    ]


def applied_of(answer: dict[str, Any], field: str) -> dict[str, str]:
    """What the one error at ``field`` says is applied; it carries no problem, as nothing is refused."""
    (error,) = [e for e in answer["errors"] if e["path"][0] == field]
    assert (error["message"], error["path"]) == (FAILED, [field])
    assert set(error["extensions"]) == {"applied"}, error
    return error["extensions"]["applied"]


def same_problem(answer: dict[str, Any], rest_answer: httpx.Response) -> None:
    """The one error carries REST's problem of the same act, but for ``instance``."""
    (error,) = answer["errors"]
    expected = rest_answer.json()
    expected.pop("instance", None)
    found = error["extensions"]["problem"]
    found.pop("instance", None)
    assert found == expected, "REST's problem"


def mutation_fields(toolkit: ToolkitSettings, declined_moves: Iterable[str] = ()) -> set[str]:
    kit = ToyService(toolkit=toolkit, declined_moves=declined_moves).kit
    made_type = build_schema(kit).mutation_type
    return set() if made_type is None else set(made_type.fields)
