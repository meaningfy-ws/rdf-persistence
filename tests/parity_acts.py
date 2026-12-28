"""The acts of the parity world (graphql-read-write D-18): each read, refusal, injection and leak.

Each act is written once per surface, by hand, so the comparison does not lean on the translation it
tests. ``tests.parity_world`` holds the steps.
"""

import json
from dataclasses import dataclass
from urllib.parse import quote, urlencode

from rdf_persistence.persistence.services.list_request import MAX_VALUES, PAGE
from tests.parity_data import BIOGRAPHY, GLOSS, THEME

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
