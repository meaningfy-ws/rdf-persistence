"""A route serves a subclass with no path of its own as itself (spec: rp-service-api, replace-keeps-its-class).

The toy's ``SpecialIssue`` extends ``Magazine`` and has no ``rp_path``, so the magazines' route is its route.
The fixture stores one directly, as the store would hold it, and each test goes through the HTTP routes:
reads, the listing, a shelf's members, creates (T6) and replaces (T7).
"""

import json
from dataclasses import dataclass
from typing import Any

import httpx
import pytest
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON_LD, TURTLE
from rdf_persistence.testkit import assert_isomorphic
from tests.scene import Scene
from tests.toy_service import assert_problem, body_of, nesting_shelf

LABELLED = {"label": "Spring", "description": "Described."}
STORED = {"label": "Winter", "description": "Described.", "theme": "snow"}


@dataclass
class Issue:
    """A stored aggregate, with the way to reach and to replace it."""

    scene: Scene
    iri: str
    version: str

    @property
    def url(self) -> str:
        return f"{self.scene.tenant}/magazines/{self.iri.rsplit('/', 1)[1]}"

    async def read(self, **headers: str) -> httpx.Response:
        return await self.scene.http.get(self.url, headers=self.scene.headers("ada", **headers))

    async def put(self, body: dict[str, Any]) -> httpx.Response:
        headers = self.scene.headers("ada", **{"If-Match": f'"{self.version}"'})
        return await self.scene.http.put(self.url, json={"id": self.iri, **body}, headers=headers)

    def operation(self, body: dict[str, Any]) -> dict[str, Any]:
        return {
            "method": "PUT",
            "rp_path": "magazines",
            "id": self.iri.rsplit("/", 1)[1],
            "if_match": f'"{self.version}"',
            "body": {"id": self.iri, **body},
        }

    async def batch(self, *operations: dict[str, Any]) -> httpx.Response:
        return await self.scene.http.post(
            f"{self.scene.tenant}/rp-transactions",
            json={"operations": list(operations)},
            headers=self.scene.headers("ada"),
        )


async def store(scene: Scene, cls_name: str, body: dict[str, Any]) -> Issue:
    """Write an aggregate of ``cls_name`` under the magazines' path, straight to the store."""
    kit = scene.service.kit
    iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "magazine", "magazines"))
    triples = kit.documents.expand({"id": iri, **body}, kit.view.get_class(cls_name))
    async with kit.session(scene.tenant_iri, "ada") as session:
        version = await session.add_graph(iri, triples)
    return Issue(scene, iri, version)


@pytest.fixture
async def issue(scene: Scene) -> Issue:
    return await store(scene, "SpecialIssue", STORED)


@pytest.fixture
async def plain(scene: Scene) -> Issue:
    return await store(scene, "Magazine", {"label": "Winter", "description": "Described."})


def class_iri(scene: Scene, name: str) -> URIRef:
    kit = scene.service.kit
    return URIRef(kit.view.get_uri(kit.view.get_class(name), expand=True))


async def describe(issue: Issue) -> tuple[str, str | None, str]:
    """``(type, theme, label)`` of the aggregate as the route reads it."""
    body = (await issue.read()).json()
    return body.get("type", ""), body.get("theme"), body.get("label", "")


# -- T1: a read (spec: a subclass read through its parent's path) --


async def test_a_subclass_is_read_through_its_parents_path_as_itself(issue: Issue) -> None:
    response = await issue.read()
    assert response.status_code == 200, response.text
    body = response.json()
    assert body.get("type") == "SpecialIssue", "the body is the subclass's"
    assert body.get("theme") == "snow", "it holds the subclass's own slot"


@pytest.mark.parametrize("media_type", [JSON_LD, TURTLE], ids=["json-ld", "turtle"])
async def test_a_subclass_read_in_rdf_carries_its_type_and_theme(
    issue: Issue, media_type: str
) -> None:
    response = await issue.read(Accept=media_type)
    assert response.status_code == 200, response.text
    graph = Graph().parse(
        data=response.text, format="json-ld" if media_type == JSON_LD else "turtle"
    )
    assert (URIRef(issue.iri), RDF.type, class_iri(issue.scene, "SpecialIssue")) in graph, (
        "the root is typed as the subclass"
    )
    assert Literal("snow") in set(graph.objects(URIRef(issue.iri))), "and carries its theme"


async def test_json_ld_and_turtle_carry_the_same_triples(issue: Issue) -> None:
    ld = await issue.read(Accept=JSON_LD)
    ttl = await issue.read(Accept=TURTLE)
    assert_isomorphic(
        Graph().parse(data=ld.text, format="json-ld"), Graph().parse(data=ttl.text, format="turtle")
    )


# -- T2: the listing (spec: the parent's listing) --


async def test_the_listing_of_the_parent_lists_the_subclass_as_itself(
    issue: Issue, plain: Issue
) -> None:
    listing = (
        await issue.scene.http.get(
            f"{issue.scene.tenant}/magazines", headers=issue.scene.headers("ada")
        )
    ).json()
    types = {item["id"]: item.get("type") for item in listing["items"]}
    assert types.get(issue.iri) == "SpecialIssue", "the subclass is listed as itself"
    assert types.get(plain.iri) == "Magazine", "the plain magazine as before"
    assert listing["total"] == 2, "the total counts both"


async def test_a_filter_on_a_shared_slot_finds_the_subclass(issue: Issue) -> None:
    found = await issue.scene.http.get(
        f"{issue.scene.tenant}/magazines?label=Winter", headers=issue.scene.headers("ada")
    )
    assert [item["id"] for item in found.json()["items"]] == [issue.iri], "the label finds it"


async def test_the_listing_of_the_books_is_unchanged(issue: Issue) -> None:
    scene = issue.scene
    listing = (await scene.http.get(f"{scene.tenant}/books", headers=scene.headers("ada"))).json()
    assert [item["id"] for item in listing["items"]] == [scene.book_iri], "only the scene's book"
    assert listing["total"] == 1, "and one in the total"


# -- T3: a collection's member (spec: a member of a collection) --


async def test_a_shelf_naming_the_subclass_lists_it_as_itself(issue: Issue) -> None:
    scene = issue.scene
    shelf = nesting_shelf("Issues", [issue.iri], member_class="Magazine", nests=False)
    made = await scene.http.post(
        f"{scene.tenant}/shelves", json=body_of(shelf), headers=scene.headers("ada")
    )
    assert made.status_code == 201, made.text
    members = await scene.http.get(
        f"{made.headers['location']}/members", headers=scene.headers("ada")
    )
    assert members.status_code == 200, members.text
    page = MemberPage.model_validate(members.json())
    assert [(item["id"], item.get("type")) for item in page.items] == [
        (issue.iri, "SpecialIssue")
    ], "the subclass is a member, as itself"


# -- T6: a create (spec: a subclass created through its parent's path) --


@pytest.mark.parametrize(
    ("media_type", "type_", "status", "kind"),
    [
        pytest.param("json", "SpecialIssue", 201, "SpecialIssue", id="json-subclass"),
        pytest.param("json-ld", "SpecialIssue", 201, "SpecialIssue", id="json-ld-subclass"),
        pytest.param("json", None, 201, "Magazine", id="no-type-is-the-route-class"),
        pytest.param("json", "Book", 422, None, id="an-unrelated-class"),
    ],
)
async def test_a_create_through_the_magazines_path(
    scene: Scene, media_type: str, type_: str | None, status: int, kind: str | None
) -> None:
    body: dict[str, Any] = {**LABELLED, **({"type": type_} if type_ else {})}
    if type_ == "SpecialIssue":
        body["theme"] = "rain"
    if media_type == "json-ld":
        sent = {
            "content": json.dumps({"@context": scene.service.kit.documents.context, **body}),
            "headers": scene.headers("ada", **{"Content-Type": JSON_LD}),
        }
    else:
        sent = {"json": body, "headers": scene.headers("ada")}
    response = await scene.http.post(f"{scene.tenant}/magazines", **sent)
    assert response.status_code == status, response.text
    if kind is None:
        assert_problem(response, 422, "invalid-body")
        return
    assert response.json().get("type") == kind, "the answer is rendered as the class stored"
    read = await scene.http.get(response.headers["location"], headers=scene.headers("ada"))
    assert read.json().get("type") == kind, "and it reads back as that class at its Location"


async def test_a_batch_creates_a_subclass_through_the_magazines_path(scene: Scene) -> None:
    operation = {
        "method": "POST",
        "rp_path": "magazines",
        "body": {**LABELLED, "type": "SpecialIssue", "theme": "rain"},
    }
    response = await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        json={"operations": [operation]},
        headers=scene.headers("ada"),
    )
    assert response.status_code == 200, response.text
    result = response.json()["results"][0]
    assert result["status"] == 201, "the operation created it"
    read = await scene.http.get(
        f"{scene.tenant}/magazines/{result['id']}", headers=scene.headers("ada")
    )
    assert read.json().get("type") == "SpecialIssue", "and it reads as the subclass"


# -- T7: a replace (spec: a replace keeps the class of the aggregate it replaces) --


@pytest.mark.parametrize(
    ("extra", "status", "kept_theme", "kept_label"),
    [
        pytest.param({}, 200, None, "Spring", id="r1-no-type"),
        pytest.param({"theme": "rain"}, 200, "rain", "Spring", id="r2-theme-no-type"),
        pytest.param(
            {"type": "SpecialIssue", "theme": "rain"}, 200, "rain", "Spring", id="r3-own-type"
        ),
        pytest.param({"type": "Magazine"}, 422, "snow", "Winter", id="r4-type-of-the-parent"),
    ],
)
async def test_a_replace_keeps_the_class_of_the_subclass(
    issue: Issue, extra: dict[str, Any], status: int, kept_theme: str | None, kept_label: str
) -> None:
    response = await issue.put({**LABELLED, **extra})
    assert response.status_code == status, response.text
    if status == 422:
        assert_problem(response, 422, "invalid-body")
    assert await describe(issue) == ("SpecialIssue", kept_theme, kept_label), (
        "the aggregate is still a special issue, as the replace left it"
    )


@pytest.mark.parametrize("extra", [{}, {"type": "Magazine"}], ids=["r5-no-type", "r6-own-type"])
async def test_a_replace_of_a_plain_magazine_is_as_before(
    plain: Issue, extra: dict[str, Any]
) -> None:
    response = await plain.put({**LABELLED, **extra})
    assert response.status_code == 200, response.text
    assert (await describe(plain))[0] == "Magazine", "it is still a magazine"


async def test_a_replace_of_a_plain_magazine_refuses_a_type_naming_another_class_of_the_family(
    plain: Issue,
) -> None:
    body = {
        "@context": plain.scene.service.kit.documents.context,
        "id": plain.iri,
        **LABELLED,
        "type": ["Magazine", "SpecialIssue"],
    }
    headers = plain.scene.headers(
        "ada", **{"If-Match": f'"{plain.version}"', "Content-Type": JSON_LD}
    )
    response = await plain.scene.http.put(plain.url, content=json.dumps(body), headers=headers)
    assert_problem(response, 422, "invalid-body")
    assert (await describe(plain))[0] == "Magazine", "the magazine was not re-typed"


@pytest.mark.parametrize(
    ("extra", "status"),
    [
        pytest.param({}, 200, id="r1-no-type"),
        pytest.param({"type": "Magazine"}, 422, id="r4-type-of-the-parent"),
    ],
)
async def test_a_batch_replace_keeps_the_class_of_the_subclass(
    issue: Issue, extra: dict[str, Any], status: int
) -> None:
    response = await issue.batch(issue.operation({**LABELLED, **extra}))
    assert response.status_code == status, response.text
    assert (await describe(issue))[0] == "SpecialIssue", "the aggregate is still a special issue"


# -- T8: the class a replace reads its body as (design D-5) --


class CountingTenancy:
    """The real tenancy, counting the sessions it opens."""

    def __init__(self, tenancy: Any) -> None:
        self._tenancy = tenancy
        self.opened = 0

    def tenant_session(self, *args: Any, **kwargs: Any) -> Any:
        self.opened += 1
        return self._tenancy.tenant_session(*args, **kwargs)


@pytest.mark.parametrize(
    ("route", "opened", "read_as"),
    [("books", 0, "Book"), ("magazines", 1, "SpecialIssue")],
    ids=["no-descendant-no-session", "descendant-reads-the-stored-class"],
)
async def test_the_class_a_replace_is_read_as_opens_a_session_only_for_a_family(
    issue: Issue, route: str, opened: int, read_as: str
) -> None:
    kit = issue.scene.service.kit
    tenancy = CountingTenancy(kit.tenancy)
    aggregates = Aggregates(kit.documents, tenancy, kit.iris)  # type: ignore[arg-type]
    cls = kit.documents.aggregates[route]
    kind = await aggregates._replace_class(
        issue.scene.tenant_iri, Principal(id="ada"), cls, issue.iri, None
    )
    assert tenancy.opened == opened, "sessions opened"
    assert kind.name == read_as, "the class the body is read as"
