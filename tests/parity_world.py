"""The world, the acts and the steps of ``graphql_parity.feature`` (graphql-read-write D-18, INV-1, INV-7).

Two tenants of one toy service hold the same data. An act goes over the HTTP API in the first and over
GraphQL in the second, and the two outcomes are compared with each IRI, time and cursor mapped. Each act
is written once per surface, by hand, so the comparison does not lean on the translation it tests.

Not a test file: ``tests/feature/test_graphql_parity.py`` runs the steps in memory and
``tests/integration/api/test_graphql_parity_fuseki.py`` on the container; each registers what this
module defines (``pytestbdd_*`` names) and gives a fixture ``parity``.
"""

import asyncio
import itertools
import json
import re
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager, contextmanager, nullcontext
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode

import httpx
import pytest
from pytest_bdd import given, parsers, then, when
from rdflib.compare import isomorphic

from rdf_persistence import GrantSet, Store, load_role_definitions
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    PolicyDocument,
    Prohibition,
    RoleDefinition,
    RoleLevel,
    SlotRule,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.persistence.services.list_request import MAX_VALUES, PAGE, sort_keys
from tests.parity_follow import FOLLOWERS, Followed, followed, refused_follow
from tests.parity_write_cases import REFUSED_WRITES, WRITTEN, Write
from tests.parity_writes import Left, left_by, lines
from tests.scene import Scene, problem_of
from tests.toy import ROLES, graph_of
from tests.toy_service import (
    ADA,
    DUNE_BODY,
    RITA,
    ToyService,
    body_of,
    drop_databases,
    nesting_shelf,
    principal_of,
)

# --- the specification's scenario of each scenario here ---------------------------------------------

CAPABILITY = "rp-graphql-surface"
SERVES = "A GraphQL endpoint serves the schema's aggregates"
CHECKED = "GraphQL reads pass the same access check as the HTTP API"
BOUNDS = "GraphQL bounds what a request costs"
PARENTS = "A parent class is served with each item's own fields"
WRITES = "GraphQL writes aggregates as the HTTP API does"
REFUSALS = "A refused mutation carries the HTTP API's problem"
FOLLOWS = "A client follows a tenant's changes over GraphQL"
_ONE_BOOK = pytest.mark.spec(CAPABILITY, WRITES, "a caller with a right on one book only")
SPEC_SCENARIOS = {
    "the same changes followed": [
        pytest.mark.spec(CAPABILITY, FOLLOWS, "the same changes as the event stream"),
        pytest.mark.spec(CAPABILITY, FOLLOWS, "a change arrives with its aggregate"),
    ],
    "the same writes": [
        pytest.mark.spec(CAPABILITY, WRITES, "a write is the HTTP API's write"),
        _ONE_BOOK,
    ],
    "the same refused writes": [
        pytest.mark.spec(CAPABILITY, REFUSALS, "a refusal is the HTTP API's refusal"),
        _ONE_BOOK,
    ],
    "the same reads": [
        pytest.mark.spec(CAPABILITY, SERVES, "a page with filters"),
        pytest.mark.spec(CAPABILITY, CHECKED, "the same books as the HTTP API"),
        pytest.mark.spec(CAPABILITY, PARENTS, "a page of mixed classes"),
    ],
    "the same refused reads": [
        pytest.mark.spec(CAPABILITY, SERVES, "a condition the listing refuses"),
        pytest.mark.spec(CAPABILITY, CHECKED, "a prohibited book"),
    ],
    "the same order for each sort": pytest.mark.spec(CAPABILITY, SERVES, "a page with filters"),
    "a value that tries an injection": pytest.mark.spec(
        CAPABILITY, BOUNDS, "a filter value that tries an injection"
    ),
    "a closed slot has no other way in": pytest.mark.spec(
        CAPABILITY, CHECKED, "the same books as the HTTP API"
    ),
    "the same refused follow": _ONE_BOOK,
}

# --- the data, the same in both tenants ------------------------------------------------------------

CALLERS = {
    "a reader": RITA,
    "a reader without the right to a slot": "wil",
    "an editor with a Prohibition on a book": "ed",  # the book is dune
    "a caller with a right on one book only": "mia",  # the book is ulysses
}
THEME, GLOSS, BIOGRAPHY = "Hidden Trees", "Hidden gloss", "Hidden biography"
PROTECTED = (
    ("Book", "published"),
    ("Author", "description"),
    ("Magazine", "description"),
    ("SpecialIssue", "theme"),
)


def _policy() -> AccessPolicy:
    """The toy's roles and an ``assistant``, who reads the tenant but none of the ``PROTECTED`` slots."""
    assistant = RoleDefinition(role="assistant", level=RoleLevel.TENANT, actions=[Action.READ])
    slots = [
        SlotRule(
            class_name=cls,
            slot_name=slot,
            reader_roles=["librarian", "reader"],
            modifier_roles=["librarian"],
        )
        for cls, slot in PROTECTED
    ]
    roles = [*load_role_definitions(ROLES), assistant]
    return AccessPolicy.from_document(PolicyDocument(roles=roles, slots=slots))


@dataclass
class Library:
    """One of the two tenants: its scene, and the IRI of each aggregate by name."""

    scene: Scene
    iris: dict[str, str]

    async def make(self, name: str, collection: str, **body: Any) -> None:
        scene = self.scene
        made = await scene.http.post(
            f"{scene.tenant}/{collection}", json=body, headers=scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    async def fill(self) -> None:
        """Two authors, three books beside dune, two nested shelves, a magazine and a special issue."""
        iris, shelf = self.iris, body_of(nesting_shelf())
        await self.make("frank", "authors", label="Frank Herbert", description=BIOGRAPHY)
        await self.make("jane", "authors", label="Jane Austen", description=BIOGRAPHY)
        messiah = {
            "label": "Dune Messiah",
            "description": "A sequel.",
            "isbn": "2",
            "published": "1969-10-15",
            "titles": [{"@value": "Der Herr des Wüstenplaneten", "@language": "de"}],
            "written_by": iris["frank"],
            "sequel_of": iris["dune"],
            "formats": [
                {"type": "PrintFormat", "pages": 256, "printed_by": iris["frank"]},
                {"type": "DigitalFormat", "file_size": 4, "checksums": [{"value": "ab"}]},
            ],
            "chapters": [
                {
                    "number": 1,
                    "notes": [{"type": "MarginNote", "label": "m", "margin_side": "left"}],
                }
            ],
        }
        await self.make("messiah", "books", **{**DUNE_BODY, **messiah})
        await self.make(
            "emma",
            "books",
            label="Emma",
            description="A novel, and no dune in it.",
            isbn="3",
            published="1815-12-23",
            genre="nonfiction",
            written_by=iris["jane"],
            sequel_of=iris["messiah"],
        )
        await self.make("ulysses", "books", label="Ulysses", description="A day.")
        await self.make("inner", "shelves", **{**shelf, "label": "In", "has_part": [iris["emma"]]})
        held = [iris["dune"], iris["inner"]]
        await self.make("top", "shelves", **{**shelf, "label": "Top", "has_part": held})
        await self.make("plain", "magazines", label="Plain", description=GLOSS)
        await self.make(
            "issue", "magazines", type="SpecialIssue", label="Issue", description=GLOSS, theme=THEME
        )

    async def grant(self, own: Action = Action.READ) -> None:
        """Give each of ``CALLERS`` what its name says; ``own`` is the right on the one book."""
        scene, iris = self.scene, self.iris
        roles = {ADA: "librarian", "ed": "librarian", RITA: "reader", "wil": "assistant"}
        grants = [
            Grant(assignee=principal_of(who), target=scene.tenant_iri, role=role)
            for who, role in roles.items()
        ]
        own = Grant(assignee=principal_of("mia"), target=graph_of(iris["ulysses"]), action=own)
        ban = Prohibition(
            assignee=principal_of("ed"), target=graph_of(iris["dune"]), action=Action.READ
        )
        scene.access_etag = await scene.set_grants(
            GrantSet(grants=[*grants, own], prohibitions=[ban])
        )


# --- the acts --------------------------------------------------------------------------------------

_DESCRIBED = "id type: __typename label description"
_TRACKED = f"{_DESCRIBED} created modified creator contributor"
_NOTE = f"{_DESCRIBED} text about {{ id }} shade class ... on MarginNote {{ margin_side }}"
_FORMATS = (
    f"{_DESCRIBED} ... on PrintFormat {{ pages printed_by {{ id }} }}"
    f" ... on DigitalFormat {{ file_size checksums {{ {_DESCRIBED} algorithm value }} }}"
)
# Of each collection: the query field, and a selection of all that REST's JSON can hold.
SELECTED = {
    "books": (
        "book",
        f"{_TRACKED} isbn titles authors published genre workflow_status assigned_to"
        f" chapters {{ {_DESCRIBED} number notes {{ {_NOTE} }} }} formats {{ {_FORMATS} }}"
        " shelf { id } sequel_of { id } written_by { id }",
    ),
    "authors": ("author", _TRACKED),
    "magazines": ("magazine", f"{_TRACKED} ... on SpecialIssue {{ theme }}"),
    "shelves": (
        "shelf",
        f"{_TRACKED} member_class nests has_part"
        " membership_rule { rule_equalities { equals_slot equals_value } }",
    ),
}


@dataclass(frozen=True)
class Act:
    """One read, as each surface is asked for it; ``<name>`` stands for the tenant's own IRI of that name.

    ``query`` is REST's query string, or None to read the one aggregate ``<asked>``.
    """

    collection: str
    asked: str
    query: str | None = None
    found: tuple[
        str, ...
    ] = ()  # what must be answered, in order: an act both answer empty proves nothing
    walk: bool = False


def one(collection: str, name: str, *, found: bool = True) -> Act:
    return Act(collection, name, None, (name,) if found else ())


def books(asked: str, query: str, *found: str, walk: bool = False) -> Act:
    return Act("books", asked, query, found, walk)


_MANY = [f"urn:x:{n}" for n in range(MAX_VALUES + 1)]
_FOUR = "sequel_of.sequel_of.sequel_of.sequel_of.label=Dune"
_FOUR_ASKED = (
    "where: {sequel_of: {where: {sequel_of: {where: {sequel_of: {where: {sequel_of:"
    ' {where: {label: {in: ["Dune"]}}}}}}}}}}'
)
_BY_AUTHOR = 'where: {written_by: {where: {label: {in: ["Jane Austen"]}}}}'

READS = {
    "one book": one("books", "messiah"),
    "that book": one("books", "ulysses"),
    "a shelf": one("shelves", "top"),
    "a special issue, by its parent class": one("magazines", "issue"),
    "the magazines": Act("magazines", "limit: 5", "limit=5", ("plain", "issue")),
    "the magazines by their theme, last first": Act(
        "magazines", "orderBy: theme_desc", "sort=-theme", ("issue", "plain")
    ),
    "the authors": Act("authors", "limit: 5", "limit=5", ("frank", "jane")),
    "the books": books("limit: 9", "limit=9", "dune", "messiah", "emma", "ulysses"),
    "the books they may read": books("limit: 9", "limit=9", "messiah", "emma", "ulysses"),
    # each condition alone
    "the books of one title": books('where: {label: {in: ["Emma"]}}', "label=Emma", "emma"),
    "the books of either of two titles": books(
        'where: {label: {in: ["Ulysses", "Dune"]}}', "label=Ulysses&label=Dune", "dune", "ulysses"
    ),
    "the books whose title contains a word": books(
        'where: {label: {contains: ["dUNE"]}}', "label~=dUNE", "dune", "messiah"
    ),
    "the books whose title contains two words": books(
        'where: {label: {contains: ["dune", "messiah"]}}', "label~=dune&label~=messiah", "messiah"
    ),
    "the books with no ISBN": books(
        "where: {isbn: {absent: true}}", "absent=isbn", "dune", "ulysses"
    ),
    "the books with no title in a language": books(
        "where: {titles: {absent: true}}", "absent=titles", "dune", "emma", "ulysses"
    ),
    "the books with no author": books(
        "where: {written_by: {absent: true}}", "absent=written_by", "dune", "ulysses"
    ),
    "the books published on a day": books(
        'where: {published: {in: ["1815-12-23"]}}', "published=1815-12-23", "emma"
    ),
    "the books of a genre": books(
        'where: {genre: {in: ["nonfiction"]}}', "genre=nonfiction", "emma"
    ),
    "the books of an author": books(
        'where: {written_by: {in: ["<frank>"]}}', "written_by=<frank>", "messiah"
    ),
    "the books by the name of their author": books(
        _BY_AUTHOR, "written_by.label=Jane Austen", "emma"
    ),
    "the books by a word in the name of their author": books(
        'where: {written_by: {where: {label: {contains: ["herb"]}}}}',
        "written_by.label~=herb",
        "messiah",
    ),
    "the books by a path of two steps": books(
        'where: {sequel_of: {where: {sequel_of: {where: {label: {in: ["Dune"]}}}}}}',
        "sequel_of.sequel_of.label=Dune",
        "emma",
    ),
    "the shelves that nest": Act(
        "shelves", "where: {nests: {in: [true]}}", "nests=true", ("inner", "top")
    ),
    "the special issues by their theme": Act(
        "magazines", f'where: {{theme: {{in: ["{THEME}"]}}}}', f"theme={THEME}", ("issue",)
    ),
    "the books of two given IRIs": books(
        'ids: ["<ulysses>", "<dune>"]', "id=<ulysses>&id=<dune>", "dune", "ulysses"
    ),
    "the books a shelf holds": books('held_by: "<top>"', "held_by=<top>", "dune"),
    "the books a shelf and the shelves in it hold": books(
        'held_by: "<top>", deep: true', "held_by=<top>&deep=true", "dune", "emma"
    ),
    "the books a shelf does not hold": books(
        'not_held_by: "<top>"', "not_held_by=<top>", "messiah", "emma", "ulysses"
    ),
    "the books neither a shelf nor the shelves in it hold": books(
        'not_held_by: "<top>", deep: true', "not_held_by=<top>&deep=true", "messiah", "ulysses"
    ),
    "the books with a text in one of two slots": books(
        'q: "dune", q_in: ["label", "description"]',
        "q=dune&q_in=label,description",
        "dune",
        "messiah",
        "emma",
    ),
    # two conditions together
    "the books of a word and no ISBN": books(
        'where: {label: {contains: ["dune"]}, isbn: {absent: true}}',
        "label~=dune&absent=isbn",
        "dune",
    ),
    "the books of two titles and an author's name": books(
        'where: {label: {in: ["Emma", "Dune"]}, written_by: {where: {label: {in: ["Jane Austen"]}}}}',
        "label=Emma&label=Dune&written_by.label=Jane Austen",
        "emma",
    ),
    "the books of three IRIs that a shelf does not hold": books(
        'ids: ["<dune>", "<emma>", "<ulysses>"], not_held_by: "<top>"',
        "id=<dune>&id=<emma>&id=<ulysses>&not_held_by=<top>",
        "emma",
        "ulysses",
    ),
    "the books with a text, of a day": books(
        'q: "dune", q_in: ["label"], where: {published: {in: ["1969-10-15"]}}',
        "q=dune&q_in=label&published=1969-10-15",
        "messiah",
    ),
    "the books a shelf holds deep, by title, last first": books(
        'held_by: "<top>", deep: true, orderBy: label_desc',
        "held_by=<top>&deep=true&sort=-label",
        "emma",
        "dune",
    ),
    # order and paging
    "the books by title, last first": books(
        "orderBy: label_desc", "sort=-label", "ulysses", "emma", "messiah", "dune"
    ),
    "the second and third of the books by title": books(
        "orderBy: label_asc, limit: 2, offset: 1", "sort=label&limit=2&offset=1", "messiah", "emma"
    ),
    "every page of the books, two at a time, by cursor": books(
        "limit: 2", "limit=2", "dune", "messiah", "emma", "ulysses", walk=True
    ),
    "every page of the books by title, last first, by cursor": books(
        "orderBy: label_desc, limit: 1",
        "sort=-label&limit=1",
        "ulysses",
        "emma",
        "messiah",
        "dune",
        walk=True,
    ),
    # what a caller may not read
    "the books of the IRIs of the closed book and another": books(
        'ids: ["<dune>", "<emma>"]', "id=<dune>&id=<emma>", "emma"
    ),
    "the books of a shelf that holds the closed book": books('held_by: "<top>"', "held_by=<top>"),
    "the books that follow the closed book, by its title": books(
        'where: {sequel_of: {where: {label: {in: ["Dune"]}}}}', "sequel_of.label=Dune"
    ),
    "the books of an IRI of the other tenant and one of its own": books(
        'ids: ["<other dune>", "<emma>"]', "id=<other dune>&id=<emma>", "emma"
    ),
    "the books of an author of the other tenant": books(
        'where: {written_by: {in: ["<other frank>"]}}', "written_by=<other frank>"
    ),
}

REFUSED = {
    "that book": one("books", "dune", found=False),
    "another book": one("books", "emma", found=False),
    "the books": books("limit: 9", "limit=9"),
    # an identifier that is not one of the tenant's books
    "a book of the other tenant": one("books", "other dune", found=False),
    "a book that was never stored": one("books", "missing", found=False),
    "an author as a book": one("books", "frank", found=False),
    "the books a shelf of the other tenant holds": books(
        'held_by: "<other top>"', "held_by=<other top>"
    ),
    "the books a shelf of the other tenant does not hold": books(
        'not_held_by: "<other top>"', "not_held_by=<other top>"
    ),
    "the books a shelf that was never stored holds": books(
        'held_by: "<missing>"', "held_by=<missing>"
    ),
    "the books a book holds": books('held_by: "<dune>"', "held_by=<dune>"),
    # what the listing does not take
    "the books after a cursor, from an offset": books(
        'orderBy: label_asc, cursor: "<cursor>", offset: 1', "sort=label&cursor=<cursor>&offset=1"
    ),
    "the books after a cursor of another listing": books(
        'orderBy: label_desc, cursor: "<cursor>"', "sort=-label&cursor=<cursor>"
    ),
    "the books after a cursor no listing gave": books('cursor: "x"', "cursor=x"),
    'the books published on "not a date"': books(
        'where: {published: {in: ["not a date"]}}', "published=not a date"
    ),
    "the books of a genre there is not": books('where: {genre: {in: ["opera"]}}', "genre=opera"),
    "the books of an author who is no IRI": books(
        'where: {written_by: {in: ["Jane Austen"]}}', "written_by=Jane Austen"
    ),
    "the books of an IRI that is none": books('ids: ["not an IRI"]', "id=not an IRI"),
    "the books by a path of four steps": books(_FOUR_ASKED, _FOUR),
    "the books of too many IRIs": books(
        f"ids: {json.dumps(_MANY)}", urlencode([("id", iri) for iri in _MANY])
    ),
    "the books of too many titles": books(
        f"where: {{label: {{in: {json.dumps(_MANY)}}}}}", urlencode([("label", t) for t in _MANY])
    ),
    "the books deep in no shelf": books("deep: true", "deep=true"),
    "the books with a text in no slot": books('q: "dune"', "q=dune"),
    "the books with a text in a slot that holds none": books(
        'q: "dune", q_in: ["published"]', "q=dune&q_in=published"
    ),
    "the books whose title contains nothing": books('where: {label: {contains: [""]}}', "label~="),
    "a page of no books": books("limit: 0", "limit=0"),
    "a page of fewer than no books": books("limit: -1", "limit=-1"),
    "a page from before the first book": books("offset: -1", "offset=-1"),
    "a page larger than the listing gives": books(f"limit: {PAGE + 1}", f"limit={PAGE + 1}"),
    # a slot closed to the caller
    "the books by that slot's value": books(
        'where: {published: {in: ["1815-12-23"]}}', "published=1815-12-23"
    ),
    "the books by that slot's absence": books(
        "where: {published: {absent: true}}", "absent=published"
    ),
    "the books in the order of that slot": books("orderBy: published_asc", "sort=published"),
    "the books in the reverse order of that slot": books(
        "orderBy: published_desc", "sort=-published"
    ),
    "the magazines by a sub-class's closed slot": Act(
        "magazines", f'where: {{theme: {{in: ["{THEME}"]}}}}', f"theme={THEME}"
    ),
    "the magazines by a word in a closed slot": Act(
        "magazines", 'where: {description: {contains: ["gloss"]}}', "description~=gloss"
    ),
    "the magazines in the order of a sub-class's closed slot": Act(
        "magazines", "orderBy: theme_desc", "sort=-theme"
    ),
    "the magazines with a text in a closed slot": Act(
        "magazines", 'q: "gloss", q_in: ["description"]', "q=gloss&q_in=description"
    ),
    "the books by a closed slot of the book they follow": books(
        'where: {sequel_of: {where: {published: {in: ["1969-10-15"]}}}}',
        "sequel_of.published=1969-10-15",
    ),
    "the books by a word in a closed slot of their author": books(
        'where: {written_by: {where: {description: {contains: ["biography"]}}}}',
        "written_by.description~=biography",
    ),
}

INJECTION = '"> } } ; DROP ALL ; INSERT DATA { <urn:a> <urn:b> "c" } # \\'
_TEXT, _SENT = json.dumps(INJECTION), quote(INJECTION)
INJECTED = {
    "a title": books(f"where: {{label: {{in: [{_TEXT}]}}}}", f"label={_SENT}"),
    "a word of a title": books(f"where: {{label: {{contains: [{_TEXT}]}}}}", f"label~={_SENT}"),
    "a day": books(f"where: {{published: {{in: [{_TEXT}]}}}}", f"published={_SENT}"),
    "a reference": books(f"where: {{written_by: {{in: [{_TEXT}]}}}}", f"written_by={_SENT}"),
    "a path": books(
        f"where: {{written_by: {{where: {{label: {{in: [{_TEXT}]}}}}}}}}",
        f"written_by.label={_SENT}",
    ),
    "an IRI": books(f"ids: [{_TEXT}]", f"id={_SENT}"),
    "a shelf": books(f"held_by: {_TEXT}", f"held_by={_SENT}"),
    "a text": books(f'q: {_TEXT}, q_in: ["label"]', f"q={_SENT}&q_in=label"),
    "the slots of a text": books(f'q: "x", q_in: [{_TEXT}]', f"q=x&q_in={_SENT}"),
    "a cursor": books(f"cursor: {_TEXT}", f"cursor={_SENT}"),
}

# The hidden value, and a query that asks for it another way than by a field of its own class.
LEAKS = {
    "a fragment on a sub-class": (
        THEME,
        "{ magazinePage { items { ... on SpecialIssue { theme } } } }",
    ),
    "a sub-class's fragment on one magazine": (
        THEME,
        '{ magazine(id: "<issue>") { ... on SpecialIssue { theme } } }',
    ),
    "a field of the interface": (GLOSS, "{ magazinePage { items { description } } }"),
    "a fragment on the interface": (
        GLOSS,
        '{ magazine(id: "<plain>") { ... on MagazineInterface { description } } }',
    ),
    "a parent's slot through a sub-class": (
        GLOSS,
        "{ magazinePage { items { ... on SpecialIssue { description } } } }",
    ),
    "a followed reference": (
        BIOGRAPHY,
        "{ bookPage { items { written_by { description } } } }",
    ),
    "a followed reference of a part": (
        BIOGRAPHY,
        '{ book(id: "<messiah>") { formats { ... on PrintFormat { printed_by { description } } } } }',
    ),
}


# --- the runner ------------------------------------------------------------------------------------

_IRI = re.compile(
    r"https?://[^\s\"]*?([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(?:/graph)?(?!/)"
)
_REFUSED = object()


@dataclass
class Outcome:
    """What a surface did with an act: the documents and what each page said of itself, or the problem."""

    pages: list[dict[str, Any]] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)
    problem: dict[str, Any] | None = None


def _bare(value: Any) -> Any:
    """``value`` as both surfaces can say it: no null, and a followed reference as the IRI it stands for.

    A list is sorted: no slot of the toy schema states an order, and the store gives none.
    """
    if isinstance(value, list):
        return sorted((_bare(item) for item in value), key=lambda v: json.dumps(v, sort_keys=True))
    if not isinstance(value, dict):
        return value
    if list(value) == ["id"]:
        return value["id"]
    return {key: _bare(item) for key, item in value.items() if item is not None}


def _closed(document: dict[str, Any], error: dict[str, Any], path: list[str | int]) -> None:
    """Write in ``document`` that a followed reference was refused: REST shows its IRI there, unfollowed."""
    assert error["extensions"]["problem"]["status"] == 403, error
    (slot,) = path
    assert slot not in document, error
    document[str(slot)] = _REFUSED


def _same_but_closed(rest: dict[str, Any], graphql: dict[str, Any], closed: set[str]) -> None:
    """``graphql`` is ``rest``, but for the references to ``closed`` aggregates, which GraphQL refuses."""
    refused = {key for key, value in graphql.items() if value is _REFUSED}
    assert {rest[key] for key in refused} <= closed, f"{refused} is refused, and REST reads it"
    wrong = {
        key: {"REST": rest.get(key, "no key"), "GraphQL": graphql.get(key, "no key")}
        for key in (rest.keys() | graphql.keys()) - refused
        if rest.get(key, "no key") != graphql.get(key, "no key")
    }
    assert not wrong, wrong


class Parity:
    """The two tenants, and an act on either surface of either; ``run`` runs a coroutine to its end."""

    def __init__(self, service: ToyService, http: httpx.AsyncClient, libraries: list[Library]):
        self.service, self.http = service, http
        self.first, self.second = libraries
        self.run: Callable[[Coroutine[Any, Any, Any]], Any] = asyncio.run
        self.names = {
            iri.rsplit("/", 1)[-1]: name for lib in libraries for name, iri in lib.iris.items()
        }
        self.names |= {lib.scene.tenant_iri.rsplit("/", 1)[-1]: "tenant" for lib in libraries}
        self.cursors: dict[str, str] = {}

    async def give_cursors(self) -> None:
        """One cursor of each tenant, of its books by title."""
        for library in (self.first, self.second):
            page = await self.get(library, RITA, "books", "sort=label&limit=1")
            self.cursors[library.scene.tenant] = page.json()["next_cursor"]

    def filled(self, library: Library, text: str) -> str:
        """``text`` with each ``<name>`` as the IRI it has in ``library``."""
        other = self.second if library is self.first else self.first
        known = {
            **library.iris,
            **{f"other {name}": iri for name, iri in other.iris.items()},
            "missing": f"{library.iris['dune'][:-1]}f",
            "cursor": self.cursors.get(library.scene.tenant, ""),
        }
        return re.sub(r"<([a-z ]+)>", lambda m: known.get(m[1], m[0]), text)

    def named(self, value: Any) -> Any:
        """``value`` with each IRI as the name of its aggregate, the same in both tenants."""
        text = _IRI.sub(lambda m: self.names.get(m[1], "another"), json.dumps(value))
        return json.loads(text)

    async def get(self, library: Library, who: str, path: str, query: str = "") -> httpx.Response:
        scene = library.scene
        return await self.http.get(
            f"{scene.tenant}/{path}",
            params=parse_qsl(query, keep_blank_values=True),
            headers=scene.headers(who),
        )

    async def post(self, library: Library, who: str, query: str) -> dict[str, Any]:
        scene = library.scene
        answer = await self.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": self.filled(library, query)},
            headers=scene.headers(who),
        )
        assert "data" in answer.json(), f"the query itself is wrong: {answer.text}"
        return answer.json()

    def _refusal(self, problem: dict[str, Any]) -> Outcome:
        said = {key: value for key, value in problem.items() if key != "instance"}
        return Outcome(problem=self.named(said))

    async def rest(self, act: Act, who: str, library: Library) -> Outcome:
        if act.query is None:
            iri = self.filled(library, f"<{act.asked}>")
            answer = await self.get(library, who, f"{act.collection}/{iri.rsplit('/', 1)[-1]}")
            if answer.status_code != 200:
                return self._refusal(problem_of(answer).model_dump(exclude_none=True))
            return Outcome(items=[_bare(self.named(answer.json()))])
        found, more, query = Outcome(), "", self.filled(library, act.query)
        while True:
            answer = await self.get(library, who, act.collection, query + more)
            if answer.status_code != 200:
                return self._refusal(problem_of(answer).model_dump(exclude_none=True))
            cursor = self._page(found, answer.json())
            if not (act.walk and cursor):
                return found
            more = f"&cursor={quote(cursor)}"

    def _page(self, found: Outcome, page: dict[str, Any]) -> str | None:
        """Add ``page`` to ``found``; its cursor, which is opaque: only whether there is one is compared."""
        found.items += [_bare(item) for item in self.named(page["items"])]
        cursor = page.get("next_cursor")
        said = {key: page[key] for key in ("total", "limit", "offset")}
        found.pages.append({**said, "more": cursor is not None, "size": len(page["items"])})
        return cursor

    async def graphql(self, act: Act, who: str, library: Library) -> Outcome:
        name, selection = SELECTED[act.collection]
        if act.query is None:
            answer = await self.post(
                library, who, f'{{ {name}(id: "<{act.asked}>") {{ {selection} }} }}'
            )
            if answer["data"][name] is None:
                return self._refused(answer, name)
            found = Outcome(items=[_bare(self.named(answer["data"][name]))])
            for error in answer.get("errors", []):
                _closed(found.items[0], error, error["path"][1:])
            return found
        found, more, name = Outcome(), "", f"{name}Page"
        while True:
            answer = await self.post(
                library,
                who,
                f"{{ {name}({act.asked}{more})"
                f" {{ total limit offset next_cursor items {{ {selection} }} }} }}",
            )
            page = answer["data"][name]
            if page is None:
                return self._refused(answer, name)
            cursor = self._page(found, page)
            start = len(found.items) - len(page["items"])
            for error in answer.get("errors", []):
                _, _, index, *path = error["path"]
                _closed(found.items[start + index], error, path)
            if not (act.walk and cursor):
                return found
            more = f", cursor: {json.dumps(cursor)}"

    def _refused(self, answer: dict[str, Any], name: str) -> Outcome:
        (error,) = answer["errors"]
        assert error["path"] == [name], error
        return self._refusal(error["extensions"]["problem"])

    async def both(self, act: Act, who: str) -> tuple[Outcome, Outcome]:
        """The act over the HTTP API in the first tenant, and over GraphQL in the second."""
        return await self.rest(act, who, self.first), await self.graphql(act, who, self.second)

    async def titles(self) -> list[Any]:
        """The books of both tenants, as ada reads them."""
        pages = [await self.get(library, ADA, "books") for library in (self.first, self.second)]
        return [page.json()["items"] for page in pages]


@asynccontextmanager
async def _served(
    opened: AbstractAsyncContextManager[Store | None], prefix: str | None
) -> AsyncIterator[Parity]:
    ids = itertools.count(1)
    async with opened as store:
        service = ToyService(
            store,
            prefix=prefix,
            # deep enough for a page of books with the notes of their chapters
            toolkit=ToolkitSettings(
                graphql=GraphqlSettings(
                    enabled=True, max_depth=10, allow_writes=True, allow_deletes=True
                )
            ),
            rules=_policy(),
            # IRIs that rise as they are minted, so a listing by IRI has one order in both tenants
            id_source=lambda _: f"00000000-0000-4000-8000-{next(ids):011d}0",
        )
        async with service.app.router.lifespan_context(service.app), service.client() as http:
            libraries = []
            for _ in range(2):
                scene = await Scene.set_up(service, http)
                libraries.append(Library(scene, {"dune": scene.book_iri}))
                await libraries[-1].fill()
                await libraries[-1].grant()
            parity = Parity(service, http, libraries)
            await parity.give_cursors()
            yield parity
        if store is not None and prefix is not None:
            await drop_databases(store, prefix)


@contextmanager
def parity_of(
    opened: AbstractAsyncContextManager[Store | None] | None = None, prefix: str | None = None
) -> Iterator[Parity]:
    """The two tenants on the store ``opened`` gives (the fake without one); its databases have ``prefix``."""
    with asyncio.Runner() as runner:
        served = _served(opened or nullcontext(), prefix)
        parity = runner.run(served.__aenter__())
        parity.run = runner.run
        try:
            yield parity
        finally:
            runner.run(served.__aexit__(None, None, None))


# --- the steps -------------------------------------------------------------------------------------


@dataclass
class Asked:
    """What a scenario asked, and what it was answered."""

    act: Act
    rest: Outcome
    graphql: Outcome


@given("two library tenants with the same shelves, books, authors and magazines")
def _two_tenants(parity: Parity) -> None:
    """The background: ``parity`` holds them."""


@given("GraphQL switched on")
def _switched_on(parity: Parity) -> None:
    assert parity.service.kit.toolkit.graphql.enabled


@when(
    parsers.re(rf"(?P<caller>{'|'.join(CALLERS)}) asks both surfaces for (?P<read>.+)$"),
    target_fixture="asked",
)
def _asks(parity: Parity, caller: str, read: str, acts: dict[str, Act]) -> Asked:
    act = acts[read]
    return Asked(act, *parity.run(parity.both(act, CALLERS[caller])))


@pytest.fixture
def acts(request: pytest.FixtureRequest) -> dict[str, Act]:
    """The acts of the scenario's outline: one phrase may be a read for one caller and a refusal for another."""
    return REFUSED if "refused" in request.node.name else READS


@then("both answer the same aggregates, in the same order, with the same total")
def _same_answer(asked: Asked) -> None:
    rest, graphql = asked.rest, asked.graphql
    assert rest.problem is None, f"REST answers: {rest.problem}"
    assert graphql.problem is None, f"GraphQL refuses what REST answers: {graphql.problem}"
    assert tuple(item["id"] for item in rest.items) == asked.act.found, "the premise"
    assert [item["id"] for item in graphql.items] == [item["id"] for item in rest.items]
    assert graphql.pages == rest.pages, "the total, the paging and the end of each page"
    for shown, expected in zip(graphql.items, rest.items, strict=True):
        # dune is the one aggregate closed to a caller who may read a page that refers to it
        _same_but_closed(expected, shown, {"dune"})


@then("both answer the same problem")
def _same_problem(asked: Asked) -> None:
    assert asked.rest.problem is not None, f"REST refuses it: {asked.rest.items}"
    assert asked.graphql.problem is not None, f"REST refuses it, GraphQL not: {asked.graphql.items}"
    said = f"REST: {asked.rest.problem}; GraphQL: {asked.graphql.problem}"
    assert asked.graphql.problem == asked.rest.problem, said


WRITERS = {
    "a librarian": ADA,
    "a reader": RITA,
    "a caller with a right on one book only": "mia",  # may modify ulysses, and nothing else
}


async def _written(parity: Parity, who: str, write: Write) -> tuple[Left, Left]:
    """``write`` in two tenants of its own, so no write changes what another row reads."""
    libraries = []
    for _ in range(2):
        scene = await Scene.set_up(parity.service, parity.http)
        libraries.append(Library(scene, {"dune": scene.book_iri}))
        await libraries[-1].fill()
        await libraries[-1].grant(own=Action.MODIFY)
    world = Parity(parity.service, parity.http, libraries)
    return await left_by(world, who, write, SELECTED[write.collection][1])


@when(
    parsers.re(rf"(?P<caller>{'|'.join(WRITERS)}) does (?P<write>.+) on both surfaces$"),
    target_fixture="written",
)
def _does(parity: Parity, caller: str, write: str) -> tuple[Write, Left, Left]:
    act = WRITTEN[write]
    return act, *parity.run(_written(parity, WRITERS[caller], act))


@when(
    parsers.re(rf"(?P<caller>{'|'.join(WRITERS)}) tries (?P<write>.+) on both surfaces$"),
    target_fixture="written",
)
def _tries(parity: Parity, caller: str, write: str) -> tuple[Write, Left, Left]:
    act = REFUSED_WRITES[write]
    return act, *parity.run(_written(parity, WRITERS[caller], act))


@then("both tenants change alike, with one activity of one kind, and both answer alike")
def _same_write(written: tuple[Write, Left, Left]) -> None:
    _, rest, graphql = written
    assert rest.problem is None, f"REST refuses: {rest.problem}"
    assert graphql.problem is None, f"GraphQL refuses what REST does: {graphql.problem}"
    assert rest.added, "the premise: the write is stored"
    assert len(rest.activities) == 1, f"REST publishes one activity: {rest.activities}"
    assert graphql.activities == rest.activities, "the number and kind of activities"
    for what in ("added", "removed"):
        said, expected = getattr(graphql, what), getattr(rest, what)
        assert isomorphic(said, expected), (
            f"{what}: only GraphQL {lines(said) - lines(expected)};"
            f" only REST {lines(expected) - lines(said)}"
        )
    shown = [None if left.answer is None else _bare(left.answer) for left in (graphql, rest)]
    assert shown[0] == shown[1], "the answer"


@then("both refuse it with the same problem, and neither tenant changes")
def _same_refused_write(written: tuple[Write, Left, Left]) -> None:
    write, rest, graphql = written
    assert rest.problem is not None, f"REST accepts it: {rest.answer}"
    assert rest.problem["type"].endswith(f"/{write.problem}"), f"the premise: {rest.problem}"
    assert graphql.problem == rest.problem, f"REST: {rest.problem}; GraphQL: {graphql.problem}"
    for left in (rest, graphql):
        assert (len(left.added), len(left.removed), left.activities) == (0, 0, []), "no change"


@when("a reader asks for the books in each order the listing takes", target_fixture="orders")
def _orders(parity: Parity) -> dict[str, tuple[Outcome, Outcome]]:
    """Both surfaces on one tenant: books that tie are told apart by what differs between two tenants."""
    kit, library = parity.service.kit, parity.second
    outcomes = {}
    for key in sort_keys(kit.view, kit.view.get_class("Book")):
        name = f"{key.removeprefix('-')}_{'desc' if key.startswith('-') else 'asc'}"
        act = books(f"orderBy: {name}", f"sort={key}")
        rest = parity.run(parity.rest(act, RITA, library))
        outcomes[name] = rest, parity.run(parity.graphql(act, RITA, library))
    return outcomes


@then("both answer the books in the same order each time")
def _same_orders(orders: dict[str, tuple[Outcome, Outcome]]) -> None:
    assert len({tuple(i["id"] for i in rest.items) for rest, _ in orders.values()}) > 2, "they vary"
    wrong = {name: pair for name, pair in orders.items() if pair[0] != pair[1]}
    assert not wrong, wrong
    assert all(len(rest.items) == 4 for rest, _ in orders.values()), "each holds every book"


@when(
    parsers.parse(
        "a reader asks both surfaces for books by {place} that closes a string and adds an update"
    ),
    target_fixture="injected",
)
def _injects(parity: Parity, place: str) -> tuple[Outcome, Outcome, bool]:
    before = parity.run(parity.titles())
    rest, graphql = parity.run(parity.both(INJECTED[place], RITA))
    return rest, graphql, parity.run(parity.titles()) == before


@then("both answer alike, no book among them, and no book has changed")
def _alike(injected: tuple[Outcome, Outcome, bool]) -> None:
    rest, graphql, unchanged = injected
    assert graphql == rest
    assert rest.items == [], "nothing matches"
    assert unchanged, "both tenants hold what they held"


@when(
    parsers.parse("a reader without the right to a slot asks GraphQL for its value through {way}"),
    target_fixture="leak",
)
def _leaks(parity: Parity, way: str) -> tuple[str, str, str]:
    value, query = LEAKS[way]
    hidden, shown = (
        json.dumps(parity.run(parity.post(parity.second, who, query))) for who in ("wil", RITA)
    )
    return value, hidden, shown


@then("the answer has no value there, and a reader with the right gets it")
def _no_leak(leak: tuple[str, str, str]) -> None:
    value, hidden, shown = leak
    assert value in shown, f"the premise: a reader is answered the value: {shown}"
    assert "errors" not in json.loads(hidden), hidden
    assert json.loads(hidden) == json.loads(shown.replace(json.dumps(value), "null"))


@when(
    parsers.re(
        rf"(?P<caller>{'|'.join(FOLLOWERS)}) follows both surfaces while a librarian writes books$"
    ),
    target_fixture="follow",
)
def _follows(parity: Parity, caller: str) -> Followed:
    return parity.run(followed(parity.service, parity.http, FOLLOWERS[caller]))


@when(
    "a caller with a right on one book only tries to follow both surfaces",
    target_fixture="follow_refusals",
)
def _follows_without_right(parity: Parity) -> list[tuple[int, dict[str, Any]]]:
    return parity.run(refused_follow(parity, CALLERS["a caller with a right on one book only"]))


@then("both refuse to open the stream with the same problem")
def _same_refused_follow(follow_refusals: list[tuple[int, dict[str, Any]]]) -> None:
    events, subscription = follow_refusals
    assert events[0] == 404, f"the premise: rp-events hides the tenant: {events}"
    assert subscription == events


@then("both tell the same activities, in the same order, with the same changes")
def _same_activities(follow: Followed) -> None:
    told = [(message.kind, message.changed) for message in follow.events]
    assert told == follow.expected, "the premise, on rp-events"
    assert follow.subscription == follow.events


@then("the subscription gives the title of each book it names that is still there")
def _titles(follow: Followed) -> None:
    assert follow.titles == follow.expected_titles


@then(parsers.re(r"the closed book is (?P<named>named|not named) by either surface"))
def _closed_book(follow: Followed, named: str) -> None:
    assert (follow.closed_iri in follow.said) == (named == "named")
