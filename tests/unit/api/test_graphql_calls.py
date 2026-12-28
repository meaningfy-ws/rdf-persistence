"""GraphQL resolution and limits (gated-sparql-graphql D-8, TC-2.4-1 to -15)."""

import cProfile
import time
import traceback
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any, cast

import pytest
from graphql import ExecutionResult, get_introspection_query
from linkml_runtime.linkml_model.meta import Annotation, ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action, RoleDefinition, RoleLevel
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.api.entrypoints.graphql_calls import execute
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.graphql_scope import RequestScope
from rdf_persistence.api.entrypoints.problem_kinds import kind_of
from rdf_persistence.core.domain.exceptions import BadQuery, Forbidden, NotFound, QueryRefused
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.testkit import FakeStore
from tests.scene import Scene, ban_reading, grant_role, use_roles
from tests.toy import ROLES
from tests.toy_service import ADA, DUNE_BODY, RITA, ToyService, principal_of
from tests.unit.api.cascade_shelves import SHELF_BODY
from tests.unit.api.graphql_writes import library as writable
from tests.unit.api.graphql_writes import post
from tests.unit.api.subclass_issue import store
from tests.unit.api.transition_scene import move

pytestmark = pytest.mark.spec("rp-graphql-surface", "GraphQL bounds what a request costs")

RIGHTS = "An aggregate says what its caller may do"

SERVES = "A GraphQL endpoint serves the schema's aggregates"
ADA_CALLER = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)


@asynccontextmanager
async def library(**limits: int) -> AsyncIterator[Scene]:
    """The scene (one book) on a toy whose GraphQL bounds are ``limits``."""
    settings = GraphqlSettings(enabled=True, **limits)
    toy = ToyService(toolkit=ToolkitSettings(graphql=settings))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def ask(scene: Scene, query: str, variables: Any = None) -> ExecutionResult:
    kit = scene.service.kit
    request = GraphqlRequest(query=query, variables=variables)
    tenant = scene.tenant_iri.rsplit("/", 1)[-1]
    return await execute(kit, build_schema(kit), ADA_CALLER, tenant, request)


def calls(scene: Scene) -> int:
    """How many queries and updates the fake store has been sent."""
    store = scene.service.store
    return len(store.sent("query")) + len(store.sent("update"))


async def made(scene: Scene, path: str, body: Mapping[str, object]) -> str:
    """The IRI of an aggregate ada makes under ``path``."""
    answer = await scene.http.post(f"{scene.tenant}/{path}", json=body, headers=scene.headers(ADA))
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


async def author(scene: Scene, label: str) -> str:
    return await made(scene, "authors", {"label": label, "description": "Writes."})


async def book(scene: Scene, label: str, **slots: object) -> str:
    return await made(scene, "books", {**DUNE_BODY, "label": label, **slots})


def failures(result: ExecutionResult) -> list[tuple[list[str | int], type, str]]:
    """Each error of a resolver: its path, the toolkit error's class and its message."""
    return [
        (list(e.path or []), type(e.original_error), str(e.original_error))
        for e in result.errors or []
    ]


def refused(result: ExecutionResult, said: str) -> None:
    """The request was refused before execution, saying ``said``."""
    messages = [e.message for e in result.errors or []]
    assert result.data is None, f"nothing was answered: {result.data}"
    assert any(said in m for m in messages), messages


def nested(levels: int) -> str:
    """A book query ``levels`` fields deep, ``book`` itself the first."""
    inner = "id"
    for _ in range(levels - 2):
        inner = f"sequel_of {{ {inner} }}"
    return f'{{ book(id: "x") {{ {inner} }} }}'


def introspection(levels: int) -> str:
    """An introspection query ``levels`` fields deep, ``__schema`` the first."""
    inner = "name"
    for step in range(levels - 3):
        inner = f"{'type' if step % 2 == 0 else 'fields'} {{ {inner} }}"
    return f"{{ __schema {{ types {{ {inner} }} }} }}"


def aliases(count: int) -> str:
    """A book query selecting ``count`` aliases of ``id``, ``count + 1`` fields in all."""
    return f'{{ book(id: "x") {{ {" ".join(f"a{n}: id" for n in range(count))} }} }}'


def introspected(count: int) -> str:
    """An introspection query selecting ``count + 2`` fields."""
    return f"{{ __schema {{ types {{ {' '.join(f'a{n}: name' for n in range(count))} }} }} }}"


@pytest.mark.spec("rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates")
async def test_a_class_named_like_a_page_is_read_by_iri(monkeypatch: pytest.MonkeyPatch) -> None:
    cls = ClassDefinition("WebPage")
    kit = SimpleNamespace(
        toolkit=ToolkitSettings(), documents=SimpleNamespace(aggregates={"web-pages": cls})
    )
    scope = RequestScope(cast(ServiceKit, kit), ADA_CALLER, cast(Any, None), cast(Any, None))
    monkeypatch.setattr(scope, "_aggregate", lambda cls, iri: ("one", cls.name, iri))
    monkeypatch.setattr(scope, "_page", lambda cls, **args: ("page", cls.name))
    assert scope.root("webPage", {"id": "x"}) == ("one", "WebPage", "x")
    assert scope.root("webPagePage", {}) == ("page", "WebPage")


@pytest.mark.spec("rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates")
async def test_a_book_by_iri_is_rest_s_json() -> None:  # TC-2.4-1
    async with library() as scene:
        rest = (await scene.http.get(scene.book, headers=scene.headers(ADA))).json()
        result = await ask(
            scene,
            f'{{ book(id: "{scene.book_iri}") {{ id label version chapters {{ number }} }} }}',
        )
        assert result.data == {
            "book": {
                "id": rest["id"],
                "label": rest["label"],
                "version": scene.book_etag.strip('"'),
                "chapters": [{"number": 1}],
            }
        }, result.errors


PARENTS = "A parent class is served with each item's own fields"


@pytest.mark.spec("rp-graphql-surface", PARENTS, "a page of mixed classes")
async def test_a_page_answers_each_item_as_its_own_class() -> None:
    async with library() as scene:
        text = {"label": "one", "description": "An issue."}
        plain = await made(scene, "magazines", text)
        issue = await store(
            scene, "SpecialIssue", {"type": "SpecialIssue", **text, "theme": "Trees"}
        )
        result = await ask(
            scene,
            "query($i: ID!) { magazine(id: $i) { __typename label }"
            " magazinePage { items { __typename id ... on SpecialIssue { theme } } } }",
            {"i": issue.iri},
        )
        assert result.data is not None, result.errors
        assert result.data["magazine"] == {"__typename": "SpecialIssue", "label": "one"}
        assert sorted(result.data["magazinePage"]["items"], key=len) == [
            {"__typename": "Magazine", "id": plain},
            {"__typename": "SpecialIssue", "id": issue.iri, "theme": "Trees"},
        ], result.errors


@pytest.mark.spec("rp-graphql-surface", PARENTS, "owned parts of two classes")
async def test_a_part_answers_as_its_own_class() -> None:
    async with library() as scene:
        formats = [{"type": "PrintFormat", "pages": 3}, {"type": "DigitalFormat", "file_size": 4}]
        notes = [
            {"label": "n", "text": "a"},
            {"type": "MarginNote", "label": "m", "margin_side": "left"},
        ]
        made_book = await book(
            scene, "f", formats=formats, chapters=[{"number": 1, "notes": notes}]
        )
        result = await ask(
            scene,
            f'{{ book(id: "{made_book}") {{'
            " formats { ... on PrintFormat { pages } ... on DigitalFormat { file_size } }"
            " chapters { notes { __typename text ... on MarginNote { margin_side } } } } }",
        )
        assert result.data is not None, result.errors
        found = result.data["book"]
        assert sorted(found["formats"], key=str) == [{"file_size": 4}, {"pages": 3}]
        assert sorted(found["chapters"][0]["notes"], key=len) == [
            {"__typename": "Note", "text": "a"},
            {"__typename": "MarginNote", "text": None, "margin_side": "left"},
        ], result.errors


@pytest.mark.spec("rp-graphql-surface", PARENTS)
async def test_a_reference_to_a_class_served_as_an_interface_is_followed() -> None:
    async with library() as scene:
        shelf = await made(scene, "shelves", {**SHELF_BODY, "label": "Top"})
        placed = await book(scene, "placed", shelf=shelf)
        result = await ask(scene, f'{{ book(id: "{placed}") {{ shelf {{ __typename label }} }} }}')
        assert result.data == {"book": {"shelf": {"__typename": "Shelf", "label": "Top"}}}, (
            result.errors
        )


@pytest.mark.spec("rp-graphql-surface", "The model can state a GraphQL name")
async def test_a_reference_to_a_class_with_a_stated_name_is_followed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        by = await author(scene, "Herbert")
        written = await book(scene, "written", written_by=by)
        named = scene.service.kit.view.get_class("Author")
        stated = Annotation(tag="rp_graphql_name", value="Writer")
        monkeypatch.setitem(named.annotations, "rp_graphql_name", stated)
        result = await ask(
            scene, f'{{ book(id: "{written}") {{ written_by {{ __typename label }} }} }}'
        )
        assert result.data == {
            "book": {"written_by": {"__typename": "Writer", "label": "Herbert"}}
        }, result.errors


@pytest.mark.spec("rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates")
async def test_a_compact_iri_is_read_as_its_full_form() -> None:  # TC-2.4-2
    async with library() as scene:
        result = await ask(scene, '{ book(id: "lib:x") { id } }')
        ((_, _, said),) = failures(result)
        assert "https://example.org/ns/library#x" in said, "the context expands it"


@pytest.mark.spec("rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API")
@pytest.mark.parametrize("given", ["author", "missing", "a b> } junk"])
async def test_an_iri_that_is_no_book_is_not_found(given: str) -> None:  # TC-2.4-3
    async with library() as scene:
        iri = {"author": await author(scene, "Herbert"), "missing": f"{scene.tenant_iri}/x"}
        result = await ask(
            scene, "query($i: ID!) { book(id: $i) { id } }", {"i": iri.get(given, given)}
        )
        assert result.data == {"book": None}, result.errors
        assert [(p, c) for p, c, _ in failures(result)] == [(["book"], NotFound)], result.errors


@pytest.mark.spec("rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API")
async def test_a_hidden_reference_is_null_at_its_path_and_a_shared_one_is_read_once() -> None:
    async with library() as scene:  # TC-2.4-4, -5
        hidden, shown = await author(scene, "Hidden"), await author(scene, "Shown")
        for label, by in (("rdf one", hidden), ("rdf two", shown), ("rdf three", shown)):
            await book(scene, label, written_by=by)
        await ban_reading(scene, hidden)
        store = scene.service.store
        before = len(store.sent("query"))
        result = await ask(
            scene,
            '{ bookPage(where: {label: {contains: ["rdf"]}})'
            " { total items { label written_by { label } } } }",
        )
        assert result.data is not None, result.errors
        page = result.data["bookPage"]
        by_label = {i["label"]: i["written_by"] for i in page["items"]}
        assert by_label == {
            "rdf one": None,
            "rdf two": {"label": "Shown"},
            "rdf three": {"label": "Shown"},
        }, result.errors
        ((path, problem, _),) = failures(result)
        assert (path[0], path[1], path[3], problem) == (
            "bookPage",
            "items",
            "written_by",
            Forbidden,
        ), "the 403 at the reference's path"
        reads = [q for q in store.sent("query")[before:] if str(graph_iri(shown)) in q]
        assert len(reads) == 1, "the shared author's graph is read once"


async def test_references_of_a_page_are_read_together() -> None:  # 1251
    async with library(max_aggregates=12) as scene:  # exactly a page of 6 and its 6 authors
        sent: list[int] = []
        for count in (2, 6):
            for n in range(count):
                by = await author(scene, f"author {count}.{n}")
                await book(scene, f"set {count}.{n}", written_by=by)
            before = calls(scene)
            result = await ask(
                scene,
                f'{{ bookPage(where: {{label: {{contains: ["set {count}"]}}}})'
                " { items { label written_by { label } } } }",
            )
            sent.append(calls(scene) - before)
            assert result.errors is None, result.errors
            assert result.data is not None
            found = {i["label"]: i["written_by"]["label"] for i in result.data["bookPage"]["items"]}
            assert found == {f"set {count}.{n}": f"author {count}.{n}" for n in range(count)}
        assert sent[0] == sent[1], f"as many queries for 6 references as for 2: {sent}"


@pytest.mark.spec(
    "rp-graphql-surface",
    "A GraphQL endpoint serves the schema's aggregates",
    "an item deleted under its page",
)
async def test_a_page_leaves_out_an_item_deleted_before_its_version_is_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # INV-3
    async with library() as scene:
        gone, kept = await book(scene, "gone"), await book(scene, "kept")
        heads = Session.heads

        async def without_gone(self: Session, iris: Sequence[str]) -> list[AggregateHead]:
            return [head for head in await heads(self, iris) if head.head_iri != gone]

        monkeypatch.setattr(Session, "heads", without_gone)  # X3: deleted since the listing
        result = await ask(scene, "{ bookPage { total items { id } } }")
        assert result.data is not None, result.errors
        page = result.data["bookPage"]
        assert page is not None, result.errors
        assert {item["id"] for item in page["items"]} == {scene.book_iri, kept}, "the other two"
        assert (len(page["items"]), page["total"]) == (2, 3), "the listing's total stands"


@pytest.mark.spec("rp-graphql-surface", SERVES, "an item written under its page")
async def test_a_page_item_s_version_is_its_document_s_though_written_since(
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # D-29
    async with library() as scene:
        heads = Session.heads

        async def written_first(self: Session, iris: Sequence[str]) -> list[AggregateHead]:
            monkeypatch.setattr(Session, "heads", heads)  # X3: the write itself reads as usual
            answer = await scene.http.put(
                scene.book,
                json={**DUNE_BODY, "label": "new"},
                headers={**scene.headers(ADA), "If-Match": scene.book_etag},
            )
            assert answer.status_code == 200, answer.text
            return await heads(self, iris)

        monkeypatch.setattr(Session, "heads", written_first)  # X3: written since the listing
        result = await ask(scene, "{ bookPage { items { label version } } }")
        assert result.data is not None, result.errors
        assert result.data["bookPage"]["items"] == [
            {"label": DUNE_BODY["label"], "version": scene.book_etag.strip('"')}
        ], "the old document keeps its old version"


@pytest.mark.spec("rp-graphql-surface", SERVES, "a page with filters")
async def test_a_typed_page_is_rest_s_page_of_the_same_conditions() -> None:  # design's example 1
    async with library() as scene:
        frank, other = await author(scene, "Frank Herbert"), await author(scene, "Other")
        for label, by in (("dune a", frank), ("dune b", frank), ("dune c", frank), ("x", frank)):
            await book(scene, label, written_by=by)
        await book(scene, "dune d", written_by=other)
        result = await ask(
            scene,
            '{ bookPage(where: {label: {contains: "dune"}, written_by: {where: {label:'
            ' {in: "Frank Herbert"}}}}, orderBy: label_desc, limit: 2)'
            " { total limit offset next_cursor items { id label } } }",
        )
        asked = {
            "label~": "dune",
            "written_by.label": "Frank Herbert",
            "sort": "-label",
            "limit": "2",
        }
        rest = await scene.http.get(
            f"{scene.tenant}/books", params=asked, headers=scene.headers(ADA)
        )
        assert result.data is not None, result.errors
        page = result.data["bookPage"]
        assert [i["label"] for i in page["items"]] == ["dune c", "dune b"], result.errors
        listed = rest.json()
        assert page == {
            **{key: listed[key] for key in ("total", "limit", "offset", "next_cursor")},
            "items": [{"id": i["id"], "label": i["label"]} for i in listed["items"]],
        }


@pytest.mark.spec("rp-graphql-surface", SERVES, "a cursor walk while the data changes")
async def test_a_cursor_walk_shows_each_book_once_while_one_read_is_deleted() -> None:
    async with library() as scene:
        five = {scene.book_iri, *[await book(scene, f"b{n}") for n in range(4)]}
        walk = "query($c: String) { bookPage(limit: 2, cursor: $c) { next_cursor items { id } } }"
        seen: list[str] = []
        cursor = None
        for number in range(3):
            result = await ask(scene, walk, {"c": cursor})
            assert result.data is not None, result.errors
            page = result.data["bookPage"]
            assert page is not None, result.errors
            seen += [item["id"] for item in page["items"]]
            cursor = page["next_cursor"]
            if number == 0:
                path = f"{scene.tenant}/books/{seen[0].rsplit('/', 1)[-1]}"
                etag = (await scene.http.get(path, headers=scene.headers(ADA))).headers["etag"]
                gone = await scene.http.delete(
                    path, headers=scene.headers(ADA, **{"If-Match": etag})
                )
                assert gone.status_code == 204, gone.text
        assert (len(seen), set(seen)) == (5, five), "each on exactly one page"
        assert cursor is None, "the walk ends"


@pytest.mark.spec("rp-graphql-surface", SERVES, "a condition the listing refuses")
@pytest.mark.parametrize(
    ("arguments", "asked"),
    [
        ('cursor: "x", offset: 1', [("cursor", "x"), ("offset", "1")]),
        ('cursor: "x"', [("cursor", "x")]),
        ("deep: true", [("deep", "true")]),
        ('held_by: "BOOK"', [("held_by", "BOOK")]),
        ('where: {published: {in: "soon"}}', [("published", "soon")]),
        (
            f"ids: [{', '.join(f'"urn:x:{n}"' for n in range(51))}]",
            [("id", f"urn:x:{n}") for n in range(51)],
        ),
        (
            "where: {sequel_of: {where: {sequel_of: {where: {sequel_of: {where: {sequel_of:"
            ' {where: {label: {in: "x"}}}}}}}}}}',
            [("sequel_of.sequel_of.sequel_of.sequel_of.label", "x")],
        ),
    ],
    ids=["cursor-and-offset", "bad-cursor", "deep-alone", "no-collection", "range", "ids", "hops"],
)
async def test_a_page_rest_refuses_is_null_with_rest_s_problem(
    arguments: str, asked: list[tuple[str, str]]
) -> None:
    async with library() as scene:
        result = await ask(
            scene, f"{{ bookPage({arguments.replace('BOOK', scene.book_iri)}) {{ total }} }}"
        )
        rest = await scene.http.get(
            f"{scene.tenant}/books",
            params=[(name, value.replace("BOOK", scene.book_iri)) for name, value in asked],
            headers=scene.headers(ADA),
        )
        assert result.data == {"bookPage": None}, result.errors
        (error,) = result.errors or []
        assert isinstance(error.original_error, Exception), error
        problem = rest.json()
        kind = kind_of(error.original_error)
        assert kind is not None, error
        assert problem["type"].endswith(f"/{kind.slug}"), (problem, error)
        assert str(error.original_error) == problem["detail"], "REST's words too"


async def test_one_aggregate_that_cannot_be_rendered_fails_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        bad = await book(scene, "bad")
        documents = scene.service.kit.documents
        render = documents.render

        async def failing(stored: Any, graph: Any, *rest: Any) -> Any:
            if graph == graph_iri(bad):
                raise RuntimeError("no such document")
            return await render(stored, graph, *rest)

        monkeypatch.setattr(documents, "render", failing)
        result = await ask(
            scene,
            f'{{ bad: book(id: "{bad}") {{ label }} good: book(id: "{scene.book_iri}") {{ label }} }}',
        )
        assert result.data == {"bad": None, "good": {"label": "Dune"}}, result.errors
        assert [(p, c) for p, c, _ in failures(result)] == [(["bad"], RuntimeError)]


async def test_the_default_limit_leaves_a_full_page_its_references() -> None:  # 1250
    assert GraphqlSettings().max_aggregates >= 2 * PAGE, "a full page and one reference of each"


@pytest.mark.spec("rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API")
async def test_one_hidden_item_of_a_reference_list_is_null_alone() -> None:
    async with library() as scene:
        hidden = await book(scene, "hidden")
        display = await made(
            scene,
            "displays",
            {"label": "d", "description": "A display.", "features": [hidden, scene.book_iri]},
        )
        await ban_reading(scene, hidden)
        result = await ask(scene, f'{{ display(id: "{display}") {{ features {{ label }} }} }}')
        assert result.data is not None, result.errors
        features = result.data["display"]["features"]
        assert sorted(features, key=str) == [None, {"label": "Dune"}], result.errors


async def test_a_reference_past_max_aggregates_is_refused() -> None:  # TC-2.4-6
    async with library(max_aggregates=2) as scene:
        for label in ("one", "two"):
            await book(scene, label, written_by=await author(scene, label))
        result = await ask(
            scene,
            '{ bookPage(where: {label: {in: ["one", "two"]}}) { items { written_by { id } } } }',
        )
        assert result.data == {"bookPage": {"items": [{"written_by": None}] * 2}}, result.errors
        assert {(c, m) for _, c, m in failures(result)} == {
            (QueryRefused, "the request reads more than 2 aggregates")
        }, result.errors


async def test_references_that_fit_are_read_beside_the_refused_ones() -> None:
    async with library(max_aggregates=3) as scene:
        for label in ("one", "two"):
            await book(scene, f"rdf {label}", written_by=await author(scene, label))
        result = await ask(
            scene,
            '{ bookPage(where: {label: {contains: ["rdf"]}}) { items { written_by { id } } } }',
        )
        assert result.data is not None, result.errors
        answered = [i["written_by"] is not None for i in result.data["bookPage"]["items"]]
        assert answered == [True, False], "the one read left goes to the first reference"
        assert [c for _, c, _ in failures(result)] == [QueryRefused], result.errors


async def test_an_error_many_fields_share_keeps_its_first_traceback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:

        async def failing(*_: Any) -> Any:
            raise RuntimeError("a fault")

        monkeypatch.setattr(scene.service.kit.documents, "render", failing)
        fields = " ".join(f'b{n}: book(id: "{scene.book_iri}") {{ id }}' for n in range(9))
        result = await ask(scene, f"{{ {fields} }}")
        errors = [e.original_error for e in result.errors or []]
        assert len(errors) == 9, result.errors
        assert errors[0] is not None
        frames = [f.name for f in traceback.extract_tb(errors[0].__traceback__)]
        assert frames.count("_aggregate") == 1, f"not one frame per field: {frames}"
        assert frames[-1] == "failing", "the log still names the origin"


async def test_pages_share_the_reads_of_one_request() -> None:  # TC-2.4-6b
    async with library(max_aggregates=5) as scene:
        for n in range(11):
            await book(scene, f"b{n}")
        before = calls(scene)
        await ask(scene, "{ a: bookPage(limit: 4) { total } }")
        one_page = calls(scene) - before
        before = calls(scene)
        result = await ask(
            scene,
            "{ a: bookPage(limit: 4) { items { id } } b: bookPage(limit: 4) { items { id } }"
            " c: bookPage(limit: 4) { items { id } } }",
        )
        assert result.data is not None, result.errors
        sizes = {k: v and len(v["items"]) for k, v in result.data.items()}
        assert sizes == {"a": 4, "b": 1, "c": None}, result.errors
        assert [(p, c) for p, c, _ in failures(result)] == [(["c"], QueryRefused)], result.errors
        assert calls(scene) - before < 3 * one_page, "the third page reached no store"


@asynccontextmanager
async def assigned() -> AsyncIterator[Scene]:
    """``writable``, its book in review and assigned to pat (reads) and mia (reads and modifies), reviewers both."""
    async with writable() as scene:
        member = RoleDefinition(
            role="member", level=RoleLevel.TENANT, actions=[Action.READ, Action.MODIFY]
        )
        use_roles(scene, [*load_role_definitions(ROLES), member])
        for who, role in (("pat", "reader"), ("mia", "member")):
            await grant_role(scene, who, role)
            await grant_role(scene, who, "reviewer")  # annotates, as an assignee only
        etag = await assign(scene, scene.book_etag, "pat", "mia")
        moved = await move(scene, ADA, {"target_state": "in_review"}, etag)
        assert moved.status_code == 200, moved.text
        scene.book_etag = moved.headers["etag"]
        yield scene


async def assign(scene: Scene, etag: str, *who: str) -> str:
    """Ada makes ``who`` the assignees of the scene's book; its new ETag."""
    answer = await scene.http.put(
        f"{scene.book}/assignees",
        json={"assigned_to": [principal_of(name) for name in who]},
        headers=scene.headers(ADA, **{"If-Match": etag}),
    )
    assert answer.status_code == 200, answer.text
    return answer.headers["etag"]


async def rights_by_rest(scene: Scene, who: str) -> dict[str, list[str]]:
    """What REST's two headers say of the scene's book, as the two fields say it."""
    headers = (await scene.http.get(scene.book, headers=scene.headers(who))).headers
    return {
        "allowed_actions": headers["Allowed-Actions"].split(", "),
        "held_roles": headers["Held-Roles"].split(","),
    }


@pytest.mark.spec("rp-graphql-surface", RIGHTS, "the same actions as the headers")
@pytest.mark.parametrize(
    ("who", "annotates"), [(ADA, True), (RITA, False), ("pat", True)], ids=["ada", "rita", "pat"]
)
async def test_a_book_says_what_rest_s_headers_say(who: str, annotates: bool) -> None:
    async with assigned() as scene:
        answer = await post(
            scene,
            "query($i: ID!) { book(id: $i) { allowed_actions held_roles } }",
            headers=scene.headers(who),
            i=scene.book_iri,
        )
        found = answer["data"]["book"]
        assert found == await rights_by_rest(scene, who), answer
        assert ("annotate" in found["allowed_actions"]) is annotates, "pat by the assignment"


@pytest.mark.spec("rp-graphql-surface", RIGHTS, "the same actions as the headers")
async def test_the_rights_of_an_aggregate_are_read_once_in_a_request() -> None:
    async with assigned() as scene:
        store = scene.service.store
        sent = []
        for fields in ("id", "allowed_actions", "allowed_actions held_roles again: held_roles"):
            before = len(store.sent("query"))
            one = f'book(id: "{scene.book_iri}") {{ {fields} }}'
            answer = await post(scene, f"{{ a: {one} b: {one} }}", headers=scene.headers("pat"))
            assert "errors" not in answer, answer
            sent.append(len(store.sent("query")) - before)
        assert sent == [sent[0], sent[0] + 1, sent[0] + 1], "pat's assignment, read once if asked"


@pytest.mark.spec("rp-graphql-surface", RIGHTS, "the fields count in the budget")
@pytest.mark.parametrize(
    ("fields", "budget", "refused_at"),
    [
        ("id", 2, []),
        ("allowed_actions held_roles", 4, []),
        ("allowed_actions held_roles", 3, [["b1", "allowed_actions"], ["b1", "held_roles"]]),
        ("allowed_actions", 5, [["b2", "allowed_actions"]]),
    ],
    ids=["neither", "both-fit", "both-pass", "three-books"],
)
async def test_an_aggregate_that_says_its_rights_counts_once_more(
    fields: str, budget: int, refused_at: list[list[str]]
) -> None:
    async with library(max_aggregates=budget) as scene:
        iris = [await book(scene, f"b{n}") for n in range(3 if budget == 5 else 2)]
        asked = " ".join(f'b{n}: book(id: "{iri}") {{ {fields} }}' for n, iri in enumerate(iris))
        result = await ask(scene, f"{{ {asked} }}")
        assert result.data is not None, result.errors
        assert None not in result.data.values(), "each book itself is answered"
        said = f"the request reads more than {budget} aggregates"
        assert failures(result) == [(path, QueryRefused, said) for path in refused_at]
        empty = [
            [key, name] for key in result.data for name, v in result.data[key].items() if not v
        ]
        assert empty == refused_at, "null where refused, answered elsewhere"


@pytest.mark.spec("rp-graphql-surface", RIGHTS, "after a write in the same request")
@pytest.mark.parametrize("unread", [False, True], ids=["answered", "stored-but-unread"])
async def test_a_second_mutation_says_the_rights_after_a_move(unread: bool) -> None:
    async with assigned() as scene:
        store = scene.service.store
        assert isinstance(store, FakeStore)

        async def unassign() -> None:
            etag = (await scene.http.get(scene.book, headers=scene.headers(ADA))).headers["etag"]
            await assign(scene, etag, "pat")
            if unread:
                raise RuntimeError("secret")

        async def once_moved() -> None:  # not before: the commit still checks its version
            if "accepted" in store.sent("update")[-1]:
                store.after_update = None
                store.after_read(scene.book_iri, unassign)

        asked = (  # through a sequel: no request knows the version its own move leaves
            'createBook(input: {label: "s", description: "d", sequel_of: $i})'
            " { sequel_of { allowed_actions held_roles } }"
        )
        async with scene.service.kit.relay.paused():  # its mark is an update too
            store.after_update = once_moved
            answer = await post(
                scene,
                "mutation($i: ID!, $v: String!) {"
                f" before: {asked}"
                ' moveBook(id: $i, version: $v, to: "accepted") { id }'
                f" after: {asked} }}",
                headers=scene.headers("mia"),
                i=scene.book_iri,
                v=scene.book_etag.strip('"'),
            )
        assert ("errors" in answer) is unread, answer
        data = answer["data"]
        assert data["moveBook"] == {"id": scene.book_iri}, "stored either way"
        assert "annotate" in data["before"]["sequel_of"]["allowed_actions"], "by the assignment"
        assert data["after"]["sequel_of"] == await rights_by_rest(scene, "mia"), answer
        assert "annotate" not in data["after"]["sequel_of"]["allowed_actions"], "no longer"


@pytest.mark.spec("rp-graphql-surface", RIGHTS)
async def test_an_applied_mutation_cut_short_leaves_the_rights_null() -> None:
    async with writable(max_result_bytes=1000) as scene:
        answer = await post(
            scene,
            "mutation($long: String!) { createAuthor(input: {label: $long})"
            " { __typename label allowed_actions held_roles } }",
            long="x" * 2000,
        )
        assert answer["data"]["createAuthor"] == {
            "__typename": "Author",
            "label": None,
            "allowed_actions": None,
            "held_roles": None,
        }, answer
        (error,) = answer["errors"]
        assert set(error["extensions"]) == {"applied"}, "said to be applied"


@pytest.mark.parametrize(
    ("query", "limits", "said"),
    [
        (nested(5), {}, "the query nests deeper than 4"),  # TC-2.4-7
        (  # TC-2.4-9
            'fragment F on Book { sequel_of { sequel_of { sequel_of { id } } } } { book(id: "x") { ...F } }',
            {},
            "the query nests deeper than 4",
        ),
        (introspection(16), {}, "the introspection nests deeper than 15"),  # TC-2.4-8b
        (aliases(200), {}, "the query selects more than 200 fields"),
        (introspected(249), {}, "the introspection selects more than 250 fields"),
        ("mutation { x }", {}, "mutation"),  # TC-2.4-12
        ("subscription { x }", {}, "Subscription"),
        (  # TC-2.4-13
            "{ " + " ".join(f"p{n}: bookPage {{ total }}" for n in range(11)) + " }",
            {},
            "the query asks more than 10 root fields",
        ),
        (  # TC-2.4-14
            "fragment A on Book { sequel_of { ...B } } fragment B on Book { sequel_of { ...A } }"
            ' { book(id: "x") { ...A } }',
            {},
            "Cannot spread fragment",
        ),
        (
            "fragment A on Book { ...B } fragment B on Book { ...A } { __typename ...A }",
            {},
            "Cannot",
        ),
        ("{ book(", {}, "Syntax Error"),
        ("{a" * 8000, {}, "nested too deeply"),
        (  # a chain of spreads deeper than the interpreter's stack
            "".join(f"fragment f{n} on Book {{ ...f{n + 1} }} " for n in range(1500))
            + "{ __typename ...f0 }",
            {},
            "Validation aborted",
        ),
    ],
)
async def test_a_hostile_document_is_refused_before_any_read(
    query: str, limits: dict[str, int], said: str
) -> None:
    async with library(**limits) as scene:
        await ask(scene, "{ __typename }")
        before = calls(scene)
        await ask(scene, "{ __typename }")
        gate = calls(scene) - before
        before = calls(scene)
        with cProfile.Profile() as profile:  # counts calls: a busy machine makes no more of them
            result = await ask(scene, query)
        refused(result, said)
        assert calls(scene) - before == gate, "the gate's reads only: nothing queried or written"
        work = sum(entry.callcount for entry in profile.getstats())
        assert work < 1_000_000, "answered at once: building the schema is 230,000 of them"


async def test_a_fragment_fan_out_is_refused_within_a_second() -> None:
    bomb = "".join(f"fragment f{n} on Book {{ ...f{n + 1} ...f{n + 1} }} " for n in range(40))
    async with library() as scene:
        started = time.monotonic()
        result = await ask(
            scene,
            f'{bomb} fragment f40 on Book {{ id }} {{ book(id: "{scene.book_iri}") {{ ...f0 }} }}',
        )
        refused(result, "the query selects more than 200 fields")
        assert time.monotonic() - started < 1, "each fragment is walked once"


@pytest.mark.parametrize(
    "query",
    [
        nested(4),  # TC-2.4-7
        aliases(199),  # 200 fields
        get_introspection_query(),  # TC-2.4-8
        "{ " + " ".join(f"p{n}: bookPage {{ total }}" for n in range(10)) + " }",  # TC-2.4-13
    ],
)
async def test_a_query_at_its_bounds_is_run(query: str) -> None:
    async with library() as scene:
        result = await ask(scene, query)
        assert result.data is not None, result.errors


@pytest.mark.spec("rp-graphql-surface", SERVES)
async def test_filter_is_an_unknown_argument() -> None:  # TC-2.4-10
    async with library() as scene:
        result = await ask(
            scene, '{ bookPage(filter: [{name: "label", value: "Dune"}]) { total } }'
        )
        refused(result, "Unknown argument 'filter' on field 'Query.bookPage'")


async def test_a_page_the_listing_would_not_give_is_a_bad_query() -> None:
    async with library() as scene:
        result = await ask(scene, "{ bookPage(limit: 1000) { total } }")
        assert result.data == {"bookPage": None}, result.errors
        (error,) = result.errors or []
        assert isinstance(error.original_error, BadQuery), error
        assert kind_of(error.original_error) is not None, "the route answers its problem"


@pytest.mark.spec("rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates")
async def test_a_page_filters_by_a_bound_term_and_pages_as_rest_s_listing() -> None:
    async with library() as scene:  # TC-2.4-11, -15
        result = await ask(
            scene,
            '{ none: bookPage(where: {label: {contains: ["x\\" } ; DROP"]}}) { total }'
            " all: bookPage { total limit offset items { id version } } }",
        )
        rest = (await scene.http.get(f"{scene.tenant}/books", headers=scene.headers(ADA))).json()
        assert result.data == {
            "none": {"total": 0},
            "all": {
                "total": 1,
                "limit": rest["limit"],
                "offset": 0,
                "items": [{"id": scene.book_iri, "version": scene.book_etag.strip('"')}],
            },
        }, result.errors
