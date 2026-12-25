"""The GraphQL endpoint against Fuseki: a page, a nested read and a hidden reference (#1253)."""

from typing import Any

import httpx
import pytest

from rdf_persistence.api import ToolkitSettings
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import GraphqlSettings
from tests.scene import Scene, ban_reading
from tests.toy_service import ADA, DUNE_BODY, ToyService

SERVES = "A read-only GraphQL endpoint serves the schema's aggregates"
CHECKED = "GraphQL reads pass the same access check as the HTTP API"


@pytest.fixture(scope="session")
def toolkit() -> ToolkitSettings:
    """The lane's settings with GraphQL switched on."""
    return ToolkitSettings(graphql=GraphqlSettings(enabled=True))


@pytest.fixture
async def scene(toy: ToyService, client: httpx.AsyncClient) -> Scene:
    return await Scene.set_up(toy, client)


async def made(scene: Scene, path: str, body: dict[str, Any]) -> dict[str, Any]:
    """An aggregate ada makes under ``path``, as the HTTP API answers it."""
    answer = await scene.http.post(f"{scene.tenant}/{path}", json=body, headers=scene.headers(ADA))
    assert answer.status_code == 201, answer.text
    return answer.json()


async def book_by(scene: Scene, label: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """A book ``label`` and its own author, named after it."""
    author = await made(scene, "authors", {"label": f"by {label}", "description": "Writes."})
    book = await made(scene, "books", {**DUNE_BODY, "label": label, "written_by": author["id"]})
    return book, author


async def ask(scene: Scene, query: str, **variables: str) -> dict[str, Any]:
    answer = await scene.http.post(
        f"{scene.tenant}/rp-graphql",
        json={"query": query, "variables": variables},
        headers=scene.headers(ADA),
    )
    assert answer.status_code == 200, answer.text
    return answer.json()


@pytest.mark.spec("rp-graphql-surface", SERVES, "a nested read in one query")
async def test_a_book_is_read_with_its_chapters_and_its_author(scene: Scene) -> None:
    book, author = await book_by(scene, "rdf one")
    answer = await ask(
        scene,
        "query($i: ID!) { book(id: $i) { id label chapters { number } written_by { id label } } }",
        i=book["id"],
    )
    assert answer == {
        "data": {
            "book": {
                "id": book["id"],
                "label": "rdf one",
                "chapters": [{"number": chapter["number"]} for chapter in book["chapters"]],
                "written_by": {"id": author["id"], "label": "by rdf one"},
            }
        }
    }


@pytest.mark.spec("rp-graphql-surface", SERVES, "a page with filters")
async def test_a_filtered_page_is_the_listing_s(scene: Scene) -> None:
    for label in ("rdf two", "rdf one", "rdf three"):
        await book_by(scene, label)
    answer = await ask(
        scene,
        '{ bookPage(filter: [{name: "label~", value: "RDF"}, {name: "sort", value: "label"}],'
        " limit: 2, offset: 1) { total items { label } } }",
    )
    assert answer == {
        "data": {"bookPage": {"total": 3, "items": [{"label": "rdf three"}, {"label": "rdf two"}]}}
    }


@pytest.mark.spec("rp-graphql-surface", CHECKED, "a hidden reference")
async def test_a_hidden_author_on_a_page_is_null_alone(scene: Scene) -> None:
    _, hidden = await book_by(scene, "rdf one")
    await book_by(scene, "rdf two")
    await ban_reading(scene, hidden["id"])
    answer = await ask(
        scene,
        '{ bookPage(filter: [{name: "label~", value: "rdf"}, {name: "sort", value: "label"}])'
        " { items { label written_by { label } } } }",
    )
    assert answer["data"]["bookPage"]["items"] == [
        {"label": "rdf one", "written_by": None},
        {"label": "rdf two", "written_by": {"label": "by rdf two"}},
    ]
    (error,) = answer["errors"]
    assert error["path"] == ["bookPage", "items", 0, "written_by"]
    assert error["extensions"]["problem"]["status"] == 403
