"""A served toy with a review workflow, and the moves and assignments of its books, for the route tests."""

import shutil
from collections.abc import AsyncIterator, Iterable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from rdflib import Dataset, Graph

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.schema.services.vocabulary import HAS_TARGET
from rdf_persistence.testkit import FakeStore
from tests.scene import Scene
from tests.toy import REVIEW_WORKFLOW, TOY_SCHEMA
from tests.toy_service import ADA, ToyService, principal_of

# a variant of the toy's review edges that names ``reader`` (tenant level, read only) where the toy names the assignee-bound ``reviewer``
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


@asynccontextmanager
async def served(
    schema: Path = TOY_SCHEMA,
    workflows: Sequence[Path] = (REVIEW_WORKFLOW,),
    iri_policy: IriPolicy | None = None,
    declined_moves: Iterable[str] = (),
    declined_routes: Iterable[str] = (),
) -> AsyncIterator[Scene]:
    """A tenant with a book, ada the librarian and rita the reader, over the toy served with ``schema``."""
    service = ToyService(
        schema=schema,
        workflows=workflows,
        iri_policy=iri_policy,
        declined_moves=declined_moves,
        declined_routes=declined_routes,
    )
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield await Scene.set_up(service, http)


async def graph_stored(scene: Scene, graph: str) -> Graph:
    """A copy of the graph named ``graph`` as the store holds it now (empty when no database has it)."""
    stored = Graph()
    for database in await scene.service.store.list_datasets():
        data = Dataset()
        data.parse(data=await scene.service.store.export_quads(database), format="nquads")
        for named in data.graphs():
            if str(named.identifier) == graph:
                stored += named
    return stored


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


async def assign(
    scene: Scene, who: str, principals: object, etag: str | None, url: str | None = None
):
    """``PUT …/assignees`` of the scene's book (or ``url``) as ``who``, with ``etag`` as ``If-Match`` when given."""
    headers = scene.headers(who, **({"If-Match": etag} if etag else {}))
    return await scene.http.put(
        f"{url or scene.book}/assignees", json={"assigned_to": principals}, headers=headers
    )


async def assignees_by_rest(scene: Scene, verb: str, who: str = ADA, etag: str = "") -> Any:
    """The scene's book assigned to rita by ``PUT``, or taken (``POST``) or dropped (``DELETE``) by ``who``."""
    if verb == "PUT":
        return await assign(scene, who, [principal_of("rita")], etag or scene.book_etag)
    return await scene.http.request(
        verb, f"{scene.book}/assignees/self", headers=scene.headers(who)
    )


class UnreadStore(FakeStore):
    """A ``FakeStore`` that, once ``armed``, answers no read of a thread after the next update."""

    armed = False
    updated = False

    async def update(self, dataset: str, sparql: str) -> None:
        await super().update(dataset, sparql)
        self.updated = self.armed

    async def query(self, dataset: str, sparql: str) -> Any:
        if self.updated and str(HAS_TARGET) in sparql:
            raise StoreUnavailable("down")
        return await super().query(dataset, sparql)


@asynccontextmanager
async def unread_after_write(scene: Scene, error: Exception) -> AsyncIterator[None]:
    """In the block, the first read of the scene's book after the next stored update raises ``error``.

    The relay is paused, or its own mark could be that update.
    """
    store = scene.service.store
    assert isinstance(store, FakeStore)

    async def fail() -> None:
        raise error

    async def arm() -> None:
        store.after_update = None
        store.after_read(scene.book_iri, fail)

    async with scene.service.kit.relay.paused():
        store.after_update = arm
        yield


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
