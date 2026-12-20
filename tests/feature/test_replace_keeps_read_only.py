"""A replace whose body leaves out the read-only fields keeps their stored values (the form's edit body, react-layer).

The React form sends an edit as the body it read minus every field its shape marks read-only. That is
safe only if the service keeps what a body leaves out, whether the slot is the workflow's, the
assignees', an activity root's toolkit-filled one or an internal one. The toy serves no derived slot.
"""

from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest

from rdf_persistence.core.domain.media import JSON
from tests.scene import Scene
from tests.toy_service import principal_of
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS, move, served, written

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A write body is a bounded JSON object that sets no internal slot",
    "a replace without the read-only keys keeps their values",
)

STATE = ("workflow_status", "assigned_to")
FILLED = ("started_at_time", "ended_at_time", "was_associated_with", "generations", "invalidations")
INTERNAL = ("database_name", "store_name")


async def _book(scene: Scene) -> str:
    """The scene's book, moved to ``in_review`` and assigned to rita: the toolkit set its state and assignees."""
    read = await scene.http.get(scene.book, headers=scene.headers("ada"))
    moved = await move(scene, "ada", {"target_state": "in_review"}, read.headers["etag"])
    assert moved.status_code == 200, moved.text
    assigned = await scene.http.put(
        f"{scene.book}/assignees",
        json={"assigned_to": [principal_of("rita")]},
        headers=scene.headers("ada", **{"If-Match": moved.headers["etag"]}),
    )
    assert assigned.status_code == 200, assigned.text
    return scene.book


async def _review(scene: Scene) -> str:
    """A review, a root that is an activity: the toolkit fills none of its toolkit-filled slots there."""
    made = await scene.http.post(
        f"{scene.tenant}/reviews",
        json={"label": "A review", "description": "Of Dune."},
        headers=scene.headers("ada"),
    )
    assert made.status_code == 201, made.text
    return made.headers["location"]


async def _tenant(scene: Scene) -> str:
    return scene.tenant


def _in_body(keys: tuple[str, ...]) -> Callable[[Scene, str], Awaitable[dict]]:
    """The values of ``keys`` in the body a GET of the aggregate answers."""

    async def held(scene: Scene, url: str) -> dict:
        body = (await scene.http.get(url, headers=scene.headers("ada"))).json()
        return {key: body[key] for key in keys if key in body}

    return held


async def _in_record(scene: Scene, url: str) -> dict:
    """What the tenant's record holds that no body shows: its database and its store."""
    record, _ = await scene.service.kit.tenancy.records.get(scene.tenant_iri)
    return {"database_name": record.database_name, "store_name": record.store_name}


# kind of read-only slot -> (sets the slots up and answers the URL, the keys the form leaves out, reads their values)
CASES = {
    "workflow state and assignees": (_book, STATE, _in_body(STATE)),
    "toolkit-filled slots of an activity root": (_review, FILLED, _in_body(FILLED)),
    "internal slots of the tenant": (_tenant, INTERNAL, _in_record),
}


@pytest.mark.parametrize("case", CASES)
async def test_a_replace_without_the_read_only_keys_is_accepted_and_keeps_their_values(
    case: str, tmp_path: Path
) -> None:
    prepare, left_out, held = CASES[case]
    workflow = written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS + "assignable: true\n")
    async with served(workflows=[workflow]) as scene:
        url = await prepare(scene)
        before = await held(scene, url)
        assert before or case.startswith("toolkit"), "the slots hold a value to be kept"
        read = await scene.http.get(url, headers=scene.headers("ada"))
        body = {key: value for key, value in read.json().items() if key not in left_out}
        body["description"] = "Changed."

        put = await scene.http.put(
            url,
            json=body,
            headers=scene.headers(
                "ada", **{"If-Match": read.headers["etag"], "Content-Type": JSON}
            ),
        )

        assert put.status_code == 200, put.text
        assert (await scene.http.get(url, headers=scene.headers("ada"))).json()[
            "description"
        ] == "Changed.", "the replace was made"
        assert await held(scene, url) == before, "a read-only value was changed by the replace"
