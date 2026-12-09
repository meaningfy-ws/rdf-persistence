"""A route serves a subclass with no path of its own as itself (spec: rp-service-api, replace-keeps-its-class).

The toy's ``SpecialIssue`` extends ``Magazine`` and has no ``rp_path``, so the magazines' route is its route.
The fixture stores one directly, as the store would hold it, and each test goes through the HTTP routes:
reads, the listing, a shelf's members, creates (T6) and replaces (T7).
"""

import json
from typing import Any

import pytest
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.core.domain.media import JSON_LD, TURTLE
from rdf_persistence.testkit import assert_isomorphic
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, assert_problem, body_of, nesting_shelf
from tests.unit.api.subclass_issue import Issue, batch_graph_reads, store, stored_graph_reads

pytestmark = pytest.mark.spec(
    "rp-service-api", "A replace keeps the class of the aggregate it replaces"
)

LABELLED = {"label": "Spring", "description": "Described."}
STORED = {"label": "Winter", "description": "Described.", "theme": "snow"}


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


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a subclass read through its parent's path",
)
async def test_a_subclass_is_read_through_its_parents_path_as_itself(issue: Issue) -> None:
    response = await issue.read()
    assert response.status_code == 200, response.text
    body = response.json()
    assert body.get("type") == "SpecialIssue", "the body is the subclass's"
    assert body.get("theme") == "snow", "it holds the subclass's own slot"


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a subclass read through its parent's path",
)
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


@pytest.mark.spec("rp-service-api", "A route serves its class's subclasses as themselves")
async def test_json_ld_and_turtle_carry_the_same_triples(issue: Issue) -> None:
    ld = await issue.read(Accept=JSON_LD)
    ttl = await issue.read(Accept=TURTLE)
    assert_isomorphic(
        Graph().parse(data=ld.text, format="json-ld"), Graph().parse(data=ttl.text, format="turtle")
    )


# -- T2: the listing (spec: the parent's listing) --


@pytest.mark.spec(
    "rp-service-api", "A route serves its class's subclasses as themselves", "the parent's listing"
)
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


@pytest.mark.spec("rp-service-api", "A route serves its class's subclasses as themselves")
async def test_a_filter_on_a_shared_slot_finds_the_subclass(issue: Issue) -> None:
    found = await issue.scene.http.get(
        f"{issue.scene.tenant}/magazines?label=Winter", headers=issue.scene.headers("ada")
    )
    assert [item["id"] for item in found.json()["items"]] == [issue.iri], "the label finds it"


@pytest.mark.spec("rp-service-api", "A route serves its class's subclasses as themselves")
async def test_the_listing_of_the_books_is_unchanged(issue: Issue) -> None:
    scene = issue.scene
    listing = (await scene.http.get(f"{scene.tenant}/books", headers=scene.headers("ada"))).json()
    assert [item["id"] for item in listing["items"]] == [scene.book_iri], "only the scene's book"
    assert listing["total"] == 1, "and one in the total"


# -- T3: a collection's member (spec: a member of a collection) --


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a member of a collection",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a subclass created through its parent's path",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a subclass created through its parent's path",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A replace keeps the class of the aggregate it replaces",
    "a subclass replaced without type stays the subclass",
)
@pytest.mark.spec(
    "rp-service-api",
    "A replace keeps the class of the aggregate it replaces",
    "a type naming another class of the family",
)
@pytest.mark.spec(
    "rp-service-api",
    "A replace keeps the class of the aggregate it replaces",
    "the subclass's own slot without type",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "A replace keeps the class of the aggregate it replaces",
    "a type naming another class of the family",
)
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


@pytest.mark.spec(
    "rp-service-api", "A replace keeps the class of the aggregate it replaces", "in a batch"
)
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
    if status == 200:
        assert response.status_code == 200, response.text
        assert response.json()["results"][0]["status"] == 200, "the operation replaced it"
    else:
        assert_problem(response, status, "invalid-body")
        assert response.headers["operation-index"] == "0", "the refusal names the operation"
    assert (await describe(issue))[0] == "SpecialIssue", "the aggregate is still a special issue"


async def test_a_replace_of_an_unknown_magazine_is_not_found_whatever_its_body(
    plain: Issue,
) -> None:
    scene = plain.scene
    kit = scene.service.kit
    unknown = str(kit.iris.mint_aggregate(scene.tenant_iri, "magazine", "magazines"))
    missing = Issue(scene, unknown, plain.version)
    response = await missing.put({"label": 1, "theme": []})  # a body no magazine accepts
    assert_problem(response, 404, "not-found")


# -- T8: the class a replace reads its body as (design D-5) --


@pytest.mark.parametrize(
    ("route", "reads"),
    # one read before the update and one to answer, for a family too (robustness-at-run-time TC-2.1a)
    [("books", 2), ("magazines", 2)],
    ids=["no-descendant-no-class-read", "descendant-reads-the-stored-class"],
)
async def test_a_replace_opens_a_class_read_session_only_for_a_family(
    plain: Issue, route: str, reads: int
) -> None:
    """The replace's own read of the stored graph, and for a family the read of the stored class besides."""
    scene = plain.scene
    iri = scene.book_iri if route == "books" else plain.iri
    before = stored_graph_reads(scene, iri)
    if route == "books":
        response = await scene.http.put(
            scene.book,
            json=DUNE_BODY,
            headers=scene.headers("ada", **{"If-Match": scene.book_etag}),
        )
    else:
        response = await plain.put(LABELLED)
    assert response.status_code == 200, response.text
    assert stored_graph_reads(scene, iri) - before == reads, "reads of the stored graph"


@pytest.mark.spec("rp-service-api", confidence="medium")
@pytest.mark.parametrize("size", [1, 10], ids=["one", "ten"])
@pytest.mark.parametrize(
    ("route", "per_replace"),
    [("magazines", 2), ("books", 1)],  # a family reads the stored graph twice, a lone class once
    ids=["family", "no-descendant"],
)
async def test_a_batch_of_replaces_reads_the_stored_graphs_per_replace(
    scene: Scene, route: str, per_replace: int, size: int
) -> None:
    """Guard of today's cost (batch-class-reads PD-1, TC-1): the reads of the stored graphs of N replaces."""
    operations: list[dict[str, Any]] = []
    iris: list[str] = []
    for index in range(size):
        if route == "magazines":
            issue = await store(scene, "Magazine", {"label": f"M{index}", "description": "d"})
            iri, version = issue.iri, issue.version
            body = {**LABELLED}
        else:
            made = await scene.http.post(
                f"{scene.tenant}/books", json=DUNE_BODY, headers=scene.headers("ada")
            )
            assert made.status_code == 201, made.text
            iri, version = made.json()["id"], made.headers["etag"].strip('"')
            body = {**DUNE_BODY}
        iris.append(iri)
        operations.append(
            {
                "method": "PUT",
                "rp_path": route,
                "id": iri.rsplit("/", 1)[1],
                "if_match": f'"{version}"',
                "body": {**body, "id": iri},
            }
        )
    before = batch_graph_reads(scene, iris)
    response = await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        json={"operations": operations},
        headers=scene.headers("ada"),
    )
    assert response.status_code == 200, response.text
    assert batch_graph_reads(scene, iris) - before == per_replace * size, (
        "reads of the stored graphs"
    )


# -- T10: filters and sort on the family's slots (spec: a filter, absent and a sort on the subclass's own slot) --


async def ids_of(scene: Scene, query: str) -> list[str]:
    response = await scene.http.get(
        f"{scene.tenant}/magazines?{query}", headers=scene.headers("ada")
    )
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a filter on the subclass's own slot",
)
@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "absent on the subclass's own slot",
)
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("theme=snow", ["issue"]),
        ("theme~=SNO", ["issue"]),
        ("theme=rain", []),
        ("absent=theme", ["plain"]),
    ],
    ids=["equal", "contains", "equal-no-match", "absent"],
)
async def test_a_filter_on_the_subclass_slot_matches_only_what_has_it(
    issue: Issue, plain: Issue, query: str, expected: list[str]
) -> None:
    found = await ids_of(issue.scene, query)
    by_name = {"issue": issue.iri, "plain": plain.iri}
    assert found == [by_name[name] for name in expected], f"?{query}"


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a sort on the subclass's own slot",
)
async def test_a_sort_on_the_subclass_slot_puts_what_lacks_it_first(
    issue: Issue, plain: Issue
) -> None:
    assert await ids_of(issue.scene, "sort=theme") == [plain.iri, issue.iri], "ascending"
    assert await ids_of(issue.scene, "sort=-theme") == [issue.iri, plain.iri], "descending"
