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
        re.sub(r"  rp_workflows:\n.*?(?=imports:)", "", library, flags=re.S)
    )
    async with served(schema=project / "library.yaml", workflows=()) as scene:
        absent = await scene.http.get(f"{scene.book}/comments", headers=scene.headers("ada"))
        listed = await scene.http.get("/openapi.json")
    assert absent.status_code == 404, "the router mounts no thread route"
    assert [p for p in listed.json()["paths"] if p.endswith("/comments")] == [], "no operation"
