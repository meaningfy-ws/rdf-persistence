"""The thread routes of an aggregate, over the toy service: the refusals, the paging, the audience, the schema that has none (split-the-api-kit D-7, D-8)."""

import re
import shutil
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ThreadPage
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from tests.scene import Scene, commenting_rules, grant_role
from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService, assert_problem, body_of, nesting_shelf
from tests.unit.api.transition_scene import served

pytestmark = pytest.mark.spec("rp-service-api", "The router serves an aggregate's thread")

NO_SUCH_COMMENT = "https://example.org/library/nobody/comments/1"


@pytest.fixture
async def commenting() -> AsyncIterator[Scene]:
    """The scene under a ``reviewer`` role that reads and annotates; pat is one, rita a reader, omar an outsider."""
    toy = ToyService(rules=commenting_rules())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await grant_role(scene, "pat", "reviewer")
        yield scene


async def post(scene: Scene, body: object, who: str = "pat", **headers: str):
    """``POST …/comments`` of the scene's book, as ``who``, with a JSON body unless ``headers`` say otherwise."""
    sent = {"Content-Type": JSON, **headers}
    content = body if isinstance(body, bytes | str) else None
    return await scene.http.post(
        f"{scene.book}/comments",
        headers=scene.headers(who, **sent),
        **({"content": content} if content is not None else {"json": body}),
    )


async def thread(scene: Scene, query: str = "", who: str = "pat"):
    return await scene.http.get(f"{scene.book}/comments?{query}", headers=scene.headers(who))


async def test_the_thread_is_paged_oldest_first_with_the_whole_total(commenting: Scene) -> None:
    for text in ("one", "two", "three"):
        assert (await post(commenting, {"body_value": text})).status_code == 201
    page = ThreadPage.model_validate((await thread(commenting, "limit=2&offset=1")).json())
    assert [c.body_value for c in page.comments] == ["two", "three"], (
        "the second and third, oldest first"
    )
    assert (page.total, page.limit, page.offset) == (3, 2, 1), "the total counts all of them"


@pytest.mark.parametrize("query", ["sort=label", "limit=0", "limit=201"])
async def test_a_query_other_than_limit_and_offset_in_range_is_refused(
    commenting: Scene, query: str
) -> None:
    assert_problem(await thread(commenting, query), 400, "bad-query")


async def test_a_reply_names_the_comment_it_answers(commenting: Scene) -> None:
    first = (await post(commenting, {"body_value": "Check the dates"})).json()["id"]
    answer = await post(commenting, {"body_value": "Done", "replies_to": first})
    assert answer.status_code == 201, answer.text
    assert Comment.model_validate(answer.json()).replies_to == first, "the reply names its parent"


async def test_an_author_outside_the_audience_is_still_answered_with_the_comment(
    commenting: Scene,
) -> None:
    answer = await post(commenting, {"body_value": "Private", "comment_audience": ["librarian"]})
    assert answer.status_code == 201, answer.text
    stored = Comment.model_validate(answer.json())
    assert (stored.body_value, stored.comment_audience) == ("Private", ["librarian"]), (
        "the answer is the comment as sent, though the author's own thread does not list it"
    )
    page = ThreadPage.model_validate((await thread(commenting)).json())
    assert page.comments == [], "the author's own thread leaves it out"


@pytest.mark.parametrize("method", ["GET", "POST"])
async def test_an_iri_of_another_class_is_not_found_and_takes_no_comment(method: str) -> None:
    """The flat IRI policy makes a shelf's IRI the book route's too (DD-21)."""
    toy = ToyService(
        rules=commenting_rules(), iri_policy=IriPolicy(aggregate_template="{tenant}/{id}")
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await grant_role(scene, "pat", "reviewer")
        made = await http.post(
            f"{scene.tenant}/shelves",
            json=body_of(nesting_shelf("Poetry")),
            headers=scene.headers("ada"),
        )
        shelf = made.headers["location"]
        as_book = f"{shelf.replace('/shelves/', '/books/')}/comments"
        headers = scene.headers("pat", **{"Content-Type": JSON})
        answer = (
            await http.get(as_book, headers=headers)
            if method == "GET"
            else await http.post(as_book, json={"body_value": "hi"}, headers=headers)
        )
        assert_problem(answer, 404, "not-found")
        kept = await http.get(f"{shelf}/comments", headers=headers)
        assert ThreadPage.model_validate(kept.json()).total == 0, "nothing was stored"


@pytest.mark.parametrize("method", ["GET", "POST"])
async def test_a_caller_who_sees_nothing_is_told_not_found(commenting: Scene, method: str) -> None:
    answer = (
        await thread(commenting, who="omar")
        if method == "GET"
        else await post(commenting, {"body_value": "hi"}, who="omar")
    )
    assert_problem(answer, 404, "not-found")


@pytest.mark.parametrize(
    ("body", "status", "slug"),
    [
        pytest.param(
            {"body_value": "hi", "replies_to": NO_SUCH_COMMENT},
            404,
            "not-found",
            id="reply-to-no-comment",
        ),
        pytest.param(
            {"body_value": "hi", "comment_audience": ["nosuchrole"]},
            422,
            "invalid-body",
            id="unknown-role",
        ),
        pytest.param(
            {"body_value": "hi", "comment_audience": ["admin"]},
            422,
            "invalid-body",
            id="system-level-role",  # #977: no tenant grants it
        ),
        pytest.param({"body_value": ""}, 422, "invalid-body", id="empty-text"),
        pytest.param({"comment_audience": ["reader"]}, 422, "invalid-body", id="no-text"),
    ],
)
async def test_a_comment_the_library_refuses_stores_nothing(
    commenting: Scene, body: dict, status: int, slug: str
) -> None:
    assert_problem(await post(commenting, body), status, slug)
    page = ThreadPage.model_validate((await thread(commenting)).json())
    assert page.total == 0, "nothing was stored"


DESCRIPTION = "http://purl.org/dc/terms/description"
QUOTE = {"type": "TextQuoteSelector", "exact_text": "a third", "prefix_text": "Later, "}


def anchored(scene: Scene, **changes: object) -> dict:
    """A comment body anchored to the quote of the book's description, with ``changes`` laid over the anchor."""
    anchor = {"has_source": scene.book_iri, "anchored_property": DESCRIPTION, "has_selector": QUOTE}
    return {"body_value": "Which third?", "anchor": {**anchor, **changes}}


@pytest.mark.spec("rp-discussion", "A comment may be anchored to part of its target")
async def test_the_answer_to_an_anchored_comment_carries_its_anchor(commenting: Scene) -> None:
    """TC-1.3-1: the anchor goes in with the body, and is answered as the thread lists it."""
    answer = await post(commenting, anchored(commenting))
    assert answer.status_code == 201, answer.text
    sent = Comment.model_validate(answer.json())
    assert sent.anchor is not None, "the answer carries the anchor"
    assert sent.anchor.has_selector.exact_text == "a third", "the quote is kept"
    page = ThreadPage.model_validate((await thread(commenting)).json())
    assert page.comments[0].anchor == sent.anchor, "the thread lists the same anchor"


@pytest.mark.spec("rp-discussion", "A comment may be anchored to part of its target")
async def test_an_anchored_comment_the_author_cannot_list_is_answered_with_its_anchor(
    commenting: Scene,
) -> None:
    """The fallback answer, rebuilt from the body, keeps the anchor too."""
    body = {**anchored(commenting), "comment_audience": ["librarian"]}
    answer = await post(commenting, body)
    assert answer.status_code == 201, answer.text
    assert Comment.model_validate(answer.json()).anchor is not None, "the anchor is answered"
    page = ThreadPage.model_validate((await thread(commenting)).json())
    assert page.comments == [], "the author's own thread leaves it out"


@pytest.mark.spec("rp-discussion", "A comment may be anchored to part of its target")
@pytest.mark.parametrize(
    ("changes", "words"),
    [
        pytest.param({"has_selector": {"type": "Selector"}}, "Selector", id="abstract-selector"),
        pytest.param(
            {"has_source": "https://example.org/library/b2"}, "anchor source", id="other-source"
        ),
    ],
)
async def test_an_anchor_that_is_refused_stores_nothing(
    commenting: Scene, changes: dict, words: str
) -> None:
    """TC-1.3-2 (the generated union refuses an abstract selector) and TC-1.3-3 (the library's check)."""
    answer = await post(commenting, anchored(commenting, **changes))
    assert_problem(answer, 422, "invalid-body")
    assert words in answer.text, "the refusal names what was wrong"
    page = ThreadPage.model_validate((await thread(commenting)).json())
    assert page.total == 0, "nothing was stored"


async def test_a_target_written_by_the_toolkit_takes_no_comment(commenting: Scene) -> None:
    """The library refuses an aggregate typed with a class the toolkit writes (a prefix declaration, a transition record).

    No served class is toolkit-written, so the book is retyped through a session to reach the check.
    """
    kit = commenting.service.kit
    assert kit.view.get_class("PrefixDeclaration") is not None, "the toy schema carries the class"
    toolkit_class = URIRef(kit.view.get_uri("PrefixDeclaration", expand=True))
    async with kit.session(commenting.tenant_iri, "ada") as session:
        graph, _, version = await session.get_graph(commenting.book_iri)
        triples = [*graph, (URIRef(commenting.book_iri), RDF.type, toolkit_class)]
        await session.replace_graph(commenting.book_iri, triples, version)
    assert_problem(await post(commenting, {"body_value": "hi"}), 422, "invalid-body")
    page = ThreadPage.model_validate((await thread(commenting)).json())
    assert page.total == 0, "nothing was stored"


async def test_a_body_that_is_not_json_is_unsupported(commenting: Scene) -> None:
    assert_problem(
        await post(commenting, "hi", **{"Content-Type": "text/plain"}),
        415,
        "unsupported-media-type",
    )


async def test_the_gate_refuses_before_the_body_is_read(commenting: Scene) -> None:
    refused = await post(commenting, "not even JSON", who="rita", **{"Content-Type": "text/plain"})
    assert_problem(refused, 403, "forbidden")


def without_review_comment(library: str) -> str:
    """The toy's ``library.yaml`` without its declared extension of ``Comment`` (a subclass of the module a copy may drop)."""
    return re.sub(r"classes:\n  ReviewComment:.*?\n(?=slots:)", "", library, flags=re.S)


async def test_a_schema_without_the_discussion_module_has_no_thread_route(tmp_path: Path) -> None:
    """The workflow module imports the discussion module, so a copy of the toy drops both, and what names them."""
    project = tmp_path / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    editing = {
        "library.yaml": [
            "  - rdf_persistence/model/rp_discussion\n",
            "  - rdf_persistence/model/rp_workflow\n",
        ],
        "books.yaml": ["  - rdf_persistence/model/rp_workflow\n", "      workflow: review\n"],
        "books_activities.yaml": ["  - rdf_persistence/model/rp_workflow\n"],
    }
    for name, lines in editing.items():
        text = (project / name).read_text()
        for line in lines:
            assert line in text, f"{name} still has {line!r}"
            text = text.replace(line, "")
        text = text.replace("is_a: Transition", "is_a: Activity").replace(", UnderWorkflow", "")
        (project / name).write_text(text)
    library = (project / "library.yaml").read_text()
    (project / "library.yaml").write_text(
        without_review_comment(re.sub(r"  rp_workflows:\n.*?(?=imports:)", "", library, flags=re.S))
    )
    async with served(schema=project / "library.yaml", workflows=()) as scene:
        absent = await scene.http.get(f"{scene.book}/comments", headers=scene.headers("ada"))
        listed = await scene.http.get("/openapi.json")
    assert absent.status_code == 404, "the router mounts no thread route"
    assert [p for p in listed.json()["paths"] if p.endswith("/comments")] == [], "no operation"


EXTENSION = ("rp-discussion", "A declared extension of the comment adds the consumer's slots")
MAJOR = {"body_value": "Cite this", "fields": {"severity": "major"}}


@pytest.mark.spec(*EXTENSION, "a severity on a comment")
async def test_a_comment_posted_with_fields_is_answered_with_them(commenting: Scene) -> None:
    """TC-3.5-1: worked example 3's ``POST``."""
    answer = await post(commenting, MAJOR)
    assert answer.status_code == 201, answer.text
    assert answer.json()["severity"] == "major", "the answer carries the extension's value"


@pytest.mark.spec(*EXTENSION, "a severity on a comment")
async def test_a_comment_posted_by_its_targets_iri_takes_fields(commenting: Scene) -> None:
    """TC-3.5-1, through the route that names the aggregate by its IRI: the same ``ThreadApi.comment``."""
    answer = await commenting.http.post(
        f"{commenting.tenant}/rp-comments?target={commenting.book_iri}",
        json=MAJOR,
        headers=commenting.headers("pat"),
    )
    assert answer.status_code == 201, answer.text
    assert answer.json()["severity"] == "major", "the answer carries the extension's value"


@pytest.mark.spec(*EXTENSION, "a severity on a comment")
async def test_the_thread_lists_the_severity_of_a_comment_that_has_one(commenting: Scene) -> None:
    """TC-3.5-2: the page is dumped by each comment's own class."""
    assert (await post(commenting, MAJOR)).status_code == 201
    assert (await post(commenting, {"body_value": "Plain"})).status_code == 201
    items = (await thread(commenting)).json()["comments"]
    assert [i.get("severity") for i in items] == ["major", None], "only the first has a severity"
    assert "severity" not in items[1], "the other has no such key"


@pytest.mark.spec(*EXTENSION, "a severity on a comment")
async def test_an_author_outside_the_audience_is_answered_with_the_fields_sent(
    commenting: Scene,
) -> None:
    """The answer rebuilt from the body is the extension's class too."""
    answer = await post(commenting, {**MAJOR, "comment_audience": ["librarian"]})
    assert answer.status_code == 201, answer.text
    assert answer.json()["severity"] == "major", "the rebuilt answer keeps the value"


@pytest.mark.spec(*EXTENSION, "a toolkit field sent as an extension value")
async def test_a_toolkit_key_in_fields_is_refused_by_name(commenting: Scene) -> None:
    """TC-3.5-4."""
    answer = await post(commenting, {"body_value": "hi", "fields": {"body_value": "y"}})
    assert_problem(answer, 422, "invalid-body")
    assert "body_value" in answer.text, "the refusal names the key"
    page = ThreadPage.model_validate((await thread(commenting)).json())
    assert page.total == 0, "nothing was stored"


def _fields_of(document: dict) -> dict | None:
    return document["components"]["schemas"]["CommentRequest"]["properties"].get("fields")


@pytest.mark.spec(*EXTENSION, "a severity on a comment")
async def test_the_openapi_refers_fields_to_the_extension_component(commenting: Scene) -> None:
    """TC-3.5-3, with the extension."""
    document = (await commenting.http.get("/openapi.json")).json()
    assert _fields_of(document)["$ref"] == "#/components/schemas/ReviewComment", "its component"
    assert "ReviewComment" in document["components"]["schemas"], "the component is published"


@pytest.mark.spec(*EXTENSION, "a toolkit field sent as an extension value")
async def test_a_schema_without_the_extension_documents_no_fields(tmp_path: Path) -> None:
    """TC-3.5-3, without: a copy of the toy that drops ``ReviewComment``."""
    project = tmp_path / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    text = (project / "library.yaml").read_text()
    text = without_review_comment(text)
    assert "ReviewComment" not in text, "the copy declares no extension"
    (project / "library.yaml").write_text(text)
    async with served(schema=project / "library.yaml") as scene:
        document = (await scene.http.get("/openapi.json")).json()
        sent = await scene.http.post(
            f"{scene.book}/comments",
            json=MAJOR,
            headers=scene.headers("ada", **{"Content-Type": JSON}),
        )
    assert _fields_of(document) is None, "no fields documented"
    assert_problem(sent, 422, "invalid-body")
