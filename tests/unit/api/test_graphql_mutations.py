"""The GraphQL mutations over the shared writes (graphql-read-write D-9)."""

from pathlib import Path
from typing import Any

import pytest

from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.persistence.services.jsonld import INVALID_ID
from tests.scene import Scene
from tests.toy_service import ADA, DUNE_BODY, TENANT_BODY, ToyService
from tests.unit.api.cascade_shelves import Shelves, same
from tests.unit.api.graphql_writes import (
    SERVICE_BOOK,
    FailingStore,
    library,
    made,
    post,
    problems,
    rest,
    same_problem,
    settings,
    version_of,
)
from tests.unit.api.subclass_issue import store
from tests.unit.api.transition_scene import SPECIAL_ISSUE_TAG, library_with

WRITES = "GraphQL writes aggregates as the HTTP API does"
REFUSALS = "A refused mutation carries the HTTP API's problem"
pytestmark = pytest.mark.spec("rp-graphql-surface", WRITES)

TEXT = {"label": "Winter", "description": "Described."}
CREATE_AUTHOR = "createAuthor(input: {label: $l}) { id }"


@pytest.mark.spec("rp-graphql-surface", WRITES, "a write is the HTTP API's write")
async def test_a_create_answers_the_stored_book_with_its_author_followed() -> None:
    async with library() as scene:
        author = await made(scene, "authors", {"label": "Herbert", "description": "Writes."})
        body = {**DUNE_BODY, "label": "Messiah", "written_by": author}
        body["chapters"] = [{"number": 1}]
        answer = await post(
            scene,
            "mutation($i: BookInput!) { createBook(input: $i)"
            " { id version label written_by { label } } }",
            i=body,
        )
        assert "errors" not in answer, answer
        found = answer["data"]["createBook"]
        assert found == {
            "id": found["id"],
            "version": await version_of(scene, "books", found["id"]),
            "label": "Messiah",
            "written_by": {"label": "Herbert"},
        }


@pytest.mark.spec("rp-graphql-surface", REFUSALS, "a refusal is the HTTP API's refusal")
async def test_a_body_that_breaks_a_shape_is_refused_as_rest_does() -> None:
    async with library() as scene:
        body = {"label": "x", "description": "d", "published": "soon"}
        answer = await post(
            scene, "mutation($i: BookInput!) { createBook(input: $i) { id } }", i=body
        )
        refused = await scene.http.post(
            f"{scene.tenant}/books", json=body, headers=scene.headers(ADA)
        )
        assert answer["data"] == {"createBook": None}, answer
        same_problem(answer, refused)


@pytest.mark.spec("rp-graphql-surface", REFUSALS)
async def test_a_null_id_of_a_part_is_refused_in_our_words() -> None:
    async with library() as scene:
        answer = await post(
            scene,
            "mutation($id: ID!, $v: String!, $c: [ChapterInput!]!) {"
            ' made: createBook(input: {label: "x", description: "d", chapters: $c}) { id }'
            " changed: updateBook(id: $id, version: $v, set: {chapters: $c}) { id } }",
            id=scene.book_iri,
            v=scene.book_etag.strip('"'),
            c=[{"id": None, "number": 1}],
        )
        assert problems(answer) == [(["made"], "invalid-body"), (["changed"], "invalid-body")]
        details = [error["extensions"]["problem"]["detail"] for error in answer["errors"]]
        assert details == [INVALID_ID] * 2


@pytest.mark.spec("rp-graphql-surface", REFUSALS, "one refused mutation beside one that succeeds")
async def test_a_stale_update_does_not_stop_the_create_beside_it() -> None:
    async with library() as scene:
        answer = await post(
            scene,
            "mutation($id: ID!) {"
            ' a: updateBook(id: $id, version: "stale", set: {label: "x"}) { id }'
            ' b: createAuthor(input: {label: "New"}) { id label } }',
            id=scene.book_iri,
        )
        assert answer["data"]["a"] is None, answer
        assert problems(answer) == [(["a"], "conflict")], answer
        created = answer["data"]["b"]
        assert (await rest(scene, "authors", created["id"])).status_code == 200, "stored"
        assert (await rest(scene, "books", scene.book_iri)).json()["label"] == "Dune"


async def test_a_mutation_over_the_request_s_reads_asks_the_store_nothing() -> None:
    async with library(max_aggregates=1) as scene:
        service_store = scene.service.store
        counts = []
        for fields in (f"a: {CREATE_AUTHOR}", f"a: {CREATE_AUTHOR} b: {CREATE_AUTHOR}"):
            before = len(service_store.sent("query")), len(service_store.sent("update"))
            answer = await post(scene, f"mutation($l: String!) {{ {fields} }}", l="x")
            after = len(service_store.sent("query")), len(service_store.sent("update"))
            counts.append((after[0] - before[0], after[1] - before[1]))
        assert [name for name, found in answer["data"].items() if found] == ["a"], answer
        assert problems(answer) == [(["b"], "bad-query")], answer
        assert counts[0] == counts[1], f"the refused mutation reached the store: {counts}"


async def test_a_later_mutation_reads_the_state_an_earlier_one_wrote() -> None:
    async with library() as scene:
        author = await made(scene, "authors", {"label": "Old", "description": "Writes."})
        book = await made(scene, "books", {**DUNE_BODY, "label": "b", "written_by": author})
        answer = await post(
            scene,
            "mutation($b: ID!, $a: ID!, $bv: String!, $av: String!) {"
            ' first: updateBook(id: $b, version: $bv, set: {label: "c"}) { written_by { label } }'
            ' then: updateAuthor(id: $a, version: $av, set: {label: "New"}) { id }'
            ' last: createBook(input: {label: "f", written_by: $a}) { written_by { label } } }',
            b=book,
            a=author,
            bv=await version_of(scene, "books", book),
            av=await version_of(scene, "authors", author),
        )
        assert "errors" not in answer, answer
        assert answer["data"]["first"] == {"written_by": {"label": "Old"}}, "read before"
        assert answer["data"]["last"] == {"written_by": {"label": "New"}}, "read after"


async def test_a_failed_nested_read_leaves_the_write(monkeypatch: pytest.MonkeyPatch) -> None:
    async with library() as scene:
        author = await made(scene, "authors", {"label": "Herbert", "description": "Writes."})
        documents = scene.service.kit.documents
        render = documents.render

        async def failing(stored: Any, graph: Any, cls: Any, media: str) -> Any:
            if cls.name == "Author":
                raise RuntimeError("secret")
            return await render(stored, graph, cls, media)

        monkeypatch.setattr(documents, "render", failing)
        answer = await post(
            scene,
            'mutation($a: ID!) { createBook(input: {label: "kept", written_by: $a})'
            " { id written_by { label } } }",
            a=author,
        )
        found = answer["data"]["createBook"]
        assert found["written_by"] is None, answer
        assert problems(answer) == [(["createBook", "written_by"], "internal-error")], answer
        assert "secret" not in str(answer), "never its text"
        monkeypatch.setattr(documents, "render", render)
        assert (await rest(scene, "books", found["id"])).json()["label"] == "kept"


@pytest.mark.parametrize(
    ("failure", "slug"),
    [(StoreUnavailable("secret"), "unavailable"), (RuntimeError("secret"), "internal-error")],
    ids=["the store", "unexpected"],
)
async def test_a_commit_that_fails_is_the_field_s_problem(failure: Exception, slug: str) -> None:
    async with library() as scene:
        store_ = scene.service.store
        assert isinstance(store_, FailingStore)
        store_.fails_with = failure
        answer = await post(scene, 'mutation { createAuthor(input: {label: "x"}) { id } }')
        assert answer["data"] == {"createAuthor": None}, answer
        assert problems(answer) == [(["createAuthor"], slug)], answer


@pytest.mark.spec("rp-graphql-surface", WRITES, "a write is the HTTP API's write")
async def test_a_sub_class_is_created_and_updated_with_its_own_fields() -> None:
    async with library() as scene:
        selection = "{ __typename id ... on SpecialIssue { theme } }"
        issue = await store(scene, "SpecialIssue", {"type": "SpecialIssue", **TEXT, "theme": "Old"})
        answer = await post(
            scene,
            "mutation($id: ID!, $v: String!) {"
            ' a: createSpecialIssue(input: {label: "n", theme: "Trees"})'
            " { __typename id theme }"
            f' b: updateMagazine(id: $id, version: $v, set: {{label: "l"}}) {selection} }}',
            id=issue.iri,
            v=issue.version,
        )
        assert "errors" not in answer, answer
        created = answer["data"]["a"]
        assert (created["__typename"], created["theme"]) == ("SpecialIssue", "Trees"), answer
        assert (await rest(scene, "magazines", created["id"])).json()["theme"] == "Trees"
        assert answer["data"]["b"] == {
            "__typename": "SpecialIssue",
            "id": issue.iri,
            "theme": "Old",
        }


@pytest.mark.spec("rp-graphql-surface", WRITES, "a write is the HTTP API's write")
async def test_a_class_below_two_served_classes_is_written_through_the_one_a_read_names(
    tmp_path: Path,
) -> None:
    """``SpecialIssue`` is a ``Magazine``, the first by name; ``Pamphlet``, a mixin, is its nearest."""
    below_two = f"    mixins: [Pamphlet]\n{SPECIAL_ISSUE_TAG}"
    schema = library_with(tmp_path, (SPECIAL_ISSUE_TAG, below_two))
    async with library(toy_args={"schema": schema}) as scene:
        created = await post(
            scene,
            'mutation { createSpecialIssue(input: {label: "n", theme: "Trees"}) { id version } }',
        )
        assert "errors" not in created, created
        issue = created["data"]["createSpecialIssue"]
        assert "/magazines/" in issue["id"], "created at the path of the class a read names"
        updated = await post(
            scene,
            "mutation($id: ID!, $v: String!) {"
            ' updateSpecialIssue(id: $id, version: $v, set: {label: "l"}) { id theme } }',
            id=issue["id"],
            v=issue["version"],
        )
        expected = {"updateSpecialIssue": {"id": issue["id"], "theme": "Trees"}}
        assert updated == {"data": expected}, "updated through the same class"
        assert (await rest(scene, "magazines", issue["id"])).json()["label"] == "l", "one path"


async def test_a_compact_iri_updates(monkeypatch: pytest.MonkeyPatch) -> None:
    async with library() as scene:
        documents = scene.service.kit.documents
        expand, book = documents.expand_iri, scene.book_iri
        monkeypatch.setattr(
            documents, "expand_iri", lambda text: book if text == "short:dune" else expand(text)
        )
        answer = await post(
            scene,
            'mutation($v: String!) { updateBook(id: "short:dune", version: $v,'
            ' set: {label: "Compact"}) { label } }',
            v=scene.book_etag.strip('"'),
        )
        assert answer == {"data": {"updateBook": {"label": "Compact"}}}


async def test_an_id_of_another_class_is_not_found() -> None:
    async with library() as scene:
        answer = await post(
            scene,
            'mutation($id: ID!) { updateAuthor(id: $id, version: "v", set: {}) { id } }',
            id=scene.book_iri,
        )
        assert problems(answer) == [(["updateAuthor"], "not-found")], answer


MOVE = (
    "mutation($id: ID!, $v: String!, $to: String!, $c: String) {"
    " moveBook(id: $id, version: $v, to: $to, comment: $c) { version workflow_status } }"
)


async def test_a_move_with_a_comment_answers_the_new_state() -> None:
    async with library() as scene:
        first = await post(
            scene, MOVE, id=scene.book_iri, v=scene.book_etag.strip('"'), to="in_review"
        )
        back = await post(
            scene,
            MOVE,
            id=scene.book_iri,
            v=first["data"]["moveBook"]["version"],
            to="draft",
            c="Not yet.",
        )
        assert "errors" not in back, back
        assert back["data"]["moveBook"] == {
            "version": await version_of(scene, "books", scene.book_iri),
            "workflow_status": "review:draft",
        }


@pytest.mark.spec("rp-graphql-surface", REFUSALS, "a refusal is the HTTP API's refusal")
@pytest.mark.parametrize(
    "moves",
    [["accepted"], ["in_review", "draft"]],
    ids=["no such edge", "a comment missing"],
)
async def test_a_move_rest_refuses_is_refused_with_its_problem(moves: list[str]) -> None:
    async with library() as scene:
        url = f"{scene.book}/transitions"
        for to in moves[:-1]:
            await post(scene, MOVE, id=scene.book_iri, v=scene.book_etag.strip('"'), to=to)
        version = await version_of(scene, "books", scene.book_iri)
        answer = await post(scene, MOVE, id=scene.book_iri, v=version, to=moves[-1])
        refused = await scene.http.post(
            url,
            json={"target_state": moves[-1]},
            headers=scene.headers(ADA, **{"If-Match": f'"{version}"'}),
        )
        assert answer["data"] == {"moveBook": None}, answer
        same_problem(answer, refused)


@pytest.mark.spec("rp-graphql-surface", WRITES, "a class the service writes itself")
async def test_a_class_the_service_writes_is_moved(tmp_path: Path) -> None:
    schema = library_with(tmp_path, SERVICE_BOOK)
    toy = ToyService(schema=schema, toolkit=settings())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = Scene(toy, http)  # not ``set_up``: there is no ``POST`` of a book to make one
        tenant = await http.post("/libraries", json=TENANT_BODY, headers=scene.headers(ADA))
        scene.tenant, scene.tenant_iri = tenant.headers["location"], tenant.json()["id"]
        kit = toy.kit
        iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
        body = {"id": iri, **DUNE_BODY, "workflow_status": "review:draft"}
        async with kit.session(scene.tenant_iri, ADA) as session:
            version = await session.add_graph(
                iri, kit.documents.expand(body, kit.view.get_class("Book"))
            )
        answer = await post(scene, MOVE, id=iri, v=version, to="in_review")
        assert "errors" not in answer, answer
        stored = (await rest(scene, "books", iri)).json()
        assert stored["workflow_status"] == "review:in_review", "REST reads the new state"


DELETE_AUTHOR = "mutation($id: ID!, $v: String!) { deleteAuthor(id: $id, version: $v) { id } }"


async def test_a_delete_answers_the_id() -> None:
    async with library() as scene:
        author = await made(scene, "authors", {"label": "Herbert", "description": "Writes."})
        version = await version_of(scene, "authors", author)
        answer = await post(scene, DELETE_AUTHOR, id=author, v=version)
        assert answer == {"data": {"deleteAuthor": {"id": author}}}
        assert (await rest(scene, "authors", author)).status_code == 404, "gone"


@pytest.mark.spec("rp-graphql-surface", REFUSALS, "a refusal is the HTTP API's refusal")
async def test_a_delete_of_what_is_referred_to_names_the_referrers_as_rest_does() -> None:
    async with library() as scene:
        author = await made(scene, "authors", {"label": "Herbert", "description": "Writes."})
        await made(scene, "books", {**DUNE_BODY, "label": "b", "written_by": author})
        version = await version_of(scene, "authors", author)
        answer = await post(scene, DELETE_AUTHOR, id=author, v=version)
        refused = await scene.http.delete(
            f"{scene.tenant}/authors/{author.rsplit('/', 1)[1]}",
            headers=scene.headers(ADA, **{"If-Match": f'"{version}"'}),
        )
        assert answer["data"] == {"deleteAuthor": None}, answer
        same_problem(answer, refused)
        assert answer["errors"][0]["extensions"]["problem"]["referrers"], "they are named"


CASCADES = "GraphQL deletes a collection with its members"
DELETE_SHELF = (
    "mutation($id: ID!, $v: String!, $c: Boolean) {"
    " deleteShelf(id: $id, version: $v, cascade: $c) { id } }"
)


@pytest.mark.spec("rp-graphql-surface", CASCADES, "a shelf deleted with its books")
@pytest.mark.parametrize(
    ("cascade", "books_left"), [(True, 0), (False, 2), (None, 2)], ids=["with", "without", "null"]
)
async def test_a_shelf_is_deleted_with_its_books_only_on_request(
    cascade: bool | None, books_left: int
) -> None:
    async with library() as scene:
        shelves = Shelves(scene)
        books = [await shelves.book(), await shelves.book()]
        shelf = await shelves.shelf(*books)
        version = await version_of(scene, "shelves", shelf)
        answer = await post(scene, DELETE_SHELF, id=shelf, v=version, c=cascade)
        assert answer == {"data": {"deleteShelf": {"id": shelf}}}
        assert await shelves.stored(shelf) == {}, "the shelf is gone"
        assert len(await shelves.stored(*books)) == books_left, "the books"


@pytest.mark.spec("rp-graphql-surface", CASCADES, "a member the caller may not delete")
async def test_a_member_the_caller_may_not_delete_refuses_the_cascade_as_rest_does() -> None:
    async with library() as scene:
        shelves = Shelves(scene)
        first, second = await shelves.book(), await shelves.book()
        shelf = await shelves.shelf(first, second)
        await shelves.grant_delete("bob", shelf, first)
        before = await shelves.stored(shelf, first, second)
        version = await version_of(scene, "shelves", shelf)
        answer = await post(
            scene, DELETE_SHELF, headers=scene.headers("bob"), id=shelf, v=version, c=True
        )
        refused = await shelves.cascade(shelf, who="bob")
        assert answer["data"] == {"deleteShelf": None}, answer
        same_problem(answer, refused)
        same(before, await shelves.stored(shelf, first, second), "the refused cascade")


@pytest.mark.spec("rp-graphql-surface", CASCADES)
@pytest.mark.parametrize(
    ("field", "takes_it"),
    [("deleteShelf", True), ("deleteBook", False)],
    ids=["a collection", "no collection"],
)
def test_only_the_delete_of_a_collection_takes_cascade(field: str, takes_it: bool) -> None:
    mutation = build_schema(ToyService(toolkit=settings()).kit).mutation_type
    assert mutation is not None, "writes are on"
    assert ("cascade" in mutation.fields[field].args) is takes_it, field
