"""Every request of the GraphQL how-to runs, in the page's order.

A request is a ``curl`` body or a ``graphql`` block, with its ``.Variables`` and, for a refusal, its
``.Answer``. A later mutation takes an IRI or a version from an earlier answer by a placeholder.
The page's subscription runs apart, over server-sent events.
"""

import asyncio
import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.testkit import FakeIdentity, open_event_stream
from tests.events_follow import FOLLOW_TIMEOUT, listening, posting
from tests.scene import Scene
from tests.toy_service import ADA, DUNE_BODY, RITA, ToyService, principal_of
from tests.unit.api.cascade_shelves import Shelves
from tests.unit.api.file_scene import uploaded
from tests.unit.api.graphql_around_lists import moved_twice
from tests.unit.api.graphql_writes import settings
from tests.unit.api.subclass_issue import store
from tests.unit.api.transition_scene import assign

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates"
)

PAGES = Path(__file__).parents[3] / "docs/modules/ROOT/pages"
JSON_BLOCK = r"(?:\n\n\.{}\n\[source,json\]\n----\n(.+?)\n----)?"
BLOCK = re.compile(
    r"\[source,graphql\]\n----\n(.+?)\n----"
    + JSON_BLOCK.format("Variables")
    + JSON_BLOCK.format("Answer"),
    re.DOTALL,
)
WRITTEN = re.compile(r"(?:create|update|move|delete)([A-Z]\w*)")
# the kind of each toolkit field's answer; the page assigns a book
KINDS = {"rpComment": "Comment", "rpAssign": "Book", "rpTake": "Book", "rpDrop": "Book"}
CURL = re.compile(r'\{"query": "(.+?)"[,}]')
MESSAGE = re.compile(r"^event: next\ndata: (.+)\nid: .+$", re.MULTILINE)


def shape(value: object) -> object:
    """The member names of an answer, without its values."""
    if isinstance(value, dict):
        return {key: shape(member) for key, member in value.items()}
    if isinstance(value, list):
        return [shape(member) for member in value]
    return None


def nulls(value: object) -> bool:
    """Whether an answer has nothing to show somewhere: a ``null`` or an empty list.

    The page reads ``assigned_to`` of the book it made before it assigns it.
    """
    if isinstance(value, dict):
        may_be_null = ("next_cursor", "next_offset", "assigned_to")
        return any(nulls(v) for k, v in value.items() if k not in may_be_null)
    return value in (None, []) or (isinstance(value, list) and any(map(nulls, value)))


def refusals(answer: dict[str, Any]) -> list[tuple[list[str], str, str, int]]:
    """What each error says, whatever host the problem's type is under."""
    found = [(e, e["extensions"]["problem"]) for e in answer["errors"]]
    return [(e["path"], e["message"], p["type"].rsplit("/", 1)[1], p["status"]) for e, p in found]


def remember(known: dict[str, str], data: dict[str, Any]) -> None:
    """The placeholders a mutation's answer fills: ``BOOK_IRI``, ``BOOK_VERSION`` and the one before."""
    for field, result in data.items():
        written = WRITTEN.fullmatch(field)
        if (kind := written[1] if written else KINDS.get(field)) and result:
            kind = kind.upper()
            if "id" in result:
                known[f"{kind}_IRI"] = result["id"]
            if "version" in result:
                known[f"OLD_{kind}_VERSION"] = known.get(f"{kind}_VERSION", "")
                known[f"{kind}_VERSION"] = result["version"]


async def shelf_and_scan(scene: Scene) -> dict[str, str]:
    """The placeholders of what the page does not create itself: a scan, a shelf of one book, and the
    scene's book, moved, commented, assigned and on a shelf, so each list around it has an item. The
    identity provider names both people of the scene."""
    people = {ADA: "Ada Lovelace", RITA: "Rita Levi"}
    accounts = [AccountSummary(account_id=who, user_name=who, active=True) for who in people]
    scene.service.kit.identity = FakeIdentity(accounts, names=people)
    await moved_twice(scene)
    etag = (await scene.http.get(scene.book, headers=scene.headers(ADA))).headers["etag"]
    assigned = await assign(scene, ADA, [principal_of(ADA)], etag)
    assert assigned.status_code == 200, assigned.text
    shelves = Shelves(scene)
    await shelves.shelf(scene.book_iri)
    shelf = await shelves.shelf(await shelves.book(label="Shelved"))
    scanned = await uploaded(scene)
    return {
        "BOOK_IRI": scene.book_iri,
        "ASSIGNEE_IRI": principal_of(ADA),
        "PRINCIPAL_IRI": principal_of(RITA),
        "SHELF_IRI": shelf,
        "SHELF_VERSION": (await shelves.version(shelf)).strip('"'),
        "SCAN_IRI": scanned.json()["id"],
        "SCAN_VERSION": scanned.headers["etag"].strip('"'),
    }


async def test_every_request_of_the_docs_runs() -> None:
    """The how-to's queries and mutations, and its upgrade note's arguments for ``filter``."""
    page = (PAGES / "howto/graphql.adoc").read_text(encoding="utf-8")
    note = (PAGES / "reference/upgrade-notes.adoc").read_text(encoding="utf-8")
    found = CURL.findall(page)
    curls = [query for query in found if not query.startswith("subscription")]
    blocks = BLOCK.findall(page)
    arguments = re.findall(r"`(where: .+?|orderBy: .+?)`", note)
    shown = (len(curls), len(blocks), sum(bool(v) for _, v, _ in blocks), len(arguments))
    assert shown == (2, 37, 27, 5), "those the pages show"
    assert len(found) == page.count('"query":'), "every curl body is run"
    assert len(blocks) == page.count("[source,graphql]"), "every graphql block is run"
    assert shown[2] == page.count(".Variables"), "every block of variables is sent"
    requests = [(query, "", "") for query in curls] + blocks
    requests += [
        (f"{{ bookPage({asked}) {{ items {{ label }} }} }}", "", "") for asked in arguments
    ]

    toy = ToyService(toolkit=settings())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        headers = scene.headers(ADA)
        body = {"label": "Frank Herbert", "description": "Writes."}
        author = await http.post(f"{scene.tenant}/authors", json=body, headers=headers)
        written = {"written_by": author.json()["id"], "chapters": [{"number": 1}]}
        for label in ("Dune Messiah", "Children of Dune"):
            titles = [{"@value": label, "@language": "en"}]
            book = {"label": label, "titles": titles, "description": "A sequel.", **written}
            made = await http.post(f"{scene.tenant}/books", json=book, headers=headers)
            assert made.status_code == 201, made.text
        issue = {"label": "Winter", "description": "Described.", "theme": "snow"}
        await store(scene, "SpecialIssue", issue)
        known = await shelf_and_scan(scene)
        cursor = ""
        for query, variables, expected in requests:
            for name, value in known.items():
                variables = variables.replace(f'"{name}"', json.dumps(value))
            sent = json.loads(variables) if variables else {}
            if "$i: ID!) { book(" in query:
                sent = {"i": made.json()["id"]}
            asked = {"query": query.replace("CURSOR", cursor), "variables": sent}
            answer = await http.post(f"{scene.tenant}/rp-graphql", json=asked, headers=headers)
            data = answer.json()
            if expected:
                refused = json.loads(expected)
                assert data["data"] == refused["data"], f"{query}: {data}"
                assert refusals(data) == refusals(refused), f"{query}: {data}"
                continue
            assert list(data) == ["data"], f"{query}: {data}"
            if query.startswith("mutation"):
                assert all(data["data"].values()), f"{query}: {data}"
                remember(known, data["data"])
            else:
                assert not nulls(data), f"{query}: {data}"
                cursor = next(iter(data["data"].values())).get("next_cursor") or cursor
                for chapter in data["data"].get("book", {}).get("chapters", []):
                    if "id" in chapter:
                        known["CHAPTER_ID"] = chapter["id"]


@pytest.mark.spec(
    "rp-graphql-surface", "The service publishes a JSON-LD context for the GraphQL names"
)
async def test_the_rdf_example_of_the_docs_prints_what_the_page_shows(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The page's Python, given the page's answer to its query and the served context, with no other request."""
    page = (PAGES / "howto/graphql.adoc").read_text(encoding="utf-8")
    section = page.split("[#rdf]\n", 1)[1].split("[#rdf-promise]", 1)[0]
    query, _, answer, code, printed = re.findall(r"\n----\n(.+?)\n----", section, re.DOTALL)
    toy = ToyService(toolkit=settings())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        served = await http.get("/graphql-context.jsonld")

    def get(url: str) -> httpx.Response:
        assert url == "https://example.org/graphql-context.jsonld"
        return served

    def post(url: str, *, headers: dict[str, str], json: dict[str, Any]) -> httpx.Response:
        assert url == "https://example.org/libraries/3f2a.../rp-graphql"
        assert headers == {"Authorization": "Bearer ..."}
        assert json == {"query": query, "variables": {"i": "BOOK_IRI"}}, "the query of step 1"
        return httpx.Response(200, text=answer, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "get", get)
    monkeypatch.setattr(httpx, "post", post)
    exec(compile(code, "graphql.adoc", "exec"), {})
    assert capsys.readouterr().out.strip() == printed


@pytest.mark.spec("rp-graphql-surface", "A client follows a tenant's changes over GraphQL")
async def test_the_subscription_of_the_docs_runs() -> None:
    """One change, followed with the page's own request, gives a message shaped as the page shows."""
    page = (PAGES / "howto/graphql.adoc").read_text(encoding="utf-8")
    (query,) = [found for found in CURL.findall(page) if found.startswith("subscription")]
    (example,) = MESSAGE.findall(page)

    toy = ToyService(toolkit=settings())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        headers = scene.headers(ADA, Accept="text/event-stream")
        headers["Content-Type"] = "application/json"
        stream = asyncio.ensure_future(
            open_event_stream(
                posting(toy.app, json.dumps({"query": query}).encode(), []),
                f"{scene.tenant}/rp-graphql",
                headers=headers,
                events=1,
                timeout=FOLLOW_TIMEOUT,
            )
        )
        try:
            await listening(toy.kit.hub, scene.tenant_iri)
            book = {**DUNE_BODY, "label": "Heretics of Dune", "chapters": [{"number": 1}]}
            made = await http.post(f"{scene.tenant}/books", json=book, headers=scene.headers(ADA))
            assert made.status_code == 201, made.text
            await toy.kit.relay.run_once()
            opened = await stream
        finally:
            stream.cancel()
        (event,) = opened.events
        body = json.loads(event.data or "")
        assert (event.event, list(body)) == ("next", ["data"]), body
        (change,) = body["data"]["activities"]["changed"]
        assert change["aggregate"]["label"] == "Heretics of Dune", body
        assert shape(body) == shape(json.loads(example)), body
