"""Attacks on the rights an aggregate says over GraphQL (graphql-rest-coverage 1.14; D-5, INV-3).

``allowed_actions`` and ``held_roles`` are asked of a book the caller may not read here. The other
attacks of the stage are rows of ``graphql_parity.feature``, or in ``test_graphql_file_attacks.py``.
"""

import json

import pytest

from tests.scene import ban_reading
from tests.toy_service import ADA, DUNE_BODY
from tests.unit.api.graphql_attacks import second_tenant
from tests.unit.api.graphql_writes import library, made, post, problems

SAID = "allowed_actions held_roles"
ONE = f"query($i: ID!) {{ book(id: $i) {{ {SAID} }} }}"
PAGE = f"query($i: ID!) {{ bookPage(ids: [$i]) {{ items {{ {SAID} }} }} }}"
FOLLOWED = f"query($i: ID!) {{ book(id: $i) {{ sequel_of {{ {SAID} }} }} }}"


@pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL reads pass the same access check as the HTTP API",
    "a prohibited book",
)
@pytest.mark.parametrize(
    ("query", "closed", "left", "refused"),
    [
        (ONE, "", None, None),
        (PAGE, "", None, None),
        (FOLLOWED, "", None, None),
        (ONE, "prohibited", {"book": None}, [(["book"], "forbidden")]),
        (PAGE, "prohibited", {"bookPage": {"items": []}}, []),
        (
            FOLLOWED,
            "prohibited",
            {"book": {"sequel_of": None}},
            [(["book", "sequel_of"], "forbidden")],
        ),
        # no write stores a reference to another tenant's book, so there is none to follow
        (ONE, "another tenant's", {"book": None}, [(["book"], "not-found")]),
        (PAGE, "another tenant's", {"bookPage": {"items": []}}, []),
    ],
    ids=[
        "open-one",
        "open-page",
        "open-followed",
        "prohibited-one",
        "prohibited-page",
        "prohibited-followed",
        "another-tenant-one",
        "another-tenant-page",
    ],
)
async def test_a_closed_book_does_not_say_what_its_caller_may_do(
    query: str, closed: str, left: dict | None, refused: list | None
) -> None:
    async with library() as scene:
        asked = book = scene.book_iri
        if query == FOLLOWED:
            asked = await made(scene, "books", {**DUNE_BODY, "label": "s", "sequel_of": book})
        if closed == "another tenant's":  # ada's own, so only the path's tenant closes it
            asked = (await second_tenant(scene, ADA))["book"]
        elif closed:
            await ban_reading(scene, book)
        answer = await post(scene, query, i=asked)
        if not closed:
            assert '"held_roles": ["librarian"]' in json.dumps(answer), "the premise: it is said"
            return
        assert answer["data"] == left, "nothing of the book"
        assert problems(answer) == refused, answer
