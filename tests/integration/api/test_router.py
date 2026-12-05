"""Scenarios 'a new class in the model' and 'a stale replace' (rp-service-api), against Fuseki."""

import asyncio
import importlib
import json
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest
from rdflib import Graph, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    InUseProblem,
    MemberPage,
    ReferrerPage,
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
)
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from rdf_persistence_generation.cli import main as generate
from tests.integration.api.conftest import make_book, make_tenant
from tests.scene import Scene, everyone_has_a_role
from tests.toy import TOY_SCHEMA, graph_of
from tests.toy_service import (
    DUNE_BODY,
    TENANT_BODY,
    ToyService,
    assert_problem,
    body_of,
    drop_databases,
    dune_book,
    nesting_shelf,
    principal_of,
    unique_prefix,
)
from tests.unit.api.cascade_shelves import SHELF_BODY, Shelves
from tests.unit.api.write_transformer_scene import ISBN, NO_LABEL, label_from_author

pytestmark = pytest.mark.spec("rp-aggregate-store", "Stale writes are refused", "two editors")

LIBRARY = TOY_SCHEMA.parent
PACKAGE = "newsletterlib"
NEWSLETTERS = """
id: https://example.org/ns/library/newsletters
name: newsletters
title: Newsletters module
description: Newsletters the library holds; the newsletter is an aggregate root.
prefixes:
  lib: https://example.org/ns/library#
  linkml: https://w3id.org/linkml/
  rp: https://meaningfy.ws/ns/rdf-persistence#
default_prefix: lib
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
annotations:
  module_kind: domain

classes:
  Newsletter:
    title: Newsletter
    description: A newsletter of the library; an aggregate root.
    class_uri: lib:Newsletter
    mixins: [AggregateRoot, Described, Tracked]
    slots: [issues]
    annotations:
      rp_path: newsletters
      database: tenant

slots:
  issues:
    title: Issues
    description: How many issues of the newsletter the library holds.
    slot_uri: lib:issues
    range: integer
"""
PYPROJECT = f"""
[tool.rp-generate]
schema = "library.yaml"
package = "{PACKAGE}.domain.generated"
python = "domain/generated"
migrations = "migrations"
"""


def with_a_newsletter(root: Path) -> tuple[Path, ModuleType]:
    """A copy of the toy library under ``root`` whose schema also has the aggregate root ``Newsletter``, generated."""
    project = root / PACKAGE
    shutil.copytree(
        LIBRARY,
        project,
        ignore=shutil.ignore_patterns(
            "generated", "web", "golden", "__pycache__", "pyproject.toml"
        ),
    )
    (project / "__init__.py").write_text("")
    (project / "newsletters.yaml").write_text(NEWSLETTERS)
    schema = (
        (project / "library.yaml")
        .read_text()
        .replace("  - scans\n", "  - scans\n  - newsletters\n")
    )
    (project / "library.yaml").write_text(schema)
    (project / "pyproject.toml").write_text(PYPROJECT)
    assert generate(["--project", str(project / "pyproject.toml")]) == 0, "rp-generate failed"
    sys.path.insert(0, str(root))
    importlib.invalidate_caches()
    return project / "library.yaml", importlib.import_module(f"{PACKAGE}.domain.generated")


@pytest.fixture
def extended_model(tmp_path: Path):
    """The extended schema and its generated package; the import is undone afterwards."""
    schema, package = with_a_newsletter(tmp_path)
    yield schema, package
    sys.path.remove(str(tmp_path))
    for name in [n for n in sys.modules if n == PACKAGE or n.startswith(f"{PACKAGE}.")]:
        del sys.modules[name]


@pytest.mark.spec(
    "rp-service-api", "One generic router serves every aggregate type", "a new class in the model"
)
async def test_a_new_class_in_the_model_is_served_after_a_restart_with_no_code_added(
    store, extended_model, toolkit
) -> None:
    schema, package = extended_model
    newsletter = {"label": "Fiction", "description": "Novels.", "issues": 120}
    before = ToyService(store, prefix=unique_prefix(), toolkit=toolkit)
    async with before.app.router.lifespan_context(before.app), before.client() as http:
        tenant = (
            await http.post("/libraries", json=TENANT_BODY, headers=before.bearer("ada"))
        ).headers["location"]
        missing = await http.post(
            f"{tenant}/newsletters", json=newsletter, headers=before.bearer("ada")
        )
    await drop_databases(store, before.settings.prefix)
    assert missing.status_code == 404, "the model has no Newsletter yet, so there is no route"

    after = ToyService(
        store, schema=schema, package=package, prefix=unique_prefix(), toolkit=toolkit
    )
    try:
        async with after.app.router.lifespan_context(after.app), after.client() as http:
            tenant = (
                await http.post("/libraries", json=TENANT_BODY, headers=after.bearer("ada"))
            ).headers["location"]
            created = await http.post(
                f"{tenant}/newsletters", json=newsletter, headers=after.bearer("ada")
            )
            read = await http.get(created.headers["location"], headers=after.bearer("ada"))
    finally:
        await drop_databases(store, after.settings.prefix)
    assert created.status_code == 201, created.text
    assert "/newsletters/" in created.json()["id"], "the IRI is minted below the new path"
    assert (read.status_code, read.json()["issues"]) == (200, 120), "and the newsletter is served"


@pytest.mark.spec("rp-service-api", "Writes are versioned", "a stale replace")
@pytest.mark.spec(
    "rp-catalogue",
    "One aggregate read by IRI is answered by the store",
    "a read right after a replace",
    confidence="medium",
)
async def test_a_stale_replace_is_a_409_problem_and_the_book_is_unchanged(toy, client) -> None:
    created = await make_book(toy, client)
    book, first = created.headers["location"], created.headers["etag"]
    headers = {**toy.bearer("ada"), "If-Match": first}
    won = await client.put(book, json={**DUNE_BODY, "label": "First"}, headers=headers)
    lost = await client.put(book, json={**DUNE_BODY, "label": "Second"}, headers=headers)
    assert won.status_code == 200, won.text
    problem = assert_problem(lost, 409, "conflict")
    assert lost.headers["content-type"] == "application/problem+json", "a problem response"
    assert problem.title == "Version conflict", "the fixed title"
    reread = await client.get(book, headers=toy.bearer("ada"))
    assert reread.json()["label"] == "First", "the book is unchanged by the stale replace"
    assert reread.headers["etag"] == won.headers["etag"], "and so is its version"


@pytest.mark.spec(
    "rp-aggregate-store",
    "Unique keys hold across the aggregates of a tenant",
    "the same key in two tenants",
)
async def test_one_isbn_is_free_in_each_tenant_and_taken_within_one(toy, client) -> None:  # IT-03
    body = {**DUNE_BODY, "isbn": "1"}
    first = await make_tenant(toy, client)
    second = await make_tenant(toy, client, "ben")
    answers = [
        await client.post(f"{first}/books", json=body, headers=toy.bearer("ada")),
        await client.post(f"{second}/books", json=body, headers=toy.bearer("ben")),
        await client.post(f"{first}/books", json=body, headers=toy.bearer("ada")),
    ]
    assert [a.status_code for a in answers] == [201, 201, 409], "taken only within its own tenant"
    assert answers[2].json()["type"].endswith("problems/key-conflict"), "its own problem type"


REVIEW = "https://example.org/ns/library/workflows/review/"
ANSWERED_DRAFT = "review:draft"  # the toy declares the `review` prefix: a read answers compact


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    "a plain write cannot skip review",
)
async def test_a_put_cannot_change_the_state_of_a_book_and_keeps_it_when_omitted(
    toy, client
) -> None:  # IT-09, TC-78
    created = await make_book(toy, client)
    book, etag = created.headers["location"], created.headers["etag"]
    assert created.json()["workflow_status"] == ANSWERED_DRAFT, "a new book is in draft"
    refused = await client.put(
        book,
        json={**DUNE_BODY, "workflow_status": f"{REVIEW}accepted"},
        headers={**toy.bearer("ada"), "If-Match": etag},
    )
    assert_problem(refused, 403, "forbidden")
    reread = await client.get(book, headers=toy.bearer("ada"))
    assert reread.json()["workflow_status"] == ANSWERED_DRAFT, "the book is still in draft"
    assert reread.headers["etag"] == etag, "and its version is unchanged"
    kept = await client.put(
        book,
        json={**DUNE_BODY, "label": "Dune Messiah"},
        headers={**toy.bearer("ada"), "If-Match": etag},
    )
    assert (kept.status_code, kept.json()["workflow_status"]) == (200, ANSWERED_DRAFT), kept.text


async def test_two_replaces_in_flight_leave_exactly_one_winner(toy, client) -> None:
    created = await make_book(toy, client)
    book, etag = created.headers["location"], created.headers["etag"]
    headers = {**toy.bearer("ada"), "If-Match": etag}
    answers = await asyncio.gather(
        *(
            client.put(book, json={**DUNE_BODY, "label": f"Edit {n}"}, headers=headers)
            for n in range(2)
        )
    )
    assert sorted(a.status_code for a in answers) == [200, 409], (
        "one wins, the other is told to re-read"
    )
    (lost,) = (a for a in answers if a.status_code == 409)
    assert_problem(lost, 409, "conflict")


@pytest.mark.spec(
    "rp-service-api", "The router serves a collection's members", "paging after the walk"
)
async def test_a_deep_read_pages_after_the_walk_and_hides_what_the_reader_may_not_read(
    toy, client
) -> None:  # PD-3, PD-6
    scene = await Scene.set_up(toy, client)
    headers = scene.headers("ada")

    async def post(path: str, body: dict) -> str:
        made = await client.post(f"{scene.tenant}/{path}", json=body, headers=headers)
        assert made.status_code == 201, made.text
        return str(made.json()["id"])

    iris = {
        name: await post("books", body_of(dune_book(name)))
        for name in ("b1", "b2", "b3", "b4", "b5")
    }
    leaf = await post("shelves", body_of(nesting_shelf(has_part=[iris["b4"], iris["b5"]])))
    mid = await post("shelves", body_of(nesting_shelf(has_part=[iris["b2"], iris["b3"], leaf])))
    root = await post("shelves", body_of(nesting_shelf(has_part=[iris["b1"], mid])))
    await everyone_has_a_role(
        scene,
        Prohibition(assignee=principal_of("rita"), target=graph_of(iris["b3"]), action=Action.READ),
    )

    response = await client.get(
        f"{scene.tenant}/shelves/{root.rsplit('/', 1)[1]}/members?deep=true&limit=2&offset=2",
        headers=scene.headers("rita"),
    )

    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    readable = sorted(iris[name] for name in ("b1", "b2", "b4", "b5"))
    assert [item["id"] for item in page.items] == readable[2:], "the second page of the readable"
    assert (page.total, page.hidden_count) == (4, 1), "the counts of the whole walk"
    assert iris["b3"] not in response.text, "the hidden book's IRI is nowhere in the answer"


@pytest.mark.spec(
    "rp-service-api", "The router serves an aggregate's referrers", "a hidden referrer"
)
async def test_referrers_hide_what_the_reader_may_not_read_and_count_it(
    toy, client
) -> None:  # PD-6
    scene = await Scene.set_up(toy, client)
    headers = scene.headers("ada")
    author = await client.post(
        f"{scene.tenant}/authors",
        json={"label": "Herbert", "description": "An author."},
        headers=headers,
    )
    assert author.status_code == 201, author.text
    iris = {"a1": str(author.json()["id"])}
    for name in ("b1", "b2", "b3"):
        body = {**DUNE_BODY, "label": name, "written_by": iris["a1"]}
        made = await client.post(f"{scene.tenant}/books", json=body, headers=headers)
        assert made.status_code == 201, made.text
        iris[name] = str(made.json()["id"])
    await everyone_has_a_role(
        scene,
        Prohibition(assignee=principal_of("rita"), target=graph_of(iris["b2"]), action=Action.READ),
    )

    response = await client.get(
        f"{scene.tenant}/authors/{iris['a1'].rsplit('/', 1)[1]}/referrers",
        headers=scene.headers("rita"),
    )

    assert response.status_code == 200, response.text
    page = ReferrerPage.model_validate(response.json())
    assert sorted(item.referrer for item in page.referrers) == sorted((iris["b1"], iris["b3"])), (
        "the readable books"
    )
    assert (page.total, page.hidden_count) == (2, 1), "the hidden book is counted"
    assert iris["b2"] not in response.text, "the hidden book's IRI is nowhere in the answer"


@pytest.mark.spec(
    "rp-service-api",
    "A collection is deleted with its members on request",
    "a member in use refuses the whole cascade",
)
async def test_a_cascade_refused_in_use_leaves_the_shelf_the_author_and_the_book_as_they_were(
    toy, client
) -> None:  # PD-7, D-6
    scene = await Scene.set_up(toy, client)
    headers = scene.headers("ada")

    async def post(path: str, body: dict) -> str:
        made = await client.post(f"{scene.tenant}/{path}", json=body, headers=headers)
        assert made.status_code == 201, made.text
        return str(made.json()["id"])

    async def stored(*iris: str) -> dict[str, Graph]:
        async with scene.service.kit.session(scene.tenant_iri, principal_of("ada")) as session:
            return {
                head.head_iri: (await session.get_graph(head.head_iri))[0]
                for head in await session.heads(list(iris))
            }

    a1 = await post("authors", {"label": "Herbert", "description": "An author."})
    s2 = await post(
        "shelves",
        {"label": "Shelf", "description": "A shelf.", "member_class": "Author", "has_part": [a1]},
    )
    b9 = await post("books", {**DUNE_BODY, "written_by": a1})
    before = await stored(s2, a1, b9)
    shelf_url = f"{scene.tenant}/shelves/{s2.rsplit('/', 1)[1]}"
    version = (await client.get(shelf_url, headers=headers)).headers["etag"]

    answer = await client.delete(
        f"{shelf_url}?cascade=members", headers={**headers, "If-Match": version}
    )

    assert answer.status_code == 409, answer.text
    problem = InUseProblem.model_validate(answer.json())
    assert problem.type.endswith("problems/in-use"), f"the problem type: {problem.type}"
    assert [r.referrer for r in problem.referrers or []] == [b9], "the outside book is named"
    after = await stored(s2, a1, b9)
    assert after.keys() == before.keys() == {s2, a1, b9}, "the three aggregates are still stored"
    assert all(isomorphic(before[iri], after[iri]) for iri in before), "none of them changed"


async def moves(scene: Scene, shelves: Shelves, a: str, b: str, b1: str, a_version: str):
    """The move of ``b1`` from shelf ``a`` to shelf ``b``, as one batch (design.md, *Batch*)."""

    def put(iri: str, version: str, *members: str) -> WriteOperation:
        return WriteOperation(
            method=WriteMethod.PUT,
            rp_path="shelves",
            id=iri.rsplit("/", 1)[1],
            if_match=version,
            body={**SHELF_BODY, "has_part": list(members)},
        )

    batch = WriteBatch(
        operations=[put(b, await shelves.version(b), b1), put(a, a_version)],
    )
    return await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        content=batch.model_dump_json(exclude_none=True),
        headers=scene.headers("ada", **{"Content-Type": "application/json"}),
    )


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "a book moves between two shelves",
)
async def test_a_book_moves_between_two_shelves_in_one_transaction(toy, client) -> None:  # PD-11
    scene = await Scene.set_up(toy, client)
    shelves = Shelves(scene)
    b1 = await shelves.book()
    a, b = await shelves.shelf(b1), await shelves.shelf()

    answer = await moves(scene, shelves, a, b, b1, await shelves.version(a))

    assert answer.status_code == 200, answer.text
    results = WriteBatchResult.model_validate(answer.json()).results
    assert [r.status for r in results] == [200, 200], "both changes are stored"
    held = {
        iri: (await client.get(shelves.url(iri), headers=scene.headers("ada"))).json()
        for iri in (a, b)
    }
    assert held[b].get("has_part") == [b1], "b names the book"
    assert not held[a].get("has_part"), "a names none"


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "one stale version refuses all",
)
async def test_a_stale_second_operation_leaves_both_shelves_as_they_were(
    toy, client
) -> None:  # PD-11, PD-13
    scene = await Scene.set_up(toy, client)
    shelves = Shelves(scene)
    b1 = await shelves.book()
    a, b = await shelves.shelf(b1), await shelves.shelf()
    stale = await shelves.version(a)
    renamed = await client.put(
        shelves.url(a),
        json={**SHELF_BODY, "label": "Renamed", "has_part": [b1]},
        headers=scene.headers("ada", **{"If-Match": stale}),
    )
    assert renamed.status_code == 200, renamed.text  # a moved on; `stale` is its old version
    before = await shelves.stored(a, b)

    answer = await moves(scene, shelves, a, b, b1, stale)

    assert_problem(answer, 409, "conflict")
    assert answer.headers.get("operation-index") == "1", "the stale operation is the second"
    after = await shelves.stored(a, b)
    assert after.keys() == before.keys() == {a, b}, "both shelves are still stored"
    assert all(isomorphic(before[iri], after[iri]) for iri in before), "neither changed"


UNLIKE = {"prefLabel", "isbn"}  # the derived label and the key: what differs between the two books
STAMPS = {"created", "modified", "contributor"} | UNLIKE


def shape_of(graph: Graph, iri: str) -> Graph:
    """``graph`` up to the IRI minted for its aggregate, its head's record, the write's stamps and ``UNLIKE``."""
    anchor = URIRef("urn:minted")
    shaped = Graph()
    for s, p, o in graph:
        if s == URIRef(f"{iri}/graph") or str(p).rsplit("/", 1)[-1].rsplit("#", 1)[-1] in STAMPS:
            continue
        shaped.add((anchor if s == URIRef(iri) else s, p, anchor if o == URIRef(iri) else o))
    return shaped


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD body is derived as its JSON",
)
async def test_a_book_without_a_label_is_derived_and_stored_alike_as_json_and_as_json_ld(
    store, toolkit
) -> None:  # PD-7, DEC-7, RISK-9
    toy = ToyService(
        store,
        prefix=unique_prefix(),
        toolkit=toolkit,
        write_transformers={"Book": [label_from_author]},
    )
    try:
        async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
            scene = await Scene.set_up(toy, http)
            author = await http.post(
                f"{scene.tenant}/authors",
                json={"label": "Frank Herbert", "description": "An author."},
                headers=scene.headers("ada"),
            )
            plain = {  # no parts: a JSON-LD part must name its type, and its IRI is minted
                **{k: v for k, v in NO_LABEL.items() if k != "chapters"},
                "isbn": ISBN,
                "written_by": author.json()["id"],
            }
            as_json = await http.post(
                f"{scene.tenant}/books", json=plain, headers=scene.headers("ada")
            )
            as_ld = await http.post(
                f"{scene.tenant}/books",
                content=json.dumps(
                    {
                        **plain,
                        "@context": scene.service.kit.documents.context,
                        "type": "Book",
                        "isbn": "0441013598",
                    }
                ),
                headers=scene.headers("ada", **{"Content-Type": JSON_LD}),
            )
            assert (as_json.status_code, as_ld.status_code) == (201, 201), as_json.text + as_ld.text
            iris = [as_json.json()["id"], as_ld.json()["id"]]
            async with scene.service.kit.session(scene.tenant_iri, principal_of("ada")) as session:
                stored = {
                    head.head_iri: (await session.get_graph(head.head_iri))[0]
                    for head in await session.heads(iris)
                }
    finally:
        await drop_databases(store, toy.settings.prefix)
    assert [as_json.json()["label"], as_ld.json()["label"]] == [
        f"{ISBN} by Frank Herbert",
        "0441013598 by Frank Herbert",
    ], "each is stored with the label derived from its author"
    assert isomorphic(shape_of(stored[iris[0]], iris[0]), shape_of(stored[iris[1]], iris[1])), (
        "the JSON-LD book is stored as the JSON one is, up to its IRI"
    )
