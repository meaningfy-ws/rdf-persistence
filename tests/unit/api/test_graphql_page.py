"""Every request of the GraphQL how-to runs, in the page's order.

A request is a ``curl`` body or a ``graphql`` block, with its ``.Variables`` and, for a refusal, its
``.Answer``. A later mutation takes an IRI or a version from an earlier answer by a placeholder.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from tests.scene import Scene
from tests.toy_service import ADA, ToyService
from tests.unit.api.graphql_writes import settings
from tests.unit.api.subclass_issue import store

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


def nulls(value: object) -> bool:
    """Whether an answer has nothing to show somewhere: a ``null`` or an empty list."""
    if isinstance(value, dict):
        return any(nulls(v) for k, v in value.items() if k != "next_cursor")
    return value in (None, []) or (isinstance(value, list) and any(map(nulls, value)))


def refusals(answer: dict[str, Any]) -> list[tuple[list[str], str, str, int]]:
    """What each error says, whatever host the problem's type is under."""
    found = [(e, e["extensions"]["problem"]) for e in answer["errors"]]
    return [(e["path"], e["message"], p["type"].rsplit("/", 1)[1], p["status"]) for e, p in found]


def remember(known: dict[str, str], data: dict[str, Any]) -> None:
    """The placeholders a mutation's answer fills: ``BOOK_IRI``, ``BOOK_VERSION`` and the one before."""
    for field, result in data.items():
        if (written := WRITTEN.fullmatch(field)) and result:
            kind = written[1].upper()
            if "id" in result:
                known[f"{kind}_IRI"] = result["id"]
            if "version" in result:
                known[f"OLD_{kind}_VERSION"] = known.get(f"{kind}_VERSION", "")
                known[f"{kind}_VERSION"] = result["version"]


async def test_every_request_of_the_docs_runs() -> None:
    """The how-to's queries and mutations, and its upgrade note's arguments for ``filter``."""
    page = (PAGES / "howto/graphql.adoc").read_text(encoding="utf-8")
    note = (PAGES / "reference/upgrade-notes.adoc").read_text(encoding="utf-8")
    curls = re.findall(r'\{"query": "(.+?)"[,}]', page)
    blocks = BLOCK.findall(page)
    arguments = re.findall(r"`(where: .+?|orderBy: .+?)`", note)
    shown = (len(curls), len(blocks), sum(bool(v) for _, v, _ in blocks), len(arguments))
    assert shown == (2, 14, 9, 5), "those the pages show"
    assert len(curls) == page.count('"query":'), "every curl body is run"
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
            book = {"label": label, "description": "A sequel.", **written}
            made = await http.post(f"{scene.tenant}/books", json=book, headers=headers)
            assert made.status_code == 201, made.text
        issue = {"label": "Winter", "description": "Described.", "theme": "snow"}
        await store(scene, "SpecialIssue", issue)
        known: dict[str, str] = {}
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
