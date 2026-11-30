"""The move of an aggregate along its workflow over HTTP (toy-service-without-workarounds, D-1, D-2)."""

import shutil
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from pydantic import ValidationError

from rdf_persistence import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    TransitionPage,
    TransitionRequest,
)
from rdf_persistence.collaboration.domain.generated.rp_workflow import Transition
from tests.scene import Scene
from tests.toy import REVIEW_WORKFLOW, TOY_SCHEMA
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, body_of, nesting_shelf

BOOK = "https://example.org/books/b1"
REVIEW = "https://example.org/workflows/review"

# design.md Context: the toy's roles file has no ``reviewer``; ``reader`` (tenant level, read only) stands for it
REVIEW_FOR_REVIEWERS = """\
id: https://example.org/ns/library/workflows/review
workflow_name: review
workflow_states: [draft, in_review, accepted]
initial_state: draft
workflow_transitions:
  - {from_state: draft, to_state: in_review, transition_roles: [librarian]}
  - {from_state: in_review, to_state: accepted, transition_roles: [reader]}
  - {from_state: in_review, to_state: draft, transition_roles: [reader], comment_required: true}
"""
# a second workflow, for a subclass: a state (printed) its parent's review lacks, and no way to accepted
ISSUE_WORKFLOW = """\
id: https://example.org/ns/library/workflows/issue
workflow_name: issue
workflow_states: [draft, in_review, printed]
initial_state: draft
workflow_transitions:
  - {from_state: draft, to_state: in_review, transition_roles: [librarian]}
  - {from_state: in_review, to_state: printed, transition_roles: [librarian]}
"""
MAGAZINE_TAG = "      rp_path: magazines\n      database: tenant\n"
SPECIAL_ISSUE_TAG = "    slots: [theme]\n    annotations:\n      database: tenant\n"
BOOK_TAG = "      rp_path: books\n      database: tenant\n      workflow: review\n"
ISSUE = {"label": "Winter", "description": "Described.", "type": "SpecialIssue", "theme": "snow"}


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


@asynccontextmanager
async def served(
    schema: Path = TOY_SCHEMA, workflows: Sequence[Path] = (REVIEW_WORKFLOW,)
) -> AsyncIterator[Scene]:
    """A tenant with a book, ada the librarian and rita the reader, over the toy served with ``schema``."""
    service = ToyService(schema=schema, workflows=workflows)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield await Scene.set_up(service, http)


def written(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text)
    return path


def library_with(tmp_path: Path, *edits: tuple[str, str]) -> Path:
    """A copy of the toy library whose ``books.yaml`` has each ``(old, new)`` edit made."""
    project = tmp_path / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    for old, new in edits:
        assert old in books, f"the fixture still has {old!r}"
        books = books.replace(old, new)
    (project / "books.yaml").write_text(books)
    return project / "library.yaml"


async def move(scene: Scene, who: str, body: dict | str, etag: str | None, url: str | None = None):
    """``POST …/transitions`` of the scene's book (or ``url``) as ``who``; a ``str`` body is sent as plain text."""
    headers = scene.headers(who, **({"If-Match": etag} if etag else {}))
    target = f"{url or scene.book}/transitions"
    if isinstance(body, str):
        return await scene.http.post(
            target, content=body, headers={**headers, "Content-Type": "text/plain"}
        )
    return await scene.http.post(target, json=body, headers=headers)


@pytest.fixture
async def reviewed(tmp_path: Path) -> AsyncIterator[Scene]:
    """The scene over a review workflow whose ``in_review`` edges belong to the reader."""
    async with served(workflows=[written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS)]) as scene:
        yield scene


async def test_a_move_answers_the_moved_document_with_its_new_version(
    reviewed: Scene,
) -> None:  # T1
    response = await move(reviewed, "ada", {"target_state": "in_review"}, reviewed.book_etag)
    assert response.status_code == 200, response.text
    assert response.json()["workflow_status"] == "review:in_review", "the document is moved"
    assert response.headers["etag"] != reviewed.book_etag, "the version is new"
    read = await reviewed.http.get(reviewed.book, headers=reviewed.headers("ada"))
    assert read.headers["etag"] == response.headers["etag"], "it is the version a read shows"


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


async def test_a_move_to_an_iri_of_another_class_is_not_found(reviewed: Scene) -> None:  # T1
    made = await reviewed.http.post(
        f"{reviewed.tenant}/shelves",
        json=body_of(nesting_shelf("Poetry")),
        headers=reviewed.headers("ada"),
    )
    shelf_as_book = made.headers["location"].replace("/shelves/", "/books/")
    response = await move(reviewed, "ada", {"target_state": "in_review"}, '"v1"', shelf_as_book)
    assert_problem(response, 404, "not-found")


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


def test_a_service_written_root_under_a_workflow_has_the_move_but_no_write(
    tmp_path: Path,
) -> None:  # T2
    schema = library_with(tmp_path, (BOOK_TAG, f"{BOOK_TAG}      rp_writes: service\n"))
    paths = ToyService(schema=schema).app.openapi()["paths"]
    member = "/libraries/{t}/books/{aggregate_id}"
    assert "post" in paths[f"{member}/transitions"], "the move is served"
    assert "put" not in paths[member], "the generic writes are not"


# -- a stored subclass on its parent's route (T8) --


async def moved_issue(scene: Scene, state: str) -> tuple[int, dict]:
    """Create a ``SpecialIssue`` through ``magazines``, move it to ``in_review``, then to ``state``."""
    created = await scene.http.post(
        f"{scene.tenant}/magazines", json=ISSUE, headers=scene.headers("ada")
    )
    assert created.status_code == 201, created.text
    first = await move(
        scene,
        "ada",
        {"target_state": "in_review"},
        created.headers["etag"],
        created.headers["location"],
    )
    assert first.status_code == 200, first.text
    assert first.json()["type"] == "SpecialIssue", "the answer renders the stored class"
    second = await move(
        scene, "ada", {"target_state": state}, first.headers["etag"], created.headers["location"]
    )
    return second.status_code, second.json()


async def test_a_special_issue_moves_by_its_parents_workflow(tmp_path: Path) -> None:  # T8
    schema = library_with(tmp_path, (MAGAZINE_TAG, f"{MAGAZINE_TAG}      workflow: review\n"))
    async with served(schema) as scene:
        status, body = await moved_issue(scene, "accepted")
    assert status == 200, body
    assert body["workflow_status"] == "review:accepted", "the parent's edge is taken"


# (the state moved to, the status): the subclass's workflow has printed and no accepted
OWN_WORKFLOW = [("printed", 200), ("accepted", 409)]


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
