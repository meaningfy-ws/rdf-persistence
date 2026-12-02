"""The router's unit tests run against fakes and in-process requests: any socket connection is a failure."""

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.testkit import no_network  # noqa: F401  (fixture)
from tests.scene import Scene
from tests.toy_service import ToyService
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS, served, written


@pytest.fixture(autouse=True)
def _offline(no_network: None) -> None:  # noqa: F811
    """Block the network for every test of this folder."""


@pytest.fixture
async def service() -> AsyncIterator[ToyService]:
    toy = ToyService()
    async with toy.app.router.lifespan_context(toy.app):
        yield toy


@pytest.fixture
async def client(service: ToyService) -> AsyncIterator[httpx.AsyncClient]:
    async with service.client() as http:
        yield http


@pytest.fixture
async def scene(service: ToyService, client: httpx.AsyncClient) -> Scene:
    return await Scene.set_up(service, client)


@pytest.fixture
async def reviewed(tmp_path: Path) -> AsyncIterator[Scene]:
    """The scene over a review workflow whose ``in_review`` edges belong to the reader."""
    async with served(workflows=[written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS)]) as scene:
        yield scene


@pytest.fixture
async def flat_reviewed(tmp_path: Path) -> AsyncIterator[Scene]:
    """``reviewed`` under a flat IRI policy, where a book's IRI and a shelf's IRI come from one template."""
    flat = IriPolicy(aggregate_template="{tenant}/{id}")
    workflows = [written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS)]
    async with served(workflows=workflows, iri_policy=flat) as scene:
        yield scene
