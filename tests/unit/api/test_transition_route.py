"""The move of an aggregate along its workflow over HTTP (toy-service-without-workarounds, D-1, D-2)."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from pydantic import ValidationError

from rdf_persistence import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    TransitionPage,
    TransitionRequest,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import Transition
from rdf_persistence.testkit import assert_isomorphic
from tests.scene import Scene
from tests.toy import REVIEW_WORKFLOW, graph_of
from tests.toy_service import (
    DUNE_BODY,
    ToyService,
    assert_problem,
    body_of,
    installed,
    nesting_shelf,
)
from tests.unit.api.transition_scene import (
    BOOK_TAG,
    ISSUE_WORKFLOW,
    MAGAZINE_TAG,
    SPECIAL_ISSUE_TAG,
    graph_stored,
    library_with,
    move,
    moved_issue,
    served,
    written,
)

pytestmark = pytest.mark.spec("rp-service-api", "The router moves an aggregate along its workflow")

BOOK = "https://example.org/books/b1"
REVIEW = "https://example.org/workflows/review"


@pytest.mark.parametrize(
    "body",
    [{}, {"target_state": "in_review", "extra": 1}, {"target_state": "Accepted!"}],
    ids=["no-target-state", "unknown-key", "off-pattern"],
)
def test_a_transition_request_refuses_a_body_off_its_model(body):  # D-1
    with pytest.raises(ValidationError):
        TransitionRequest.model_validate(body)


@pytest.mark.parametrize(
    "body",
    [{"target_state": "in_review"}, {"target_state": "draft", "comment": "chapter 3 is missing"}],
    ids=["no-comment", "with-comment"],
)
def test_a_transition_request_takes_a_state_name_and_an_optional_comment(body):  # D-1
    assert TransitionRequest.model_validate(body).model_dump(exclude_none=True) == body, (
        "the body round-trips"
    )


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves")
def test_a_transition_page_dumps_the_stored_records():  # D-1, DEC-10
    move = Transition(
        id="urn:uuid:5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c04e",
        used_resource=BOOK,
        from_state_iri=f"{REVIEW}/draft",
        to_state_iri=f"{REVIEW}/in_review",
    )
    page = TransitionPage(transitions=[move], total=1, limit=1, offset=0)
    dumped = page.model_dump(mode="json", exclude_none=True)
    assert dumped["transitions"][0]["to_state_iri"] == f"{REVIEW}/in_review", "the record's slots"
    assert (dumped["total"], dumped["limit"], dumped["offset"]) == (1, 1, 0), "the paging"


# -- the route (D-2, D-3) --


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a librarian sends a book to review",
)
async def test_a_move_answers_the_moved_document_with_its_new_version(
    reviewed: Scene,
) -> None:  # T1
    response = await move(reviewed, "ada", {"target_state": "in_review"}, reviewed.book_etag)
    assert response.status_code == 200, response.text
    assert response.json()["workflow_status"] == "review:in_review", "the document is moved"
    assert response.headers["etag"] != reviewed.book_etag, "the version is new"
    read = await reviewed.http.get(reviewed.book, headers=reviewed.headers("ada"))
    assert read.headers["etag"] == response.headers["etag"], "it is the version a read shows"


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a reviewer who may not edit accepts the book",
)
async def test_a_reader_moves_where_the_edge_gives_it_a_role_but_cannot_put(  # T1
    reviewed: Scene,
) -> None:
    moved = await move(reviewed, "ada", {"target_state": "in_review"}, reviewed.book_etag)
    response = await move(reviewed, "rita", {"target_state": "accepted"}, moved.headers["etag"])
    assert response.status_code == 200, response.text
    assert response.json()["workflow_status"] == "review:accepted", "the reader's move is made"
    put = await reviewed.http.put(
        reviewed.book,
        json=DUNE_BODY,
        headers=reviewed.headers("rita", **{"If-Match": response.headers["etag"]}),
    )
    assert_problem(put, 403, "forbidden")


# (who, body, If-Match: current or stale or none, status, problem): the book is in_review
REFUSALS = [
    ("ada", {"target_state": "accepted"}, "current", 403, "forbidden"),
    ("rita", {"target_state": "in_review"}, "current", 409, "conflict"),
    ("rita", {"target_state": "accepted"}, "stale", 409, "conflict"),
    ("rita", {"target_state": "accepted"}, None, 428, "precondition-required"),
    ("rita", {"target_state": "draft"}, "current", 422, "invalid-body"),
    ("rita", {"target_state": "Accepted!"}, "current", 422, "invalid-body"),
    ("rita", "target_state=accepted", "current", 415, "unsupported-media-type"),
]
REFUSAL_IDS = [
    "no-edge-role",
    "no-edge",
    "stale",
    "no-if-match",
    "no-comment",
    "bad-body",
    "not-json",
]


@pytest.mark.spec("rp-service-api", "The router moves an aggregate along its workflow")
@pytest.mark.spec(
    "rp-service-api", "The router moves an aggregate along its workflow", "a role not on the edge"
)
@pytest.mark.spec(
    "rp-service-api", "The router moves an aggregate along its workflow", "no If-Match"
)
@pytest.mark.parametrize(("who", "body", "version", "status", "problem"), REFUSALS, ids=REFUSAL_IDS)
async def test_a_move_the_workflow_or_the_request_refuses_changes_nothing(  # T1
    reviewed: Scene, who: str, body: dict | str, version: str | None, status: int, problem: str
) -> None:
    moved = await move(reviewed, "ada", {"target_state": "in_review"}, reviewed.book_etag)
    current = moved.headers["etag"]
    etag = {"current": current, "stale": reviewed.book_etag, None: None}[version]
    response = await move(reviewed, who, body, etag)
    assert_problem(response, status, problem)
    read = await reviewed.http.get(reviewed.book, headers=reviewed.headers("ada"))
    assert read.headers["etag"] == current, "nothing is stored"


async def test_a_move_to_an_iri_of_another_class_is_not_found(flat_reviewed: Scene) -> None:  # T1
    scene = flat_reviewed
    made = await scene.http.post(
        f"{scene.tenant}/shelves",
        json=body_of(nesting_shelf("Poetry")),
        headers=scene.headers("ada"),
    )
    shelf_iri = made.json()["id"]
    shelf_as_book = made.headers["location"].replace("/shelves/", "/books/")
    asked = f"{scene.tenant_iri}/{shelf_as_book.rsplit('/', 1)[1]}"
    assert asked == shelf_iri, "the book route asks the IRI of the shelf"
    before = await graph_stored(scene, graph_of(shelf_iri))
    assert len(before) > 0, "the shelf's graph is there to compare"
    response = await move(scene, "ada", {"target_state": "in_review"}, '"v1"', shelf_as_book)
    assert_problem(response, 404, "not-found")
    assert_isomorphic(before, await graph_stored(scene, graph_of(shelf_iri)))


async def test_the_comment_of_a_move_lands_in_the_thread(reviewed: Scene) -> None:  # T1
    moved = await move(reviewed, "ada", {"target_state": "in_review"}, reviewed.book_etag)
    response = await move(
        reviewed,
        "rita",
        {"target_state": "draft", "comment": "chapter 3 is missing"},
        moved.headers["etag"],
    )
    assert response.status_code == 200, response.text
    tenant_id = reviewed.tenant.rsplit("/", 1)[1]
    authorised = await reviewed.service.kit.require(
        reviewed.headers("ada")["Authorization"], tenant_id, Action.READ
    )
    async with reviewed.service.kit.collaboration(authorised) as collaboration:
        thread = await collaboration.thread(reviewed.book_iri)
    assert [c.body_value for c in thread] == ["chapter 3 is missing"], "the comment is posted"


# -- registration (DEC-5, T2) --


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a class under no workflow",
)
async def test_a_class_under_no_workflow_has_no_transitions_route(reviewed: Scene) -> None:  # T2
    made = await reviewed.http.post(
        f"{reviewed.tenant}/shelves",
        json=body_of(nesting_shelf("Poetry")),
        headers=reviewed.headers("ada"),
    )
    response = await move(
        reviewed, "ada", {"target_state": "in_review"}, '"v1"', made.headers["location"]
    )
    assert response.status_code == 404, "the shelf has no such path"
    history = await reviewed.http.get(
        f"{made.headers['location']}/transitions", headers=reviewed.headers("ada")
    )
    assert history.status_code == 404, "the shelf has no history path either"


def test_a_service_written_root_under_a_workflow_has_the_move_but_no_write(
    tmp_path: Path,
) -> None:  # T2
    schema = library_with(tmp_path, (BOOK_TAG, f"{BOOK_TAG}      rp_writes: service\n"))
    paths = ToyService(schema=schema).app.openapi()["paths"]
    member = "/libraries/{t}/books/{aggregate_id}"
    assert "post" in paths[f"{member}/transitions"], "the move is served"
    assert "get" in paths[f"{member}/transitions"], "the history is served"
    assert "put" not in paths[member], "the generic writes are not"


# -- a stored subclass on its parent's route (T8) --


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a subclass moved on its parent's route",
)
async def test_a_special_issue_moves_by_its_parents_workflow(tmp_path: Path) -> None:  # T8
    schema = library_with(tmp_path, (MAGAZINE_TAG, f"{MAGAZINE_TAG}      workflow: review\n"))
    async with served(schema) as scene:
        status, body = await moved_issue(scene, "accepted")
    assert status == 200, body
    assert body["workflow_status"] == "review:accepted", "the parent's edge is taken"


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves")
async def test_the_history_of_a_special_issue_is_listed_on_its_parents_path(
    tmp_path: Path,
) -> None:  # T8
    schema = library_with(tmp_path, (MAGAZINE_TAG, f"{MAGAZINE_TAG}      workflow: review\n"))
    async with served(schema) as scene:
        status, body = await moved_issue(scene, "accepted")
        assert status == 200, body
        url = f"{scene.tenant}/magazines/{body['id'].rsplit('/', 1)[1]}/transitions"
        response = await scene.http.get(url, headers=scene.headers("ada"))
    assert response.status_code == 200, response.text
    assert response.json()["total"] == 2, "both moves of the special issue are listed"


# (the state moved to, the status): the subclass's workflow has printed and no accepted
OWN_WORKFLOW = [("printed", 200), ("accepted", 409)]


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a subclass moved on its parent's route",
)
@pytest.mark.parametrize(("state", "status"), OWN_WORKFLOW, ids=["its-state", "parents-edge"])
async def test_a_special_issue_moves_by_the_workflow_it_names(
    tmp_path: Path, state: str, status: int
) -> None:  # T8
    schema = library_with(
        tmp_path,
        (MAGAZINE_TAG, f"{MAGAZINE_TAG}      workflow: review\n"),
        (SPECIAL_ISSUE_TAG, f"{SPECIAL_ISSUE_TAG}      workflow: issue\n"),
    )
    own = written(tmp_path, "issue.workflow.yaml", ISSUE_WORKFLOW)
    async with served(schema, [REVIEW_WORKFLOW, own]) as scene:
        answered, body = await moved_issue(scene, state)
    assert answered == status, body


# -- a declined move (workflow-route-control, DEC-1, DEC-2, D-1) --


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a declined move is not served",
)
async def test_a_declined_move_answers_405_and_keeps_the_history() -> None:  # E1
    async with served(declined_moves=["Book"]) as scene:
        response = await move(scene, "ada", {"target_state": "in_review"}, scene.book_etag)
        assert response.status_code == 405, "the class has no move route"
        assert response.headers["allow"] == "GET", "only the history is left"
        read = await scene.http.get(scene.book, headers=scene.headers("ada"))
        assert read.headers["etag"] == scene.book_etag, "the book's state is unchanged"
        history = await scene.http.get(f"{scene.book}/transitions", headers=scene.headers("ada"))
        assert history.status_code == 200, "the history of the moves stays"
        operations = scene.service.app.openapi()["paths"][
            "/libraries/{t}/books/{aggregate_id}/transitions"
        ]
    assert "post" not in operations, "the document describes no move"
    assert "get" in operations, "the document keeps the history"


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "the consumer's own move on a declined path",
)
async def test_the_consumers_own_move_answers_on_a_declined_path() -> None:  # E2
    async with served(declined_moves=["Book"]) as scene:
        app = scene.service.app

        @app.post("/libraries/{t}/books/{aggregate_id}/transitions")
        async def own_move(t: str, aggregate_id: str) -> dict:
            return {"mine": aggregate_id}

        response = await move(scene, "ada", {"target_state": "in_review"}, scene.book_etag)
    assert response.status_code == 200, response.text
    assert response.json()["mine"] == scene.book.rsplit("/", 1)[1], (
        "the consumer's endpoint answered"
    )


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a declined move is not served",
)
async def test_a_declined_class_leaves_another_class_under_the_workflow_moving(
    tmp_path: Path,
) -> None:  # E3
    schema = library_with(tmp_path, (MAGAZINE_TAG, f"{MAGAZINE_TAG}      workflow: review\n"))
    async with served(schema, declined_moves=["Book"]) as scene:
        status, body = await moved_issue(scene, "accepted")
        declined = await move(scene, "ada", {"target_state": "in_review"}, scene.book_etag)
    assert status == 200, body
    assert declined.status_code == 405, "the declined class still has no move"


@pytest.mark.spec(
    "rp-service-api",
    "The router moves an aggregate along its workflow",
    "a declined name that cannot be declined",
)
@pytest.mark.parametrize("name", ["Nope", "Shelf"], ids=["not-served", "under-no-workflow"])
def test_a_name_that_cannot_be_declined_stops_install_service(name: str) -> None:  # E4
    with pytest.raises(ValueError, match=name):
        installed(FastAPI(), ToyService(), declined_moves=[name])
