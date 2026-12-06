"""The worked example of the members route (design.md of ``collection-members-route``), shared by its tests.

Nesting shelves: ``root`` holds ``b1``, ``b6`` and ``mid``; ``mid`` holds ``b2``, ``b3`` and ``leaf``; ``leaf``
holds ``b4`` and ``b5``; ``b6`` was named in ``root`` and then deleted. ``ada`` reads everything; ``rita``
stands for the reader who is prohibited from what a test says.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest
from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised, MemberPage
from tests.scene import Scene, everyone_has_a_role
from tests.toy import TOY_SCHEMA, graph_of
from tests.toy_service import ToyService, body_of, dune_book, nesting_shelf, principal_of

MEMBERS = "members"
BOOK_COLLECTION_TAG = "      rp_path: book-collections\n"


def add_members_route(service: ToyService, kit, suffix: str) -> None:
    """``GET …/shelves/{id}/<suffix>`` over a kit whose session drops a member (the real route is on ``members``)."""
    api = DocumentApi(kit, kit.documents.aggregates["shelves"])
    as_caller = Depends(kit.gate.caller)
    may_read = Depends(kit.gate.aggregate("shelves", Action.READ))

    async def members(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_read,
    ) -> Response:
        return await api.members(request, caller, checked)

    router = APIRouter()
    router.add_api_route(
        f"/{kit.settings.tenant_segment}/{{t}}/shelves/{{aggregate_id}}/{suffix}",
        members,
        methods=["GET"],
    )
    service.app.include_router(router)


@pytest.fixture(scope="module")
def service_written_schema(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The toy library whose ``BookCollection`` is annotated ``rp_writes: service`` (the generated classes are the same)."""
    project = tmp_path_factory.mktemp("written") / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    assert BOOK_COLLECTION_TAG in books, "the fixture still names the book collections' path"
    (project / "books.yaml").write_text(
        books.replace(BOOK_COLLECTION_TAG, f"{BOOK_COLLECTION_TAG}      rp_writes: service\n")
    )
    return project / "library.yaml"


@dataclass
class Library:
    scene: Scene
    iris: dict[str, str]

    def url(self, name: str, query: str = "", suffix: str = MEMBERS) -> str:
        shelf = self.iris[name]
        return f"{self.scene.tenant}/shelves/{shelf.rsplit('/', 1)[1]}/{suffix}?{query}"

    async def read(
        self, name: str, query: str = "", who: str = "ada", suffix: str = MEMBERS, **headers: str
    ) -> httpx.Response:
        return await self.scene.http.get(
            self.url(name, query, suffix), headers={**self.scene.headers(who), **headers}
        )

    async def page(self, name: str, query: str = "", who: str = "ada") -> MemberPage:
        response = await self.read(name, query, who)
        assert response.status_code == 200, response.text
        return MemberPage.model_validate(response.json())

    async def make(self, path: str, body: dict) -> str:
        """Create an aggregate as ``ada`` and return its IRI."""
        made = await self.scene.http.post(
            f"{self.scene.tenant}/{path}", json=body, headers=self.scene.headers("ada")
        )
        assert made.status_code == 201, made.text
        return str(made.json()["id"])

    async def hide(self, *names: str) -> None:
        """Make rita a reader of the tenant who is prohibited from reading each of ``names``."""
        await everyone_has_a_role(
            self.scene,
            *(
                Prohibition(
                    assignee=principal_of("rita"),
                    target=graph_of(self.iris[name]),
                    action=Action.READ,
                )
                for name in names
            ),
        )

    def ordered(self, *names: str) -> list[str]:
        """``names`` in the order of their IRIs, the order a page lists them in (the IRIs are random)."""
        return sorted(names, key=lambda name: self.iris[name])

    def named(self, page: MemberPage) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri[item["id"]] for item in page.items]


async def build_library(scene: Scene) -> Library:
    """Make the worked example in the scene's tenant, and delete ``b6``."""
    library = Library(scene, {})
    iris = library.iris
    for name in ("b1", "b2", "b3", "b4", "b5", "b6"):
        iris[name] = await library.make("books", body_of(dune_book(name)))
    iris["leaf"] = await library.make(
        "shelves", body_of(nesting_shelf(has_part=[iris["b4"], iris["b5"]]))
    )
    iris["mid"] = await library.make(
        "shelves", body_of(nesting_shelf(has_part=[iris["b2"], iris["b3"], iris["leaf"]]))
    )
    iris["root"] = await library.make(
        "shelves", body_of(nesting_shelf(has_part=[iris["b1"], iris["b6"], iris["mid"]]))
    )
    gone = iris["b6"].rsplit("/", 1)[1]
    headers = scene.headers("ada")
    book = await scene.http.get(f"{scene.tenant}/books/{gone}", headers=headers)
    deleted = await scene.http.delete(
        f"{scene.tenant}/books/{gone}", headers={**headers, "If-Match": book.headers["etag"]}
    )
    assert deleted.status_code == 204, deleted.text
    return library
