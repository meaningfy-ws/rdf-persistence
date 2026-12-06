"""SPIKE-1 (DEC-4, S-6): the generic routes serve a root that is an ``Activity`` (PD-34)."""

import httpx
import pytest

from tests.fixtures.library.domain.generated.books_activities import Review
from tests.scene import Scene
from tests.toy_service import body_of

pytestmark = pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", confidence="medium"
)


def a_review_body() -> dict:
    """A review as a client describes it: the service mints the id."""
    review = Review.model_construct(label="A review", description="A review of Dune.")
    return body_of(review)


async def test_s6_a_review_is_posted_and_read_back(scene: Scene, client: httpx.AsyncClient) -> None:
    made = await client.post(
        f"{scene.tenant}/reviews", json=a_review_body(), headers=scene.headers("ada")
    )
    assert made.status_code == 201, made.text
    read = await client.get(made.headers["location"], headers=scene.headers("ada"))
    assert read.status_code == 200, read.text
    assert read.json()["label"] == "A review"


def invalidation(activity: str, at_time: str) -> dict:
    return {
        "activity": activity,
        "at_time": at_time,
        "entity": "https://0.0.com",
        "entity_version": "",
    }


async def test_a_value_in_a_slot_the_toolkit_fills_is_refused_and_nothing_is_stored(
    scene: Scene, client: httpx.AsyncClient
) -> None:
    """#741, the body of #729: a root activity's ``invalidations`` are the toolkit's, not the caller's."""
    body = {
        "label": "",
        "invalidations": [invalidation("https://0.dev", "2000-01-01T00:04:00+00:00")],
    }
    refused = await client.post(f"{scene.tenant}/reviews", json=body, headers=scene.headers("ada"))
    assert refused.status_code == 422, refused.text
    assert "invalidations is filled by the toolkit" in refused.text
    listed = await client.get(f"{scene.tenant}/reviews", headers=scene.headers("ada"))
    assert listed.json()["items"] == [], "the refused body stored nothing"
