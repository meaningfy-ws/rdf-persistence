"""The set-up of the cascade-delete tests, shared by the unit file and the feature steps (spec: rp-service-api, PD-7).

The fixture is design.md's *Cascade* worked example: a shelf naming books, a shelf naming an author. A schema
copy of the toy annotates one class (``rp_writes: service``, ``rp_on_referenced_delete: refuse``); the
generated classes are the same, so one set of models serves them all.
"""

import shutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from rdf_persistence import GrantSet, UnitOfWork
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.iris.domain.layout import graph_iri
from tests.events_follow import reshape_grants
from tests.fixtures.library.domain.generated.books import Author
from tests.scene import Scene
from tests.toy import TOY_SCHEMA, toy_mapper
from tests.toy_service import DUNE_BODY, ToyService, principal_of

SHELF_BODY = {"label": "Shelf", "description": "A shelf.", "member_class": "Book"}
AUTHOR_BODY = {"label": "Herbert", "description": "An author."}
AUTHOR_TAG = "      rp_path: authors\n"
BOOK_TAG = "      rp_path: books\n"


class Shelves:
    """The scene's tenant, and what a test adds to it."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        self.http = scene.http

    async def made(self, collection: str, body: dict) -> str:
        response = await self.http.post(
            f"{self.scene.tenant}/{collection}", json=body, headers=self.scene.headers("ada")
        )
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    async def book(self, **slots: str) -> str:
        return await self.made("books", {**DUNE_BODY, **slots})

    async def shelf(self, *members: str, member_class: str = "Book") -> str:
        return await self.made(
            "shelves", {**SHELF_BODY, "member_class": member_class, "has_part": list(members)}
        )

    def url(self, iri: str, collection: str = "shelves") -> str:
        return f"{self.scene.tenant}/{collection}/{iri.rsplit('/', 1)[1]}"

    async def version(self, iri: str, collection: str = "shelves") -> str:
        got = await self.http.get(self.url(iri, collection), headers=self.scene.headers("ada"))
        return got.headers["etag"]

    async def cascade(
        self,
        iri: str,
        *,
        who: str = "ada",
        query: str = "cascade=members",
        collection: str = "shelves",
        if_match: str | None = "current",
    ) -> httpx.Response:
        headers = self.scene.headers(who)
        if if_match is not None:
            headers["If-Match"] = (
                await self.version(iri, collection) if if_match == "current" else if_match
            )
        return await self.http.delete(f"{self.url(iri, collection)}?{query}", headers=headers)

    async def stored(self, *iris: str) -> dict[str, Graph]:
        """The graph of each of ``iris`` that is stored."""
        found: dict[str, Graph] = {}
        kit = self.scene.service.kit
        async with kit.session(self.scene.tenant_iri, principal_of("ada")) as session:
            for head in await session.heads(list(iris)):
                found[head.head_iri] = (await session.get_graph(head.head_iri))[0]
        return found

    async def grant_delete(self, who: str, *iris: str) -> None:
        def edit(held: GrantSet) -> GrantSet:
            grants = [
                Grant(assignee=principal_of(who), target=str(graph_iri(i)), action=Action.DELETE)
                for i in iris
            ]
            return GrantSet(grants=[*held.grants, *grants])

        await reshape_grants(self.scene, edit)


def same(before: dict[str, Graph], after: dict[str, Graph], message: str) -> None:
    assert before.keys() == after.keys(), f"{message}: the same aggregates are stored"
    assert all(isomorphic(before[iri], after[iri]) for iri in before), f"{message}: unchanged"


def library_with(tmp_path_factory: pytest.TempPathFactory, tag: str, annotation: str) -> Path:
    """The toy library with ``annotation`` added under the line ``tag`` of ``books.yaml`` (the generated classes are the same)."""
    project = tmp_path_factory.mktemp("cascade") / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    assert tag in books, "the fixture still names the class's path"
    (project / "books.yaml").write_text(books.replace(tag, f"{tag}{annotation}"))
    return project / "library.yaml"


def authors_by_service_schema(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """``Author`` is annotated ``rp_writes: service``."""
    return library_with(tmp_path_factory, AUTHOR_TAG, "      rp_writes: service\n")


def books_that_refuse_schema(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """``Book`` is annotated ``rp_on_referenced_delete: refuse``."""
    return library_with(tmp_path_factory, BOOK_TAG, "      rp_on_referenced_delete: refuse\n")


@asynccontextmanager
async def served(schema: Path, *, toolkit: ToolkitSettings | None = None) -> AsyncIterator[Shelves]:
    toy = ToyService(schema=schema, toolkit=toolkit)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield Shelves(await Scene.set_up(toy, http))


async def stored_author(shelves: Shelves) -> str:
    """An author, written the way the consumer writes it: through a session."""
    kit, tenant = shelves.scene.service.kit, shelves.scene.tenant_iri
    iri = str(kit.iris.mint_aggregate(tenant, "author", "authors"))
    async with kit.session(tenant, principal_of("ada")) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(Author.model_validate({**AUTHOR_BODY, "id": iri}))
        await work.commit()
    return iri
